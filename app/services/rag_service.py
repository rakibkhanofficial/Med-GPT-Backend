from sqlalchemy.orm import Session
import json
import os
from typing import AsyncGenerator, Dict, Any, Optional, List
from langchain_community.vectorstores import FAISS
from langchain_openai import OpenAIEmbeddings
from langchain_text_splitters import CharacterTextSplitter
from langchain_core.documents import Document
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.chains import RetrievalQA
from langchain_core.prompts import PromptTemplate
from ddgs import DDGS

from app.core.config import settings
from app.services.chat_service import ChatService

class RAGService:
    def __init__(self, db: Session):
        self.db = db
        self.qa_chain = None
        self._initialize_rag()
    
    def _initialize_rag(self):
        """Initialize RAG pipeline with medicine database"""
        try:
            # Load medicine data
            documents = []
            
            # Load JSON data
            if os.path.exists(settings.MEDICINE_JSON_PATH):
                with open(settings.MEDICINE_JSON_PATH, 'r', encoding='utf-8') as f:
                    medicine_data = json.load(f)
                
                for entry in medicine_data:
                    content = self._format_medicine_entry(entry)
                    documents.append(Document(page_content=content))
            
            # Load CSV data
            if os.path.exists(settings.MEDICINE_CSV_PATH):
                import pandas as pd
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
            
            if not documents:
                return
            
            # Split documents
            text_splitter = CharacterTextSplitter(chunk_size=1000, chunk_overlap=0)
            docs = text_splitter.split_documents(documents)
            
            # Create embeddings and vector store
            embeddings = OpenAIEmbeddings(openai_api_key=settings.OPENAI_API_KEY)
            
            # Process in batches
            batch_size = 100
            vectorstore = FAISS.from_documents(docs[:batch_size], embeddings)
            
            for i in range(batch_size, len(docs), batch_size):
                vectorstore.add_documents(docs[i:i+batch_size])
            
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
            
        except Exception as e:
            print(f"Error initializing RAG: {e}")
    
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
        
        # Safety advices
        safety = entry.get('Safety Advices', [])
        if safety:
            parts.append("--- SAFETY ADVICES ---")
            for advice in safety:
                if isinstance(advice, dict):
                    for k, v in advice.items():
                        parts.append(f"{k}: {v}")
        
        return "\n".join(parts)
    
    async def search_web(self, query: str, max_results: int = 5) -> str:
        """Search for pharmaceutical information using DuckDuckGo"""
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
            return f"Web search unavailable: {str(e)}"
    
    async def get_drug_info(
        self,
        session_id: str,
        query: str,
        use_web_search: bool = True
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """Get drug information using RAG with web search fallback"""
        
        yield {"type": "status", "stage": "searching_database", "progress": 10}
        
        # Try RAG first
        if self.qa_chain:
            try:
                result = self.qa_chain.invoke({"query": query})
                ai_response = result["result"]
                
                # Check if response is sufficient
                insufficient_keywords = [
                    "don't know", "cannot", "not found", "no information",
                    "sorry", "unable to", "not available"
                ]
                
                rag_insufficient = any(
                    keyword in ai_response.lower() 
                    for keyword in insufficient_keywords
                )
                
                if not rag_insufficient:
                    yield {
                        "type": "source",
                        "source": "database",
                        "confidence": 0.95
                    }
                    
                    # Stream response
                    words = ai_response.split()
                    for i in range(0, len(words), 3):
                        chunk = " ".join(words[i:i+3])
                        yield {
                            "type": "chunk",
                            "content": chunk + " ",
                            "done": False
                        }
                        await asyncio.sleep(0.02)
                    
                    yield {"type": "complete", "done": True}
                    return
                    
            except Exception as e:
                print(f"RAG error: {e}")
        
        # Try web search if RAG failed and enabled
        if use_web_search:
            yield {"type": "status", "stage": "searching_web", "progress": 50}
            
            web_results = await self.search_web(query)
            
            if web_results and "unavailable" not in web_results:
                yield {
                    "type": "source",
                    "source": "web_search",
                    "urls": self._extract_urls(web_results)
                }
                
                # Generate response with web results
                enhanced_prompt = f"""You are a pharmaceutical AI assistant. Use the following web search results to answer the user's question.

Web Search Results:
{web_results}

Question: {query}

Provide a comprehensive answer including sources from the web results."""

                # Use Gemini to synthesize web results
                from app.services.gemini_service import GeminiService
                gemini = GeminiService()
                
                response = await gemini.generate_response(
                    query,
                    [],
                    enhanced_prompt,
                    None
                )
                
                # Stream response
                words = response.split()
                for i in range(0, len(words), 3):
                    chunk = " ".join(words[i:i+3])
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
        gemini = GeminiService()
        response = await gemini.generate_response(
            query,
            [],
            "Provide helpful pharmaceutical information. If you don't have specific details, acknowledge and suggest where to find them.",
            None
        )
        
        words = response.split()
        for i in range(0, len(words), 3):
            chunk = " ".join(words[i:i+3])
            yield {
                "type": "chunk",
                "content": chunk + " ",
                "done": False
            }
            await asyncio.sleep(0.02)
        
        yield {"type": "complete", "done": True}
    
    def _extract_urls(self, text: str) -> List[str]:
        """Extract URLs from text"""
        import re
        url_pattern = r'https?://[^\s]+'
        return re.findall(url_pattern, text)