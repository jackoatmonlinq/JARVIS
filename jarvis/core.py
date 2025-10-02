"""Core JARVIS assistant implementation."""

import asyncio
import logging
from typing import Any, Dict, List, Optional
from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field

from jarvis.config import settings
from jarvis.routers.gemini_router import GeminiRouter
from jarvis.executors.claude_executor import ClaudeExecutor
from jarvis.memory.chroma_memory import ChromaMemory
from jarvis.backup.ollama_backup import OllamaBackup
from jarvis.github.integration import GitHubIntegration
from jarvis.automation.task_scheduler import TaskScheduler


logger = logging.getLogger(__name__)


class SystemMode(str, Enum):
    """Operating modes for JARVIS."""
    
    PRIMARY = "primary"
    BACKUP = "backup"
    HYBRID = "hybrid"


class TaskType(str, Enum):
    """Types of tasks JARVIS can handle."""
    
    RESEARCH = "research"
    CODE_REVIEW = "code_review"
    CODE_GENERATION = "code_generation"
    WEB_SCRAPING = "web_scraping"
    BROWSER_AUTOMATION = "browser_automation"
    EMAIL_NOTIFICATION = "email_notification"
    GENERAL = "general"


class TaskRequest(BaseModel):
    """Request model for JARVIS tasks."""
    
    type: TaskType
    content: str
    context: Optional[Dict[str, Any]] = Field(default_factory=dict)
    priority: int = Field(default=5, ge=1, le=10)
    multimodal_input: Optional[Dict[str, Any]] = None


class TaskResponse(BaseModel):
    """Response model for JARVIS tasks."""
    
    task_id: str
    status: str
    result: Optional[Any] = None
    error: Optional[str] = None
    mode_used: SystemMode = SystemMode.PRIMARY
    execution_time: float = 0.0
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class JarvisAssistant:
    """Main JARVIS assistant class."""

    def __init__(self):
        """Initialize JARVIS assistant."""
        self.mode = SystemMode.PRIMARY
        self.router = None
        self.executor = None
        self.memory = None
        self.backup = None
        self.github = None
        self.scheduler = None
        self._initialized = False
        self._task_counter = 0

    async def initialize(self):
        """Initialize all components."""
        if self._initialized:
            return

        logger.info("Initializing JARVIS Assistant...")

        try:
            # Initialize primary components
            if settings.google_api_key:
                self.router = GeminiRouter()
                await self.router.initialize()

            if settings.anthropic_api_key:
                self.executor = ClaudeExecutor()
                await self.executor.initialize()

            # Initialize memory system
            self.memory = ChromaMemory()
            await self.memory.initialize()

            # Initialize backup system
            self.backup = OllamaBackup()
            if await self.backup.check_availability():
                logger.info("Backup system available")
            else:
                logger.warning("Backup system not available")

            # Initialize GitHub integration
            if settings.github_token:
                self.github = GitHubIntegration()
                await self.github.initialize()

            # Initialize task scheduler
            self.scheduler = TaskScheduler()
            await self.scheduler.initialize()

            self._initialized = True
            logger.info("JARVIS Assistant initialized successfully")

        except Exception as e:
            logger.error(f"Failed to initialize JARVIS: {e}")
            raise

    async def process_task(self, request: TaskRequest) -> TaskResponse:
        """Process a task request."""
        if not self._initialized:
            await self.initialize()

        self._task_counter += 1
        task_id = f"task_{self._task_counter:06d}"
        
        logger.info(f"Processing task {task_id}: {request.type}")
        
        start_time = asyncio.get_event_loop().time()
        response = TaskResponse(task_id=task_id, status="processing")

        try:
            # Route task based on type and availability
            if self.mode == SystemMode.BACKUP or not self._is_primary_available():
                response.mode_used = SystemMode.BACKUP
                result = await self._process_with_backup(request)
            else:
                result = await self._process_with_primary(request)

            response.result = result
            response.status = "completed"

        except Exception as e:
            logger.error(f"Task {task_id} failed: {e}")
            response.status = "failed"
            response.error = str(e)

            # Try backup if primary fails
            if response.mode_used == SystemMode.PRIMARY and self.backup:
                logger.info(f"Retrying task {task_id} with backup system")
                try:
                    response.mode_used = SystemMode.BACKUP
                    result = await self._process_with_backup(request)
                    response.result = result
                    response.status = "completed"
                    response.error = None
                except Exception as backup_error:
                    logger.error(f"Backup also failed: {backup_error}")
                    response.error = f"Primary: {e}, Backup: {backup_error}"

        response.execution_time = asyncio.get_event_loop().time() - start_time
        logger.info(f"Task {task_id} completed in {response.execution_time:.2f}s")
        
        return response

    async def _process_with_primary(self, request: TaskRequest) -> Any:
        """Process task with primary system."""
        # Route through Gemini for multimodal input
        if request.multimodal_input and self.router:
            routing_decision = await self.router.route(request)
            request.context["routing"] = routing_decision

        # Execute with Claude
        if self.executor:
            result = await self.executor.execute(request)
            
            # Update memory if needed
            if self.memory and request.type in [TaskType.CODE_GENERATION, TaskType.CODE_REVIEW]:
                await self.memory.update(request, result)
            
            return result
        
        raise ValueError("Primary system not available")

    async def _process_with_backup(self, request: TaskRequest) -> Any:
        """Process task with backup system."""
        if not self.backup:
            raise ValueError("Backup system not available")
        
        return await self.backup.process(request)

    def _is_primary_available(self) -> bool:
        """Check if primary system is available."""
        return bool(self.router or self.executor)

    async def research(self, query: str, depth: str = "standard") -> Dict[str, Any]:
        """Perform deep research on a topic."""
        request = TaskRequest(
            type=TaskType.RESEARCH,
            content=query,
            context={"depth": depth}
        )
        response = await self.process_task(request)
        return response.result

    async def review_pr(self, pull_number: int) -> Dict[str, Any]:
        """Review a GitHub pull request."""
        if not self.github:
            raise ValueError("GitHub integration not configured")
        
        request = TaskRequest(
            type=TaskType.CODE_REVIEW,
            content=f"Review PR #{pull_number}",
            context={"pr_number": pull_number}
        )
        response = await self.process_task(request)
        return response.result

    async def generate_code(self, specification: str) -> str:
        """Generate code based on specification."""
        request = TaskRequest(
            type=TaskType.CODE_GENERATION,
            content=specification
        )
        response = await self.process_task(request)
        return response.result

    async def schedule_task(self, task_spec: str) -> str:
        """Schedule a recurring task."""
        if not self.scheduler:
            raise ValueError("Task scheduler not configured")
        
        task_id = await self.scheduler.schedule(task_spec)
        return f"Task scheduled with ID: {task_id}"

    async def automate_browser(self, instruction: str) -> Any:
        """Automate browser tasks."""
        request = TaskRequest(
            type=TaskType.BROWSER_AUTOMATION,
            content=instruction
        )
        response = await self.process_task(request)
        return response.result

    async def shutdown(self):
        """Shutdown JARVIS assistant."""
        logger.info("Shutting down JARVIS Assistant...")
        
        if self.scheduler:
            await self.scheduler.shutdown()
        
        if self.memory:
            await self.memory.shutdown()
        
        if self.github:
            await self.github.shutdown()
        
        if self.executor:
            await self.executor.shutdown()
        
        if self.router:
            await self.router.shutdown()
        
        if self.backup:
            await self.backup.shutdown()
        
        self._initialized = False
        logger.info("JARVIS Assistant shutdown complete")
