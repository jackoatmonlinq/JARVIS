"""ChromaDB memory system for codebase embeddings."""

import asyncio
import logging
from typing import Any, Dict, List, Optional
from datetime import datetime, timedelta
import hashlib
import json

import chromadb
from chromadb.config import Settings
import numpy as np

from jarvis.config import settings
from jarvis.core import TaskRequest, TaskType


logger = logging.getLogger(__name__)


class ChromaMemory:
    """Memory system using ChromaDB for embeddings."""

    def __init__(self):
        """Initialize ChromaDB memory."""
        self.client = None
        self.collection = None
        self._initialized = False
        self._last_update = None
        self._update_task = None

    async def initialize(self):
        """Initialize ChromaDB connection."""
        if self._initialized:
            return

        try:
            # Initialize ChromaDB client
            self.client = chromadb.PersistentClient(
                path=settings.chroma_persist_directory,
                settings=Settings(
                    anonymized_telemetry=False,
                    allow_reset=True
                )
            )
            
            # Get or create collection
            self.collection = self.client.get_or_create_collection(
                name=settings.chroma_collection_name,
                metadata={"description": "JARVIS codebase embeddings"}
            )
            
            self._initialized = True
            logger.info(f"ChromaDB initialized with collection: {settings.chroma_collection_name}")
            
            # Start periodic update task
            self._update_task = asyncio.create_task(self._periodic_update())
            
        except Exception as e:
            logger.error(f"Failed to initialize ChromaDB: {e}")
            raise

    async def _periodic_update(self):
        """Periodically update embeddings."""
        while self._initialized:
            try:
                await asyncio.sleep(settings.embedding_update_interval)
                await self.update_codebase_embeddings()
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Periodic update failed: {e}")

    async def update(self, request: TaskRequest, result: Any):
        """Update memory with task result."""
        try:
            # Generate unique ID for this memory
            memory_id = self._generate_id(request)
            
            # Prepare metadata
            metadata = {
                "task_type": request.type.value,
                "timestamp": datetime.utcnow().isoformat(),
                "priority": request.priority,
                "context": json.dumps(request.context) if request.context else "{}"
            }
            
            # Prepare document
            document = f"Task: {request.content}\nResult: {str(result)}"
            
            # Add to collection
            self.collection.add(
                ids=[memory_id],
                documents=[document],
                metadatas=[metadata]
            )
            
            logger.debug(f"Memory updated: {memory_id}")
            
        except Exception as e:
            logger.error(f"Failed to update memory: {e}")

    async def query(self, query: str, n_results: int = 5) -> List[Dict[str, Any]]:
        """Query memory for relevant information."""
        try:
            results = self.collection.query(
                query_texts=[query],
                n_results=n_results,
                include=["documents", "metadatas", "distances"]
            )
            
            # Format results
            formatted_results = []
            for i in range(len(results["ids"][0])):
                formatted_results.append({
                    "id": results["ids"][0][i],
                    "document": results["documents"][0][i],
                    "metadata": results["metadatas"][0][i],
                    "distance": results["distances"][0][i]
                })
            
            return formatted_results
            
        except Exception as e:
            logger.error(f"Memory query failed: {e}")
            return []

    async def update_codebase_embeddings(self):
        """Update embeddings for the codebase."""
        logger.info("Updating codebase embeddings...")
        
        try:
            # This would typically scan the GitHub repo and update embeddings
            # For now, we'll create a placeholder implementation
            
            from pathlib import Path
            import os
            
            # Scan local jarvis directory
            jarvis_path = Path("jarvis")
            if not jarvis_path.exists():
                logger.warning("Jarvis directory not found")
                return
            
            # Process Python files
            python_files = list(jarvis_path.rglob("*.py"))
            
            for file_path in python_files:
                try:
                    # Read file content
                    content = file_path.read_text(encoding="utf-8")
                    
                    # Generate ID based on file path
                    file_id = f"file_{file_path.as_posix().replace('/', '_')}"
                    
                    # Prepare metadata
                    metadata = {
                        "file_path": str(file_path),
                        "file_type": "python",
                        "last_modified": datetime.fromtimestamp(
                            os.path.getmtime(file_path)
                        ).isoformat(),
                        "size": len(content)
                    }
                    
                    # Upsert to collection
                    self.collection.upsert(
                        ids=[file_id],
                        documents=[content],
                        metadatas=[metadata]
                    )
                    
                except Exception as e:
                    logger.error(f"Failed to process {file_path}: {e}")
            
            self._last_update = datetime.utcnow()
            logger.info(f"Updated embeddings for {len(python_files)} files")
            
        except Exception as e:
            logger.error(f"Codebase embedding update failed: {e}")

    async def search_code(self, query: str, n_results: int = 10) -> List[Dict[str, Any]]:
        """Search codebase using semantic search."""
        try:
            results = self.collection.query(
                query_texts=[query],
                n_results=n_results,
                where={"file_type": "python"}  # Filter for code files
            )
            
            # Format results
            formatted_results = []
            for i in range(len(results["ids"][0]) if results["ids"] else 0):
                formatted_results.append({
                    "file": results["metadatas"][0][i].get("file_path", "unknown"),
                    "content": results["documents"][0][i][:500],  # First 500 chars
                    "relevance": 1.0 - results["distances"][0][i],
                    "metadata": results["metadatas"][0][i]
                })
            
            return formatted_results
            
        except Exception as e:
            logger.error(f"Code search failed: {e}")
            return []

    async def get_context_for_task(self, request: TaskRequest) -> Dict[str, Any]:
        """Get relevant context for a task from memory."""
        context = {
            "related_memories": [],
            "code_context": [],
            "similar_tasks": []
        }
        
        try:
            # Search for related memories
            memories = await self.query(request.content, n_results=3)
            context["related_memories"] = memories
            
            # For code-related tasks, search codebase
            if request.type in [TaskType.CODE_GENERATION, TaskType.CODE_REVIEW]:
                code_results = await self.search_code(request.content, n_results=5)
                context["code_context"] = code_results
            
            # Find similar previous tasks
            similar = self.collection.query(
                query_texts=[request.content],
                n_results=3,
                where={"task_type": request.type.value}
            )
            
            if similar["ids"]:
                for i in range(len(similar["ids"][0])):
                    context["similar_tasks"].append({
                        "document": similar["documents"][0][i],
                        "metadata": similar["metadatas"][0][i],
                        "similarity": 1.0 - similar["distances"][0][i]
                    })
            
        except Exception as e:
            logger.error(f"Failed to get context: {e}")
        
        return context

    def _generate_id(self, request: TaskRequest) -> str:
        """Generate unique ID for a memory entry."""
        content = f"{request.type}_{request.content}_{datetime.utcnow().isoformat()}"
        return hashlib.md5(content.encode()).hexdigest()

    async def cleanup_old_memories(self):
        """Clean up memories older than retention period."""
        try:
            cutoff_date = datetime.utcnow() - timedelta(days=settings.memory_retention_days)
            
            # Query all memories
            all_results = self.collection.get(include=["metadatas"])
            
            # Find old memories
            ids_to_delete = []
            for i, metadata in enumerate(all_results["metadatas"]):
                if "timestamp" in metadata:
                    timestamp = datetime.fromisoformat(metadata["timestamp"])
                    if timestamp < cutoff_date:
                        ids_to_delete.append(all_results["ids"][i])
            
            # Delete old memories
            if ids_to_delete:
                self.collection.delete(ids=ids_to_delete)
                logger.info(f"Cleaned up {len(ids_to_delete)} old memories")
                
        except Exception as e:
            logger.error(f"Memory cleanup failed: {e}")

    async def shutdown(self):
        """Shutdown ChromaDB memory."""
        self._initialized = False
        
        # Cancel update task
        if self._update_task:
            self._update_task.cancel()
            try:
                await self._update_task
            except asyncio.CancelledError:
                pass
        
        logger.info("ChromaDB memory shutdown")
