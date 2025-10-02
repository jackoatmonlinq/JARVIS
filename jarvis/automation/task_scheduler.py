"""Task scheduler for JARVIS automation."""

import asyncio
import logging
from typing import Any, Dict, List, Optional, Callable
from datetime import datetime, timedelta
from enum import Enum
import json

import schedule
from pydantic import BaseModel, Field

from jarvis.config import settings


logger = logging.getLogger(__name__)


class TaskStatus(str, Enum):
    """Task status enumeration."""
    
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ScheduledTask(BaseModel):
    """Model for a scheduled task."""
    
    task_id: str
    name: str
    schedule: str  # cron-like schedule or interval
    command: str
    args: Dict[str, Any] = Field(default_factory=dict)
    status: TaskStatus = TaskStatus.PENDING
    last_run: Optional[datetime] = None
    next_run: Optional[datetime] = None
    run_count: int = 0
    error_count: int = 0
    enabled: bool = True
    created_at: datetime = Field(default_factory=datetime.utcnow)


class TaskScheduler:
    """Task scheduler for automating recurring tasks."""

    def __init__(self):
        """Initialize task scheduler."""
        self.tasks: Dict[str, ScheduledTask] = {}
        self._running = False
        self._scheduler_task = None
        self._task_counter = 0

    async def initialize(self):
        """Initialize task scheduler."""
        self._running = True
        
        # Load saved tasks (would typically load from database)
        await self._load_tasks()
        
        # Start scheduler loop
        self._scheduler_task = asyncio.create_task(self._scheduler_loop())
        
        logger.info("Task scheduler initialized")

    async def _load_tasks(self):
        """Load saved tasks from storage."""
        # Placeholder - would load from database/file
        pass

    async def _save_tasks(self):
        """Save tasks to storage."""
        # Placeholder - would save to database/file
        pass

    async def schedule(self, task_spec: str) -> str:
        """Schedule a new task."""
        self._task_counter += 1
        task_id = f"task_{self._task_counter:06d}"
        
        # Parse task specification
        task = self._parse_task_spec(task_spec, task_id)
        
        # Add to tasks
        self.tasks[task_id] = task
        
        # Save tasks
        await self._save_tasks()
        
        logger.info(f"Scheduled task {task_id}: {task.name}")
        
        return task_id

    def _parse_task_spec(self, spec: str, task_id: str) -> ScheduledTask:
        """Parse task specification."""
        # Simple parsing - in reality would be more sophisticated
        
        task = ScheduledTask(
            task_id=task_id,
            name="",
            schedule="",
            command=""
        )
        
        # Parse different formats
        spec_lower = spec.lower()
        
        if "daily at" in spec_lower:
            # Extract time
            import re
            time_match = re.search(r"(\d{1,2}):?(\d{2})?\s*(am|pm)?", spec_lower)
            if time_match:
                hour = int(time_match.group(1))
                minute = int(time_match.group(2) or 0)
                if time_match.group(3) == "pm" and hour < 12:
                    hour += 12
                task.schedule = f"daily_{hour:02d}:{minute:02d}"
                task.name = f"Daily task at {hour:02d}:{minute:02d}"
        
        elif "every" in spec_lower:
            # Parse interval
            if "hour" in spec_lower:
                task.schedule = "hourly"
                task.name = "Hourly task"
            elif "minute" in spec_lower:
                import re
                num_match = re.search(r"(\d+)", spec_lower)
                if num_match:
                    minutes = int(num_match.group(1))
                    task.schedule = f"every_{minutes}_minutes"
                    task.name = f"Every {minutes} minutes"
            elif "day" in spec_lower:
                task.schedule = "daily"
                task.name = "Daily task"
        
        # Extract command from spec
        if "scrape" in spec_lower:
            task.command = "web_scrape"
        elif "email" in spec_lower:
            task.command = "send_email"
        elif "backup" in spec_lower:
            task.command = "backup"
        elif "report" in spec_lower:
            task.command = "generate_report"
        else:
            task.command = "custom"
        
        # Set default name if not set
        if not task.name:
            task.name = f"Task: {spec[:50]}"
        
        # Calculate next run
        task.next_run = self._calculate_next_run(task.schedule)
        
        return task

    def _calculate_next_run(self, schedule_str: str) -> datetime:
        """Calculate next run time based on schedule."""
        now = datetime.utcnow()
        
        if schedule_str.startswith("daily_"):
            # Daily at specific time
            time_str = schedule_str.replace("daily_", "")
            hour, minute = map(int, time_str.split(":"))
            next_run = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
            if next_run <= now:
                next_run += timedelta(days=1)
            return next_run
        
        elif schedule_str.startswith("every_"):
            # Interval-based
            parts = schedule_str.split("_")
            if "minutes" in schedule_str:
                minutes = int(parts[1])
                return now + timedelta(minutes=minutes)
            elif "hours" in schedule_str:
                hours = int(parts[1])
                return now + timedelta(hours=hours)
        
        elif schedule_str == "hourly":
            return now + timedelta(hours=1)
        
        elif schedule_str == "daily":
            return now + timedelta(days=1)
        
        # Default to 1 hour from now
        return now + timedelta(hours=1)

    async def _scheduler_loop(self):
        """Main scheduler loop."""
        while self._running:
            try:
                now = datetime.utcnow()
                
                # Check each task
                for task_id, task in self.tasks.items():
                    if not task.enabled:
                        continue
                    
                    if task.next_run and task.next_run <= now:
                        if task.status != TaskStatus.RUNNING:
                            # Run task
                            asyncio.create_task(self._run_task(task))
                
                # Sleep for a short interval
                await asyncio.sleep(30)  # Check every 30 seconds
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Scheduler loop error: {e}")
                await asyncio.sleep(60)  # Wait longer on error

    async def _run_task(self, task: ScheduledTask):
        """Run a scheduled task."""
        logger.info(f"Running scheduled task: {task.name}")
        
        task.status = TaskStatus.RUNNING
        task.last_run = datetime.utcnow()
        
        try:
            # Execute task based on command
            result = await self._execute_command(task.command, task.args)
            
            task.status = TaskStatus.COMPLETED
            task.run_count += 1
            
            # Calculate next run
            task.next_run = self._calculate_next_run(task.schedule)
            
            logger.info(f"Task {task.name} completed successfully")
            
        except Exception as e:
            logger.error(f"Task {task.name} failed: {e}")
            task.status = TaskStatus.FAILED
            task.error_count += 1
            
            # Still schedule next run
            task.next_run = self._calculate_next_run(task.schedule)

    async def _execute_command(self, command: str, args: Dict[str, Any]) -> Any:
        """Execute a task command."""
        if command == "web_scrape":
            return await self._web_scrape(args)
        elif command == "send_email":
            return await self._send_email(args)
        elif command == "backup":
            return await self._backup(args)
        elif command == "generate_report":
            return await self._generate_report(args)
        else:
            logger.warning(f"Unknown command: {command}")
            return None

    async def _web_scrape(self, args: Dict[str, Any]) -> Any:
        """Perform web scraping task."""
        # Placeholder implementation
        logger.info(f"Web scraping with args: {args}")
        
        # Would typically use BeautifulSoup or Playwright here
        return {"status": "scraped", "data": []}

    async def _send_email(self, args: Dict[str, Any]) -> Any:
        """Send email notification."""
        if not settings.enable_email_notifications:
            logger.info("Email notifications disabled")
            return {"status": "skipped"}
        
        # Placeholder implementation
        logger.info(f"Sending email with args: {args}")
        
        # Would typically use SMTP here
        return {"status": "sent"}

    async def _backup(self, args: Dict[str, Any]) -> Any:
        """Perform backup task."""
        logger.info("Performing backup")
        
        # Would typically backup data/configurations here
        return {"status": "backed_up"}

    async def _generate_report(self, args: Dict[str, Any]) -> Any:
        """Generate report."""
        logger.info(f"Generating report with args: {args}")
        
        # Would typically generate and save/email report here
        return {"status": "generated", "report": {}}

    async def get_task(self, task_id: str) -> Optional[ScheduledTask]:
        """Get a specific task."""
        return self.tasks.get(task_id)

    async def list_tasks(self) -> List[ScheduledTask]:
        """List all scheduled tasks."""
        return list(self.tasks.values())

    async def cancel_task(self, task_id: str) -> bool:
        """Cancel a scheduled task."""
        if task_id in self.tasks:
            self.tasks[task_id].status = TaskStatus.CANCELLED
            self.tasks[task_id].enabled = False
            await self._save_tasks()
            logger.info(f"Cancelled task {task_id}")
            return True
        return False

    async def enable_task(self, task_id: str) -> bool:
        """Enable a disabled task."""
        if task_id in self.tasks:
            self.tasks[task_id].enabled = True
            self.tasks[task_id].status = TaskStatus.PENDING
            self.tasks[task_id].next_run = self._calculate_next_run(
                self.tasks[task_id].schedule
            )
            await self._save_tasks()
            logger.info(f"Enabled task {task_id}")
            return True
        return False

    async def disable_task(self, task_id: str) -> bool:
        """Disable a task."""
        if task_id in self.tasks:
            self.tasks[task_id].enabled = False
            await self._save_tasks()
            logger.info(f"Disabled task {task_id}")
            return True
        return False

    async def shutdown(self):
        """Shutdown task scheduler."""
        self._running = False
        
        # Cancel scheduler task
        if self._scheduler_task:
            self._scheduler_task.cancel()
            try:
                await self._scheduler_task
            except asyncio.CancelledError:
                pass
        
        # Save tasks before shutdown
        await self._save_tasks()
        
        logger.info("Task scheduler shutdown")
