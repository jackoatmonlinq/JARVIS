"""Claude executor with SuperClaude Framework integration."""

import asyncio
import logging
from typing import Any, Dict, List, Optional
from datetime import datetime

from anthropic import AsyncAnthropic
from pydantic import BaseModel, Field

from jarvis.config import settings
from jarvis.core import TaskRequest, TaskType


logger = logging.getLogger(__name__)


class ExecutionContext(BaseModel):
    """Context for Claude execution."""
    
    task_id: str
    iteration: int = 0
    max_iterations: int = 5
    confidence_threshold: float = 0.6
    tools_used: List[str] = Field(default_factory=list)
    memory_context: Optional[Dict[str, Any]] = None


class ClaudeExecutor:
    """Executor using Claude with SuperClaude Framework capabilities."""

    def __init__(self):
        """Initialize Claude executor."""
        self.client = None
        self._initialized = False
        self._request_count = 0
        self._last_reset = asyncio.get_event_loop().time()
        
        # SuperClaude-inspired features
        self.agents = self._initialize_agents()
        self.commands = self._initialize_commands()

    def _initialize_agents(self) -> Dict[str, Dict[str, Any]]:
        """Initialize specialized agents (SuperClaude-inspired)."""
        return {
            "researcher": {
                "description": "Deep research with multi-hop reasoning",
                "capabilities": ["web_search", "document_analysis", "synthesis"],
                "max_depth": 5
            },
            "coder": {
                "description": "Code generation and review",
                "capabilities": ["code_generation", "testing", "refactoring"],
                "languages": ["python", "javascript", "typescript", "rust"]
            },
            "reviewer": {
                "description": "Code review and quality assurance",
                "capabilities": ["static_analysis", "security_scan", "performance_check"],
                "standards": ["PEP8", "ESLint", "Security"]
            },
            "architect": {
                "description": "System design and architecture",
                "capabilities": ["design_patterns", "scalability", "optimization"],
                "frameworks": ["microservices", "event-driven", "serverless"]
            },
            "automator": {
                "description": "Task automation and scripting",
                "capabilities": ["web_scraping", "browser_control", "api_integration"],
                "tools": ["playwright", "selenium", "requests"]
            }
        }

    def _initialize_commands(self) -> Dict[str, callable]:
        """Initialize slash commands (SuperClaude-inspired)."""
        return {
            "/research": self._cmd_research,
            "/code": self._cmd_code,
            "/review": self._cmd_review,
            "/test": self._cmd_test,
            "/optimize": self._cmd_optimize,
            "/document": self._cmd_document,
            "/refactor": self._cmd_refactor,
            "/debug": self._cmd_debug,
            "/profile": self._cmd_profile,
            "/secure": self._cmd_secure
        }

    async def initialize(self):
        """Initialize Claude client."""
        if self._initialized:
            return

        api_key = settings.get_secret_value(settings.anthropic_api_key)
        if not api_key:
            raise ValueError("Anthropic API key not configured")

        self.client = AsyncAnthropic(api_key=api_key)
        self._initialized = True
        logger.info("Claude executor initialized")

    async def execute(self, request: TaskRequest) -> Any:
        """Execute a task with Claude."""
        await self._check_rate_limit()

        context = ExecutionContext(
            task_id=f"exec_{datetime.utcnow().timestamp()}"
        )

        # Select appropriate agent
        agent = self._select_agent(request)
        
        # Check for slash commands
        if request.content.startswith("/"):
            return await self._execute_command(request, context)

        # Execute with selected agent
        return await self._execute_with_agent(request, agent, context)

    def _select_agent(self, request: TaskRequest) -> str:
        """Select the best agent for the task."""
        agent_mapping = {
            TaskType.RESEARCH: "researcher",
            TaskType.CODE_GENERATION: "coder",
            TaskType.CODE_REVIEW: "reviewer",
            TaskType.WEB_SCRAPING: "automator",
            TaskType.BROWSER_AUTOMATION: "automator",
        }
        return agent_mapping.get(request.type, "researcher")

    async def _execute_command(self, request: TaskRequest, context: ExecutionContext) -> Any:
        """Execute a slash command."""
        parts = request.content.split(maxsplit=1)
        command = parts[0]
        args = parts[1] if len(parts) > 1 else ""

        if command in self.commands:
            return await self.commands[command](args, request, context)
        else:
            logger.warning(f"Unknown command: {command}")
            return await self._execute_with_agent(request, "researcher", context)

    async def _execute_with_agent(
        self, 
        request: TaskRequest, 
        agent_name: str, 
        context: ExecutionContext
    ) -> Any:
        """Execute task with a specific agent."""
        agent = self.agents[agent_name]
        
        # Build system prompt with agent personality
        system_prompt = self._build_agent_prompt(agent, request)
        
        # Add self-reflection loop (claude-self-reflect inspired)
        best_response = None
        best_confidence = 0.0

        for iteration in range(context.max_iterations):
            context.iteration = iteration
            
            # Generate response
            response = await self._get_claude_response(
                system_prompt,
                request.content,
                context
            )
            
            # Self-evaluate response
            confidence = await self._evaluate_response(response, request)
            
            if confidence > best_confidence:
                best_response = response
                best_confidence = confidence
            
            # Check if we've reached satisfactory confidence
            if confidence >= context.confidence_threshold:
                logger.info(f"Achieved confidence {confidence:.2f} at iteration {iteration}")
                break
            
            # Refine prompt for next iteration
            system_prompt = self._refine_prompt(system_prompt, response, confidence)

        return {
            "response": best_response,
            "confidence": best_confidence,
            "agent": agent_name,
            "iterations": context.iteration + 1,
            "tools_used": context.tools_used
        }

    def _build_agent_prompt(self, agent: Dict[str, Any], request: TaskRequest) -> str:
        """Build system prompt for agent."""
        return f"""
        You are a specialized {agent['description']}.
        
        Your capabilities include: {', '.join(agent['capabilities'])}
        
        Task type: {request.type}
        Priority: {request.priority}
        Context: {request.context}
        
        Guidelines:
        1. Be thorough and accurate
        2. Use available tools when beneficial
        3. Provide actionable results
        4. Include confidence assessments
        5. Suggest follow-up actions when appropriate
        
        Remember to think step-by-step and show your reasoning.
        """

    async def _get_claude_response(
        self, 
        system_prompt: str, 
        user_prompt: str, 
        context: ExecutionContext
    ) -> str:
        """Get response from Claude."""
        try:
            message = await self.client.messages.create(
                model=settings.claude_model,
                max_tokens=8192,
                temperature=0.7,
                system=system_prompt,
                messages=[
                    {"role": "user", "content": user_prompt}
                ]
            )
            return message.content[0].text
        except Exception as e:
            logger.error(f"Claude API error: {e}")
            raise

    async def _evaluate_response(self, response: str, request: TaskRequest) -> float:
        """Evaluate response quality (self-reflection)."""
        eval_prompt = f"""
        Evaluate the quality of this response for the given task.
        
        Task: {request.content}
        Response: {response}
        
        Consider:
        1. Completeness (does it fully address the task?)
        2. Accuracy (is the information correct?)
        3. Clarity (is it well-explained?)
        4. Actionability (can it be acted upon?)
        5. Relevance (does it stay on topic?)
        
        Provide a confidence score from 0.0 to 1.0.
        Return only the numeric score.
        """

        try:
            eval_response = await self._get_claude_response(
                "You are an expert evaluator. Provide only a numeric confidence score.",
                eval_prompt,
                ExecutionContext(task_id="eval")
            )
            
            # Extract numeric score
            import re
            match = re.search(r"(\d+\.?\d*)", eval_response)
            if match:
                return min(1.0, float(match.group(1)))
        except Exception as e:
            logger.warning(f"Evaluation failed: {e}")
        
        return 0.5  # Default confidence

    def _refine_prompt(self, prompt: str, response: str, confidence: float) -> str:
        """Refine prompt based on previous response."""
        refinements = f"""
        
        Previous attempt confidence: {confidence:.2f}
        
        Please improve upon the previous response by:
        - Adding more detail where needed
        - Correcting any potential errors
        - Providing more concrete examples
        - Enhancing clarity and structure
        """
        
        return prompt + refinements

    async def _check_rate_limit(self):
        """Check and enforce rate limiting."""
        current_time = asyncio.get_event_loop().time()
        
        if current_time - self._last_reset > 60:
            self._request_count = 0
            self._last_reset = current_time
        
        if self._request_count >= settings.claude_requests_per_minute:
            wait_time = 60 - (current_time - self._last_reset)
            if wait_time > 0:
                logger.info(f"Rate limit reached, waiting {wait_time:.1f}s")
                await asyncio.sleep(wait_time)
                self._request_count = 0
                self._last_reset = asyncio.get_event_loop().time()
        
        self._request_count += 1

    # Command implementations
    async def _cmd_research(self, args: str, request: TaskRequest, context: ExecutionContext) -> Any:
        """Deep research command."""
        request.type = TaskType.RESEARCH
        return await self._execute_with_agent(request, "researcher", context)

    async def _cmd_code(self, args: str, request: TaskRequest, context: ExecutionContext) -> Any:
        """Code generation command."""
        request.type = TaskType.CODE_GENERATION
        return await self._execute_with_agent(request, "coder", context)

    async def _cmd_review(self, args: str, request: TaskRequest, context: ExecutionContext) -> Any:
        """Code review command."""
        request.type = TaskType.CODE_REVIEW
        return await self._execute_with_agent(request, "reviewer", context)

    async def _cmd_test(self, args: str, request: TaskRequest, context: ExecutionContext) -> Any:
        """Testing command."""
        request.context["test_type"] = "comprehensive"
        return await self._execute_with_agent(request, "reviewer", context)

    async def _cmd_optimize(self, args: str, request: TaskRequest, context: ExecutionContext) -> Any:
        """Optimization command."""
        request.context["optimization_target"] = "performance"
        return await self._execute_with_agent(request, "architect", context)

    async def _cmd_document(self, args: str, request: TaskRequest, context: ExecutionContext) -> Any:
        """Documentation command."""
        request.context["doc_style"] = "comprehensive"
        return await self._execute_with_agent(request, "coder", context)

    async def _cmd_refactor(self, args: str, request: TaskRequest, context: ExecutionContext) -> Any:
        """Refactoring command."""
        request.context["refactor_goals"] = ["readability", "maintainability", "performance"]
        return await self._execute_with_agent(request, "coder", context)

    async def _cmd_debug(self, args: str, request: TaskRequest, context: ExecutionContext) -> Any:
        """Debugging command."""
        request.context["debug_level"] = "detailed"
        return await self._execute_with_agent(request, "coder", context)

    async def _cmd_profile(self, args: str, request: TaskRequest, context: ExecutionContext) -> Any:
        """Profiling command."""
        request.context["profile_metrics"] = ["time", "memory", "cpu"]
        return await self._execute_with_agent(request, "architect", context)

    async def _cmd_secure(self, args: str, request: TaskRequest, context: ExecutionContext) -> Any:
        """Security audit command."""
        request.context["security_checks"] = ["vulnerabilities", "best_practices", "dependencies"]
        return await self._execute_with_agent(request, "reviewer", context)

    async def shutdown(self):
        """Shutdown Claude executor."""
        self._initialized = False
        logger.info("Claude executor shutdown")
