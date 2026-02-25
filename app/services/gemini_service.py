import os
import base64
import mimetypes
from typing import List, Dict, Any, Optional, AsyncGenerator
from PIL import Image
import google.generativeai as genai
from google.generativeai import types

from app.core.config import settings

class GeminiService:
    def __init__(self):
        # Configure Gemini
        genai.configure(api_key=settings.GEMINI_API_KEY)
        
        # Initialize models
        self.text_model = genai.GenerativeModel(
            settings.GEMINI_MODEL,
            generation_config={
                "temperature": 0.7,
                "top_p": 0.8,
                "top_k": 40,
                "max_output_tokens": 2048,
            }
        )
        
        self.vision_model = genai.GenerativeModel(
            settings.GEMINI_VISION_MODEL,
            generation_config={
                "temperature": 0.7,
                "top_p": 0.8,
                "top_k": 40,
                "max_output_tokens": 2048,
            }
        )
    
    async def generate_response(
        self,
        message: str,
        history: List[Dict[str, Any]],
        system_prompt: str,
        files: Optional[List[Dict]] = None
    ) -> str:
        """Generate a response using Gemini"""
        
        # Build prompt with system prompt and history
        prompt_parts = self._build_prompt(message, history, system_prompt, files)
        
        # Choose appropriate model
        if files and any(f.get('mime_type', '').startswith('image/') for f in files):
            response = await self.vision_model.generate_content_async(prompt_parts)
        else:
            response = await self.text_model.generate_content_async(prompt_parts)
        
        return response.text if response.text else "I apologize, but I couldn't generate a response."
    
    async def stream_response(
        self,
        message: str,
        history: List[Dict[str, Any]],
        system_prompt: str,
        files: Optional[List[Dict]] = None
    ) -> AsyncGenerator[str, None]:
        """Stream response from Gemini"""
        
        prompt_parts = self._build_prompt(message, history, system_prompt, files)
        
        # Choose appropriate model
        if files and any(f.get('mime_type', '').startswith('image/') for f in files):
            model = self.vision_model
        else:
            model = self.text_model
        
        response = await model.generate_content_async(prompt_parts, stream=True)
        
        async for chunk in response:
            if chunk.text:
                yield chunk.text
    
    def _build_prompt(
        self,
        message: str,
        history: List[Dict[str, Any]],
        system_prompt: str,
        files: Optional[List[Dict]] = None
    ) -> List[Any]:
        """Build prompt parts for Gemini"""
        
        prompt_parts = []
        
        # Add system prompt
        prompt_parts.append(system_prompt)
        
        # Add conversation history
        for msg in history[-5:]:  # Last 5 messages
            if msg["role"] == "user":
                prompt_parts.append(f"\n\nUser: {msg['content']}")
            else:
                prompt_parts.append(f"\n\nAssistant: {msg['content']}")
        
        # Add current message
        prompt_parts.append(f"\n\nUser: {message}")
        
        # Add files
        if files:
            for file_info in files:
                file_path = file_info.get('file_path')
                if file_path and os.path.exists(file_path):
                    mime_type = file_info.get('mime_type', '')
                    
                    if mime_type.startswith('image/'):
                        # Load and add image
                        img = Image.open(file_path)
                        prompt_parts.append(img)
                    elif mime_type == 'application/pdf':
                        # Handle PDF
                        with open(file_path, "rb") as f:
                            pdf_data = f.read()
                        prompt_parts.append({
                            "mime_type": "application/pdf",
                            "data": pdf_data
                        })
        
        return prompt_parts