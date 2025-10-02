"""Tests for JARVIS core functionality."""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch

from jarvis.core import (
    JarvisAssistant,
    TaskRequest,
    TaskResponse,
    TaskType,
    SystemMode
)


@pytest.fixture
async def jarvis():
    """Create a JARVIS instance for testing."""
    assistant = JarvisAssistant()
    # Mock components to avoid requiring API keys
    assistant.router = AsyncMock()
    assistant.executor = AsyncMock()
    assistant.memory = AsyncMock()
    assistant.backup = AsyncMock()
    assistant.github = AsyncMock()
    assistant.scheduler = AsyncMock()
    assistant._initialized = True
    return assistant


@pytest.mark.asyncio
async def test_jarvis_initialization():
    """Test JARVIS initialization."""
    jarvis = JarvisAssistant()
    assert jarvis.mode == SystemMode.PRIMARY
    assert not jarvis._initialized
    assert jarvis._task_counter == 0


@pytest.mark.asyncio
async def test_process_task_basic(jarvis):
    """Test basic task processing."""
    request = TaskRequest(
        type=TaskType.GENERAL,
        content="Test task",
        priority=5
    )
    
    jarvis.executor.execute.return_value = "Task completed"
    
    response = await jarvis.process_task(request)
    
    assert response.status == "completed"
    assert response.result == "Task completed"
    assert response.task_id == "task_000001"
    assert response.mode_used == SystemMode.PRIMARY


@pytest.mark.asyncio
async def test_process_task_with_multimodal(jarvis):
    """Test task processing with multimodal input."""
    request = TaskRequest(
        type=TaskType.GENERAL,
        content="Analyze this image",
        multimodal_input={"image": "base64_image_data"}
    )
    
    jarvis.router.route.return_value = {
        "primary_handler": "claude_executor",
        "confidence": 0.9
    }
    jarvis.executor.execute.return_value = "Image analyzed"
    
    response = await jarvis.process_task(request)
    
    assert response.status == "completed"
    assert jarvis.router.route.called
    assert response.result == "Image analyzed"


@pytest.mark.asyncio
async def test_fallback_to_backup(jarvis):
    """Test fallback to backup system on primary failure."""
    request = TaskRequest(
        type=TaskType.GENERAL,
        content="Test task"
    )
    
    # Primary fails
    jarvis.executor.execute.side_effect = Exception("Primary failed")
    
    # Backup succeeds
    jarvis.backup.check_availability.return_value = True
    jarvis.backup.process.return_value = "Backup completed"
    
    response = await jarvis.process_task(request)
    
    assert response.status == "completed"
    assert response.result == "Backup completed"
    assert response.mode_used == SystemMode.BACKUP


@pytest.mark.asyncio
async def test_research_method(jarvis):
    """Test research convenience method."""
    jarvis.executor.execute.return_value = {
        "findings": ["result1", "result2"],
        "confidence": 0.85
    }
    
    result = await jarvis.research("AI developments", depth="deep")
    
    assert "findings" in result
    assert len(result["findings"]) == 2


@pytest.mark.asyncio
async def test_code_generation(jarvis):
    """Test code generation."""
    jarvis.executor.execute.return_value = "def hello():\n    print('Hello')"
    
    code = await jarvis.generate_code("Create a hello world function")
    
    assert "def hello" in code
    assert "print" in code


@pytest.mark.asyncio
async def test_task_scheduling(jarvis):
    """Test task scheduling."""
    jarvis.scheduler.schedule.return_value = "task_123"
    
    result = await jarvis.schedule_task("Run daily at 9am")
    
    assert "task_123" in result
    assert jarvis.scheduler.schedule.called


@pytest.mark.asyncio
async def test_shutdown(jarvis):
    """Test proper shutdown."""
    await jarvis.shutdown()
    
    assert jarvis.scheduler.shutdown.called
    assert jarvis.memory.shutdown.called
    assert jarvis.executor.shutdown.called
    assert not jarvis._initialized
