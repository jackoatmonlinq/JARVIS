"""Main entry point for JARVIS assistant."""

import asyncio
import logging
import signal
import sys
from typing import Optional

import typer
from rich.console import Console
from rich.logging import RichHandler
from rich.prompt import Prompt
from rich.table import Table

from jarvis import JarvisAssistant, settings
from jarvis.core import TaskRequest, TaskType


# Configure logging
logging.basicConfig(
    level=settings.log_level,
    format="%(message)s",
    datefmt="[%X]",
    handlers=[RichHandler(rich_tracebacks=True)]
)
logger = logging.getLogger(__name__)

# CLI app
app = typer.Typer(
    name="JARVIS",
    help="Personal AI Assistant System",
    add_completion=False
)
console = Console()


class JarvisShell:
    """Interactive shell for JARVIS."""

    def __init__(self):
        """Initialize shell."""
        self.jarvis: Optional[JarvisAssistant] = None
        self.running = False

    async def start(self):
        """Start the JARVIS shell."""
        console.print("[bold green]🤖 JARVIS Assistant Starting...[/bold green]")
        
        # Initialize JARVIS
        self.jarvis = JarvisAssistant()
        await self.jarvis.initialize()
        
        self.running = True
        console.print("[bold green]✅ JARVIS Ready![/bold green]")
        console.print("Type 'help' for available commands or 'exit' to quit.\n")
        
        # Main interaction loop
        while self.running:
            try:
                # Get user input
                user_input = Prompt.ask("[bold cyan]JARVIS[/bold cyan]")
                
                if not user_input:
                    continue
                
                # Handle special commands
                if user_input.lower() == "exit":
                    break
                elif user_input.lower() == "help":
                    self.show_help()
                    continue
                elif user_input.lower() == "status":
                    await self.show_status()
                    continue
                
                # Process as task
                await self.process_input(user_input)
                
            except KeyboardInterrupt:
                console.print("\n[yellow]Interrupted by user[/yellow]")
                break
            except Exception as e:
                console.print(f"[red]Error: {e}[/red]")
                logger.exception("Shell error")
        
        # Cleanup
        await self.shutdown()

    async def process_input(self, user_input: str):
        """Process user input."""
        console.print("[dim]Processing...[/dim]")
        
        # Determine task type from input
        task_type = self.detect_task_type(user_input)
        
        # Create task request
        request = TaskRequest(
            type=task_type,
            content=user_input
        )
        
        # Process with JARVIS
        response = await self.jarvis.process_task(request)
        
        # Display result
        if response.status == "completed":
            console.print(f"[green]✅ Task completed in {response.execution_time:.2f}s[/green]")
            console.print(f"[bold]Mode:[/bold] {response.mode_used}")
            
            if isinstance(response.result, dict):
                for key, value in response.result.items():
                    console.print(f"[bold]{key}:[/bold] {value}")
            else:
                console.print(response.result)
        else:
            console.print(f"[red]❌ Task failed: {response.error}[/red]")

    def detect_task_type(self, user_input: str) -> TaskType:
        """Detect task type from user input."""
        lower_input = user_input.lower()
        
        if any(word in lower_input for word in ["research", "find", "search", "what", "how", "why"]):
            return TaskType.RESEARCH
        elif any(word in lower_input for word in ["code", "function", "class", "implement", "create"]):
            return TaskType.CODE_GENERATION
        elif any(word in lower_input for word in ["review", "check", "analyze", "pr", "pull request"]):
            return TaskType.CODE_REVIEW
        elif any(word in lower_input for word in ["scrape", "extract", "fetch", "download"]):
            return TaskType.WEB_SCRAPING
        elif any(word in lower_input for word in ["automate", "browser", "click", "fill"]):
            return TaskType.BROWSER_AUTOMATION
        elif any(word in lower_input for word in ["email", "notify", "send", "alert"]):
            return TaskType.EMAIL_NOTIFICATION
        else:
            return TaskType.GENERAL

    def show_help(self):
        """Show help information."""
        table = Table(title="JARVIS Commands", show_header=True)
        table.add_column("Command", style="cyan")
        table.add_column("Description", style="white")
        
        commands = [
            ("help", "Show this help message"),
            ("status", "Show system status"),
            ("exit", "Exit JARVIS"),
            ("/research <query>", "Perform deep research"),
            ("/code <spec>", "Generate code"),
            ("/review <pr>", "Review pull request"),
            ("/test <code>", "Test code"),
            ("/optimize <code>", "Optimize code"),
            ("/document <code>", "Generate documentation"),
            ("/secure <code>", "Security audit"),
        ]
        
        for cmd, desc in commands:
            table.add_row(cmd, desc)
        
        console.print(table)

    async def show_status(self):
        """Show system status."""
        table = Table(title="System Status", show_header=True)
        table.add_column("Component", style="cyan")
        table.add_column("Status", style="green")
        
        status_items = [
            ("Mode", self.jarvis.mode.value),
            ("Router", "✅" if self.jarvis.router else "❌"),
            ("Executor", "✅" if self.jarvis.executor else "❌"),
            ("Memory", "✅" if self.jarvis.memory else "❌"),
            ("Backup", "✅" if self.jarvis.backup else "❌"),
            ("GitHub", "✅" if self.jarvis.github else "❌"),
            ("Scheduler", "✅" if self.jarvis.scheduler else "❌"),
        ]
        
        for name, status in status_items:
            table.add_row(name, status)
        
        console.print(table)

    async def shutdown(self):
        """Shutdown JARVIS."""
        console.print("\n[yellow]Shutting down JARVIS...[/yellow]")
        if self.jarvis:
            await self.jarvis.shutdown()
        console.print("[green]Goodbye! 👋[/green]")


@app.command()
def shell():
    """Start interactive JARVIS shell."""
    shell = JarvisShell()
    asyncio.run(shell.start())


@app.command()
def research(
    query: str = typer.Argument(..., help="Research query"),
    depth: str = typer.Option("standard", help="Research depth (quick/standard/deep/exhaustive)")
):
    """Perform deep research on a topic."""
    async def run():
        jarvis = JarvisAssistant()
        await jarvis.initialize()
        result = await jarvis.research(query, depth)
        console.print(result)
        await jarvis.shutdown()
    
    asyncio.run(run())


@app.command()
def review(
    pr_number: int = typer.Argument(..., help="Pull request number")
):
    """Review a GitHub pull request."""
    async def run():
        jarvis = JarvisAssistant()
        await jarvis.initialize()
        result = await jarvis.review_pr(pr_number)
        console.print(result)
        await jarvis.shutdown()
    
    asyncio.run(run())


@app.command()
def generate(
    spec: str = typer.Argument(..., help="Code specification")
):
    """Generate code from specification."""
    async def run():
        jarvis = JarvisAssistant()
        await jarvis.initialize()
        code = await jarvis.generate_code(spec)
        console.print(code)
        await jarvis.shutdown()
    
    asyncio.run(run())


@app.command()
def version():
    """Show JARVIS version."""
    from jarvis import __version__
    console.print(f"JARVIS v{__version__}")


def main():
    """Main entry point."""
    try:
        app()
    except KeyboardInterrupt:
        console.print("\n[yellow]Interrupted by user[/yellow]")
        sys.exit(0)
    except Exception as e:
        console.print(f"[red]Fatal error: {e}[/red]")
        logger.exception("Fatal error")
        sys.exit(1)


if __name__ == "__main__":
    main()
