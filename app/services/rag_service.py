"""
RAG Service for drug information with web search fallback
"""
from sqlalchemy.orm import Session
import json
import os
from typing import AsyncGenerator, Dict, Any, Optional, List
import asyncio
import logging
import re

from app.core.config import settings
from app.services.gemini_service import GeminiService

logger = logging.getLogger(__name__)

# Try to import langchain components with fallbacks
LANGCHAIN_AVAILABLE = False
try:
    from langchain_openai import OpenAIEmbeddings
    from langchain_community.vectorstores import FAISS
    from langchain_text_splitters import CharacterTextSplitter
    from langchain_core.documents import Document
    from langchain_google_genai import ChatGoogleGenerativeAI
    from langchain.chains import RetrievalQA
    from langchain_core.prompts import PromptTemplate
    LANGCHAIN_AVAILABLE = True
    logger.info("LangChain dependencies loaded successfully")
except ImportError as e:
    logger.warning(f"LangChain import error: {e}. RAG features will be limited.")
    
    # Try older import paths as fallback
    try:
        from langchain.embeddings import OpenAIEmbeddings
        from langchain.vectorstores import FAISS
        from langchain.text_splitter import CharacterTextSplitter
        from langchain.schema import Document
        from langchain.chains import RetrievalQA
        from langchain.prompts import PromptTemplate
        from langchain.llms import GooglePalm
        LANGCHAIN_AVAILABLE = True
        logger.info("LangChain (legacy imports) loaded successfully")
    except ImportError as e2:
        logger.warning(f"Legacy LangChain imports also failed: {e2}")

# Try to import duckduckgo-search
DDGS_AVAILABLE = False
try:
    from duckduckgo_search import DDGS
    DDGS_AVAILABLE = True
    logger.info("DuckDuckGo search loaded successfully")
except ImportError:
    try:
        # Fallback to old ddgs package name
        from ddgs import DDGS
        DDGS_AVAILABLE = True
        logger.info("Legacy ddgs package loaded successfully")
    except ImportError:
        DDGS_AVAILABLE = False
        logger.warning("DuckDuckGo search not available. Web search will be disabled.")

try:
    import pandas as pd
    PANDAS_AVAILABLE = True
except ImportError:
    PANDAS_AVAILABLE = False
    logger.warning("Pandas not available. CSV loading will be disabled.")

class RAGService:
    def __init__(self, db: Session):
        self.db = db
        self.qa_chain = None
        self.gemini = GeminiService()
        
        if LANGCHAIN_AVAILABLE:
            try:
                self._initialize_rag()
            except Exception as e:
                logger.error(f"Failed to initialize RAG: {e}")
        else:
            logger.warning("RAG initialized in limited mode (no LangChain)")
    
    def _initialize_rag(self):
        """Initialize RAG pipeline with medicine database"""
        if not LANGCHAIN_AVAILABLE:
            logger.error("Cannot initialize RAG: LangChain not available")
            return
            
        try:
            # Load medicine data
            documents = []
            
            # Load JSON data
            if os.path.exists(settings.MEDICINE_JSON_PATH):
                try:
                    with open(settings.MEDICINE_JSON_PATH, 'r', encoding='utf-8') as f:
                        medicine_data = json.load(f)
                    
                    for entry in medicine_data:
                        content = self._format_medicine_entry(entry)
                        documents.append(Document(page_content=content))
                    logger.info(f"Loaded {len(medicine_data)} entries from JSON")
                except Exception as e:
                    logger.error(f"Error loading JSON: {e}")
            
            # Load CSV data
            if PANDAS_AVAILABLE and os.path.exists(settings.MEDICINE_CSV_PATH):
                try:
                    df = pd.read_csv(settings.MEDICINE_CSV_PATH)
                    
                    for _, row in df.iterrows():
                        content = (
                            f"Medicine Name: {row.get('Name', 'N/A')}\n"
                            f"Type: {row.get('Type', 'N/A')}\n"
                            f"Ingredient: {row.get('Ingredient', 'N/A')}\n"
                            f"Company: {row.get('Company', 'N/A')}\n"
                            f"Price: {row.get('Price', 'N/A')}"
                        )
                        documents.append(Document(page_content=content))
                    logger.info(f"Loaded {len(df)} entries from CSV")
                except Exception as e:
                    logger.error(f"Error loading CSV: {e}")
            
            if not documents:
                logger.warning("No documents loaded for RAG")
                return
            
            logger.info(f"Total documents: {len(documents)}")
            
            # Split documents
            text_splitter = CharacterTextSplitter(chunk_size=1000, chunk_overlap=0)
            docs = text_splitter.split_documents(documents)
            logger.info(f"Split into {len(docs)} chunks")
            
            # Create embeddings and vector store
            embeddings = OpenAIEmbeddings(openai_api_key=settings.OPENAI_API_KEY)
            
            # Process in batches
            batch_size = 100
            vectorstore = FAISS.from_documents(docs[:batch_size], embeddings)
            
            for i in range(batch_size, len(docs), batch_size):
                end_index = min(i + batch_size, len(docs))
                logger.info(f"Processing batch {i//batch_size + 1}: {i} to {end_index}")
                vectorstore.add_documents(docs[i:end_index])
            
            # Create QA chain
            prompt_template = """You are a helpful pharmaceutical AI assistant. Use the following pieces of context from the medicine database to answer the user's question.

Context: {context}

Question: {question}

Helpful Answer:"""
            
            QA_PROMPT = PromptTemplate(
                template=prompt_template,
                input_variables=["context", "question"]
            )
            
            self.qa_chain = RetrievalQA.from_chain_type(
                llm=ChatGoogleGenerativeAI(
                    model=settings.GEMINI_MODEL,
                    temperature=0.2,
                    google_api_key=settings.GEMINI_API_KEY
                ),
                chain_type="stuff",
                retriever=vectorstore.as_retriever(search_kwargs={"k": 5}),
                chain_type_kwargs={"prompt": QA_PROMPT},
                return_source_documents=True
            )
            
            logger.info("RAG initialized successfully")
            
        except Exception as e:
            logger.error(f"Error initializing RAG: {e}", exc_info=True)
    
    def _format_medicine_entry(self, entry: Dict) -> str:
        """Format medicine entry for RAG"""
        parts = []
        
        # Basic info
        parts.append(f"Medicine Name: {entry.get('Medicine Name', 'N/A')}")
        parts.append(f"Brand Name: {entry.get('Brand Name', 'N/A')}")
        parts.append(f"Generic: {entry.get('Generic', 'N/A')}")
        parts.append(f"Company: {entry.get('Company Name', 'N/A')}")
        parts.append(f"Price: {entry.get('Current Price', 'N/A')}")
        
        # Overviews
        overviews = entry.get('Overviews List', [])
        if overviews:
            parts.append("--- OVERVIEWS ---")
            for overview in overviews:
                if isinstance(overview, dict):
                    for k, v in overview.items():
                        parts.append(f"{k}: {v}")
                elif isinstance(overview, str):
                    parts.append(f"Overview: {overview}")
        
        # Safety advices
        safety = entry.get('Safety Advices', [])
        if safety:
            parts.append("--- SAFETY ADVICES ---")
            for advice in safety:
                if isinstance(advice, dict):
                    for k, v in advice.items():
                        parts.append(f"{k}: {v}")
                elif isinstance(advice, str):
                    parts.append(f"Advice: {advice}")
        
        # Quick tips
        quick_tips = entry.get('Quick Tips', [])
        if quick_tips:
            parts.append("--- QUICK TIPS ---")
            for tip in quick_tips:
                if isinstance(tip, dict):
                    if 'Heading' in tip:
                        parts.append(f"Heading: {tip['Heading']}")
                    if 'List' in tip and isinstance(tip['List'], list):
                        for item in tip['List']:
                            parts.append(f"- {item}")
                elif isinstance(tip, str):
                    parts.append(f"Tip: {tip}")
        
        return "\n".join(parts)
    
    async def search_web(self, query: str, max_results: int = 5) -> str:
        """Search for pharmaceutical information using DuckDuckGo"""
        if not DDGS_AVAILABLE:
            return "Web search is currently unavailable."
        
        try:
            search_queries = [
                f'"{query}" medicine Bangladesh',
                f'"{query}" drug information',
                f'"{query}" pharmaceutical'
            ]
            
            all_results = []
            
            with DDGS() as ddgs:
                for search_query in search_queries[:2]:
                    results = list(ddgs.text(search_query, max_results=max_results))
                    all_results.extend(results)
            
            if not all_results:
                return "No relevant web results found."
            
            # Format results
            search_context = "=== Web Search Results ===\n\n"
            
            for i, result in enumerate(all_results[:max_results], 1):
                title = result.get('title', 'No title')
                body = result.get('body', 'No description')
                url = result.get('href', 'No URL')
                
                search_context += f"[Result {i}]\n"
                search_context += f"Title: {title}\n"
                search_context += f"Summary: {body}\n"
                search_context += f"Source: {url}\n\n"
            
            return search_context
            
        except Exception as e:
            logger.error(f"Web search error: {e}")
            return f"Web search error: {str(e)}"
    
    async def get_drug_info(
        self,
        session_id: str,
        query: str,
        use_web_search: bool = True
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """Get drug information using RAG with web search fallback"""
        
        yield {"type": "status", "stage": "searching_database", "progress": 10}
        
        # Try RAG first if available
        if self.qa_chain and LANGCHAIN_AVAILABLE:
            try:
                result = self.qa_chain.invoke({"query": query})
                ai_response = result["result"]
                
                # Check if response is sufficient
                insufficient_keywords = [
                    "don't know", "cannot", "not found", "no information",
                    "sorry", "unable to", "not available", "i don't have",
                    "i'm not sure", "i don't know", "can't find"
                ]
                
                rag_insufficient = any(
                    keyword in ai_response.lower() 
                    for keyword in insufficient_keywords
                )
                
                if not rag_insufficient and len(ai_response) > 50:
                    yield {
                        "type": "source",
                        "source": "database",
                        "confidence": 0.95
                    }
                    
                    # Stream response
                    words = ai_response.split()
                    chunk_size = 5
                    for i in range(0, len(words), chunk_size):
                        chunk = " ".join(words[i:i+chunk_size])
                        yield {
                            "type": "chunk",
                            "content": chunk + " ",
                            "done": False
                        }
                        await asyncio.sleep(0.02)
                    
                    yield {"type": "complete", "done": True}
                    return
                    
            except Exception as e:
                logger.error(f"RAG error: {e}")
        
        # Try web search if RAG failed and enabled
        if use_web_search and DDGS_AVAILABLE:
            yield {"type": "status", "stage": "searching_web", "progress": 50}
            
            web_results = await self.search_web(query)
            
            if web_results and "unavailable" not in web_results.lower() and "no relevant" not in web_results.lower():
                urls = self._extract_urls(web_results)
                
                yield {
                    "type": "source",
                    "source": "web_search",
                    "urls": urls
                }
                
                # Generate response with web results using Gemini
                enhanced_prompt = f"""You are a pharmaceutical AI assistant. Use the following web search results to answer the user's question.

Web Search Results:
{web_results}

Question: {query}

Provide a comprehensive answer including sources from the web results."""

                response = await self.gemini.generate_response(
                    enhanced_prompt,
                    [],
                    "",
                    None
                )
                
                # Stream response
                if response:
                    words = response.split()
                    chunk_size = 5
                    for i in range(0, len(words), chunk_size):
                        chunk = " ".join(words[i:i+chunk_size])
                        yield {
                            "type": "chunk",
                            "content": chunk + " ",
                            "done": False
                        }
                        await asyncio.sleep(0.02)
                
                yield {"type": "complete", "done": True}
                return
        
        # Fallback to general knowledge
        yield {"type": "source", "source": "general_knowledge"}
        
        # Use Gemini for general knowledge response
        fallback_prompt = f"""You are a pharmaceutical AI assistant. Answer the following question.

Question: {query}

Provide helpful pharmaceutical information. If you don't have specific details, share general information and suggest consulting healthcare providers."""
        
        response = await self.gemini.generate_response(
            fallback_prompt,
            [],
            "",
            None
        )
        
        if response:
            words = response.split()
            chunk_size = 5
            for i in range(0, len(words), chunk_size):
                chunk = " ".join(words[i:i+chunk_size])
                yield {
                    "type": "chunk",
                    "content": chunk + " ",
                    "done": False
                }
                await asyncio.sleep(0.02)
        
        yield {"type": "complete", "done": True}
    
    def _extract_urls(self, text: str) -> List[str]:
        """Extract URLs from text"""
        url_pattern = r'https?://[^\s]+'
        return re.findall(url_pattern, text)