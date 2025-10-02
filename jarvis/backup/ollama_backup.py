"""Ollama backup system for local LLM fallback."""

import asyncio
import logging
from typing import Any, Dict, Optional
import json

import httpx
from pydantic import BaseModel, Field

from jarvis.config import settings
from jarvis.core import TaskRequest, TaskType


logger = logging.getLogger(__name__)


class OllamaResponse(BaseModel):
    """Response from Ollama API."""
    
    model: str
    created_at: str
    response: str
    done: bool
    context: Optional[list] = None
    total_duration: Optional[int] = None
    eval_count: Optional[int] = None


class OllamaBackup:
    """Backup system using Ollama for local LLM."""

    def __init__(self):
        """Initialize Ollama backup."""
        self.host = settings.ollama_host
        self.model = settings.ollama_model
        self.client = httpx.AsyncClient(timeout=120.0)
        self._available = False

    async def check_availability(self) -> bool:
        """Check if Ollama is available."""
        try:
            response = await self.client.get(f"{self.host}/api/tags")
            if response.status_code == 200:
                models = response.json().get("models", [])
                # Check if our model is available
                for model in models:
                    if model.get("name") == self.model:
                        self._available = True
                        logger.info(f"Ollama backup available with model: {self.model}")
                        return True
                
                # Model not found, try to pull it
                logger.info(f"Model {self.model} not found, attempting to pull...")
                await self.pull_model()
                return await self.check_availability()
            
        except Exception as e:
            logger.warning(f"Ollama not available: {e}")
        
        return False

    async def pull_model(self):
        """Pull the required model."""
        try:
            response = await self.client.post(
                f"{self.host}/api/pull",
                json={"name": self.model}
            )
            
            if response.status_code == 200:
                logger.info(f"Successfully pulled model: {self.model}")
                self._available = True
            else:
                logger.error(f"Failed to pull model: {response.text}")
                
        except Exception as e:
            logger.error(f"Error pulling model: {e}")

    async def process(self, request: TaskRequest) -> Any:
        """Process task with Ollama."""
        if not self._available:
            if not await self.check_availability():
                raise RuntimeError("Ollama backup system not available")

        # Build prompt based on task type
        prompt = self._build_prompt(request)
        
        # Get response from Ollama
        response = await self._generate(prompt, request.context)
        
        # Process response based on task type
        return self._process_response(response, request)

    def _build_prompt(self, request: TaskRequest) -> str:
        """Build prompt for Ollama based on task type."""
        prompts = {
            TaskType.RESEARCH: f"""
                Research the following topic thoroughly:
                {request.content}
                
                Provide:
                1. Key findings
                2. Important details
                3. Relevant examples
                4. Sources or references
                5. Summary
            """,
            
            TaskType.CODE_GENERATION: f"""
                Generate code for the following specification:
                {request.content}
                
                Requirements:
                1. Clean, readable code
                2. Proper error handling
                3. Documentation/comments
                4. Follow best practices
                5. Include example usage
            """,
            
            TaskType.CODE_REVIEW: f"""
                Review the following code or pull request:
                {request.content}
                
                Analyze:
                1. Code quality and style
                2. Potential bugs or issues
                3. Security concerns
                4. Performance considerations
                5. Suggestions for improvement
            """,
            
            TaskType.WEB_SCRAPING: f"""
                Create a web scraping solution for:
                {request.content}
                
                Include:
                1. URL parsing strategy
                2. Data extraction logic
                3. Error handling
                4. Rate limiting
                5. Data storage format
            """,
            
            TaskType.BROWSER_AUTOMATION: f"""
                Create browser automation for:
                {request.content}
                
                Provide:
                1. Step-by-step automation flow
                2. Element selection strategy
                3. Wait conditions
                4. Error recovery
                5. Validation checks
            """,
            
            TaskType.EMAIL_NOTIFICATION: f"""
                Create email notification for:
                {request.content}
                
                Include:
                1. Email subject and body
                2. Recipient handling
                3. Formatting (HTML/plain text)
                4. Attachment handling
                5. Send conditions
            """,
            
            TaskType.GENERAL: f"""
                Help with the following task:
                {request.content}
                
                Provide a comprehensive response with:
                1. Direct answer
                2. Detailed explanation
                3. Examples if applicable
                4. Additional considerations
                5. Next steps
            """
        }
        
        base_prompt = prompts.get(request.type, prompts[TaskType.GENERAL])
        
        # Add context if available
        if request.context:
            context_str = "\n".join([f"{k}: {v}" for k, v in request.context.items()])
            base_prompt = f"{base_prompt}\n\nAdditional Context:\n{context_str}"
        
        return base_prompt

    async def _generate(self, prompt: str, context: Optional[Dict] = None) -> str:
        """Generate response from Ollama."""
        try:
            payload = {
                "model": self.model,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0.7,
                    "top_p": 0.95,
                    "top_k": 40,
                    "num_predict": 8192,
                }
            }
            
            # Add context if available (for conversation continuity)
            if context and "ollama_context" in context:
                payload["context"] = context["ollama_context"]
            
            response = await self.client.post(
                f"{self.host}/api/generate",
                json=payload
            )
            
            if response.status_code == 200:
                data = response.json()
                return data.get("response", "")
            else:
                logger.error(f"Ollama API error: {response.text}")
                raise RuntimeError(f"Ollama API error: {response.status_code}")
                
        except Exception as e:
            logger.error(f"Error generating response: {e}")
            raise

    def _process_response(self, response: str, request: TaskRequest) -> Any:
        """Process Ollama response based on task type."""
        # For code-related tasks, try to extract code blocks
        if request.type in [TaskType.CODE_GENERATION, TaskType.WEB_SCRAPING, TaskType.BROWSER_AUTOMATION]:
            return self._extract_code(response)
        
        # For research, structure the response
        elif request.type == TaskType.RESEARCH:
            return self._structure_research(response)
        
        # For reviews, extract key points
        elif request.type == TaskType.CODE_REVIEW:
            return self._extract_review_points(response)
        
        # Default: return as-is
        return response

    def _extract_code(self, response: str) -> str:
        """Extract code from response."""
        import re
        
        # Look for code blocks
        code_pattern = r"```(?:python|javascript|typescript|bash|sh)?\n(.*?)\n```"
        matches = re.findall(code_pattern, response, re.DOTALL)
        
        if matches:
            # Return the largest code block
            return max(matches, key=len)
        
        # If no code blocks, look for indented code
        lines = response.split("\n")
        code_lines = []
        in_code = False
        
        for line in lines:
            if line.startswith("    ") or line.startswith("\t"):
                code_lines.append(line.lstrip())
                in_code = True
            elif in_code and line.strip() == "":
                code_lines.append("")
            elif in_code:
                break
        
        if code_lines:
            return "\n".join(code_lines)
        
        # Return full response if no code found
        return response

    def _structure_research(self, response: str) -> Dict[str, Any]:
        """Structure research response."""
        sections = {
            "summary": "",
            "key_findings": [],
            "details": "",
            "examples": [],
            "references": [],
            "next_steps": []
        }
        
        current_section = "details"
        lines = response.split("\n")
        
        for line in lines:
            lower_line = line.lower()
            
            if "summary" in lower_line or "conclusion" in lower_line:
                current_section = "summary"
            elif "finding" in lower_line or "key point" in lower_line:
                current_section = "key_findings"
            elif "example" in lower_line:
                current_section = "examples"
            elif "reference" in lower_line or "source" in lower_line:
                current_section = "references"
            elif "next step" in lower_line or "recommendation" in lower_line:
                current_section = "next_steps"
            
            # Add content to current section
            if line.strip():
                if current_section in ["key_findings", "examples", "references", "next_steps"]:
                    if line.strip().startswith(("-", "*", "•", "1", "2", "3")):
                        sections[current_section].append(line.strip().lstrip("-*•0123456789. "))
                elif current_section == "summary":
                    sections["summary"] += line + " "
                else:
                    sections["details"] += line + "\n"
        
        # Clean up
        sections["summary"] = sections["summary"].strip()
        sections["details"] = sections["details"].strip()
        
        return sections

    def _extract_review_points(self, response: str) -> Dict[str, Any]:
        """Extract review points from response."""
        review = {
            "overall_assessment": "",
            "strengths": [],
            "issues": [],
            "suggestions": [],
            "security_concerns": [],
            "performance_notes": []
        }
        
        current_section = "overall_assessment"
        lines = response.split("\n")
        
        for line in lines:
            lower_line = line.lower()
            
            if "strength" in lower_line or "good" in lower_line or "positive" in lower_line:
                current_section = "strengths"
            elif "issue" in lower_line or "problem" in lower_line or "bug" in lower_line:
                current_section = "issues"
            elif "suggest" in lower_line or "recommend" in lower_line or "improve" in lower_line:
                current_section = "suggestions"
            elif "security" in lower_line or "vulnerab" in lower_line:
                current_section = "security_concerns"
            elif "performance" in lower_line or "speed" in lower_line or "efficiency" in lower_line:
                current_section = "performance_notes"
            
            # Add content to current section
            if line.strip():
                if current_section in ["strengths", "issues", "suggestions", "security_concerns", "performance_notes"]:
                    if line.strip().startswith(("-", "*", "•", "1", "2", "3")):
                        review[current_section].append(line.strip().lstrip("-*•0123456789. "))
                else:
                    review["overall_assessment"] += line + " "
        
        review["overall_assessment"] = review["overall_assessment"].strip()
        
        return review

    async def shutdown(self):
        """Shutdown Ollama backup."""
        await self.client.aclose()
        logger.info("Ollama backup shutdown")
