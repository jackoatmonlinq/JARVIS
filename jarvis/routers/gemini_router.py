"""Gemini router for multimodal input processing."""

import asyncio
import logging
from typing import Any, Dict, Optional, List
from enum import Enum

import google.generativeai as genai
from pydantic import BaseModel, Field

from jarvis.config import settings
from jarvis.core import TaskRequest, TaskType


logger = logging.getLogger(__name__)


class RoutingDecision(BaseModel):
    """Routing decision from Gemini."""
    
    primary_handler: str
    confidence: float = Field(ge=0.0, le=1.0)
    suggested_tools: List[str] = Field(default_factory=list)
    preprocessing_needed: bool = False
    context_enhancement: Optional[Dict[str, Any]] = None


class GeminiRouter:
    """Router using Gemini for multimodal input processing."""

    def __init__(self):
        """Initialize Gemini router."""
        self.model = None
        self._initialized = False
        self._request_count = 0
        self._last_reset = asyncio.get_event_loop().time()

    async def initialize(self):
        """Initialize Gemini connection."""
        if self._initialized:
            return

        api_key = settings.get_secret_value(settings.google_api_key)
        if not api_key:
            raise ValueError("Google API key not configured")

        genai.configure(api_key=api_key)
        
        # Initialize model with tools
        self.model = genai.GenerativeModel(
            model_name=settings.gemini_model,
            generation_config={
                "temperature": 0.7,
                "top_p": 0.95,
                "top_k": 40,
                "max_output_tokens": 8192,
            },
            safety_settings={
                "HARM_CATEGORY_HARASSMENT": "BLOCK_NONE",
                "HARM_CATEGORY_HATE_SPEECH": "BLOCK_NONE",
                "HARM_CATEGORY_SEXUALLY_EXPLICIT": "BLOCK_NONE",
                "HARM_CATEGORY_DANGEROUS_CONTENT": "BLOCK_NONE",
            },
            tools=self._get_available_tools()
        )

        self._initialized = True
        logger.info("Gemini router initialized")

    def _get_available_tools(self) -> List[Dict[str, Any]]:
        """Get list of available tools for Gemini."""
        return [
            {
                "name": "google_search",
                "description": "Search Google for information",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "string",
                            "description": "Search query"
                        }
                    },
                    "required": ["query"]
                }
            },
            {
                "name": "code_execution",
                "description": "Execute Python code",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "code": {
                            "type": "string",
                            "description": "Python code to execute"
                        }
                    },
                    "required": ["code"]
                }
            }
        ]

    async def route(self, request: TaskRequest) -> RoutingDecision:
        """Route a task request based on multimodal input."""
        await self._check_rate_limit()

        try:
            # Build prompt for routing decision
            prompt = self._build_routing_prompt(request)
            
            # Handle multimodal input if present
            if request.multimodal_input:
                prompt = self._enhance_with_multimodal(prompt, request.multimodal_input)

            # Get routing decision from Gemini
            response = await self._get_gemini_response(prompt)
            
            # Parse and return routing decision
            return self._parse_routing_decision(response)

        except Exception as e:
            logger.error(f"Routing failed: {e}")
            # Return default routing decision
            return RoutingDecision(
                primary_handler="claude_executor",
                confidence=0.5,
                suggested_tools=[]
            )

    def _build_routing_prompt(self, request: TaskRequest) -> str:
        """Build prompt for routing decision."""
        return f"""
        Analyze this task request and determine the best routing strategy:
        
        Task Type: {request.type}
        Content: {request.content}
        Context: {request.context}
        Priority: {request.priority}
        
        Determine:
        1. Which handler should process this (claude_executor, research_engine, code_reviewer, etc.)
        2. Confidence level (0.0-1.0)
        3. Which tools might be needed
        4. Whether preprocessing is required
        5. Any additional context that would help
        
        Respond in JSON format with keys: primary_handler, confidence, suggested_tools, preprocessing_needed, context_enhancement
        """

    def _enhance_with_multimodal(self, prompt: str, multimodal_input: Dict[str, Any]) -> Any:
        """Enhance prompt with multimodal input."""
        parts = [prompt]
        
        if "image" in multimodal_input:
            # Add image to prompt
            parts.append(multimodal_input["image"])
        
        if "audio" in multimodal_input:
            # Add audio transcription request
            parts.append(f"Audio input provided: {multimodal_input['audio']}")
        
        if "video" in multimodal_input:
            # Add video analysis request
            parts.append(f"Video input provided: {multimodal_input['video']}")
        
        return parts if len(parts) > 1 else prompt

    async def _get_gemini_response(self, prompt: Any) -> str:
        """Get response from Gemini model."""
        try:
            response = await asyncio.to_thread(
                self.model.generate_content,
                prompt
            )
            return response.text
        except Exception as e:
            logger.error(f"Gemini API error: {e}")
            raise

    def _parse_routing_decision(self, response: str) -> RoutingDecision:
        """Parse routing decision from Gemini response."""
        import json
        
        try:
            # Extract JSON from response
            json_start = response.find("{")
            json_end = response.rfind("}") + 1
            if json_start >= 0 and json_end > json_start:
                json_str = response[json_start:json_end]
                data = json.loads(json_str)
                return RoutingDecision(**data)
        except Exception as e:
            logger.warning(f"Failed to parse routing decision: {e}")
        
        # Return default if parsing fails
        return RoutingDecision(
            primary_handler="claude_executor",
            confidence=0.5,
            suggested_tools=[]
        )

    async def _check_rate_limit(self):
        """Check and enforce rate limiting."""
        current_time = asyncio.get_event_loop().time()
        
        # Reset counter every minute
        if current_time - self._last_reset > 60:
            self._request_count = 0
            self._last_reset = current_time
        
        # Check if we've exceeded rate limit
        if self._request_count >= settings.gemini_requests_per_minute:
            wait_time = 60 - (current_time - self._last_reset)
            if wait_time > 0:
                logger.info(f"Rate limit reached, waiting {wait_time:.1f}s")
                await asyncio.sleep(wait_time)
                self._request_count = 0
                self._last_reset = asyncio.get_event_loop().time()
        
        self._request_count += 1

    async def process_multimodal(self, content: Any) -> Dict[str, Any]:
        """Process multimodal content directly."""
        await self._check_rate_limit()
        
        try:
            response = await self._get_gemini_response(content)
            return {
                "success": True,
                "response": response
            }
        except Exception as e:
            logger.error(f"Multimodal processing failed: {e}")
            return {
                "success": False,
                "error": str(e)
            }

    async def shutdown(self):
        """Shutdown Gemini router."""
        self._initialized = False
        logger.info("Gemini router shutdown")
