
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.prompt import Prompt, Confirm
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.text import Text

from app.agent import run_trendpilot
from app.memory import get_recent_generations, get_preferences


console = Console()


def show_banner():
    console.print()

    console.print(
        Panel.fit(
            "[bold bright_cyan]TREND[/bold bright_cyan]"
            "[bold white]PILOT[/bold white]\n"
            "[dim]AI-powered content intelligence and creation[/dim]",
            border_style="bright_cyan",
            padding=(1, 5),
        )
    )

    console.print(
        "[dim]Research. Create. Review. Save.[/dim]\n"
    )


def show_history():
    records = get_recent_generations(limit=10)

    if not records:
        console.print("[yellow]No saved generations yet.[/yellow]")
        return

    table = Table(
        title="Recent TrendPilot Generations",
        border_style="bright_cyan",
        show_lines=True,
    )

    table.add_column("ID", style="cyan", justify="center")
    table.add_column("Topic", style="bold white")
    table.add_column("Platform", style="green")
    table.add_column("Created At", style="dim")

    for record in records:
        table.add_row(
            str(record["id"]),
            record["topic"],
            record.get("platform") or "-",
            record["created_at"][:19],
        )

    console.print(table)


def show_preferences():
    preferences = get_preferences()

    if not preferences:
        console.print("[yellow]No saved preferences.[/yellow]")
        return

    table = Table(
        title="Saved User Preferences",
        border_style="bright_cyan",
    )

    table.add_column("Preference", style="cyan")
    table.add_column("Value", style="white")

    for key, value in preferences.items():
        table.add_row(key, str(value))

    console.print(table)


def show_result(result):
    console.print()

    summary = Table(
        title="Execution Summary",
        border_style="bright_cyan",
    )

    summary.add_column("Field", style="cyan")
    summary.add_column("Result", style="white")

    summary.add_row("Status", result.get("execution_status", "-"))
    summary.add_row("Generation ID", str(result.get("generation_id", "-")))
    summary.add_row("Review", result.get("review_status", "-"))
    summary.add_row("Review Score", str(result.get("review_score", "-")))
    summary.add_row("Research", "Enabled" if result.get("research_results") else "Disabled")
    summary.add_row("Saved", str(result.get("save_status", False)))

    console.print(summary)

    content = result.get("final_content", "")

    console.print(
        Panel(
            content or "No content generated.",
            title="[bold bright_cyan]TrendPilot Output[/bold bright_cyan]",
            border_style="cyan",
            padding=(1, 2),
        )
    )

    console.print(
        Panel(
            result.get("saved_file", "No saved file information."),
            title="Saved Output",
            border_style="green",
        )
    )


def create_content():
    console.rule("[bold bright_cyan]Create Content[/bold bright_cyan]")

    preferences = get_preferences()

    topic = Prompt.ask(
        "[bold cyan]Enter your topic[/bold cyan]"
    )

    if not topic.strip():
        console.print("[red]Topic cannot be empty.[/red]")
        return

    platform = Prompt.ask(
        "Target platform",
        default=preferences.get("default_platform", "LinkedIn"),
    )

    tone = Prompt.ask(
        "Content tone",
        default=preferences.get("default_tone", "Professional"),
    )

    audience = Prompt.ask(
        "Target audience",
        default=preferences.get("default_audience", "General audience"),
    )

    output_input = Prompt.ask(
        "Output types (post, script, titles)",
        default="post, script, titles",
    )

    allowed_outputs = {
        "post", "caption", "script", "reel",
        "titles", "title", "thumbnail"
    }

    output_types = [
        item.strip().lower()
        for item in output_input.split(",")
        if item.strip().lower() in allowed_outputs
    ]

    if not output_types:
        console.print("[red]Please select at least one valid output type.[/red]")
        return

    mode = Prompt.ask(
        "Execution mode",
        choices=["demo", "live"],
        default="demo",
    )

    if mode == "demo":
        console.print(
            "[yellow]Demo mode: content generation and review are simulated. "
            "No Gemma inference will occur.[/yellow]"
        )
    else:
        console.print(
            "[green]Live mode: uses Gemma through Ollama. "
            "A working model runtime is required.[/green]"
        )

    research_enabled = Confirm.ask(
        "Enable web and competitor research? (Uses Tavily credits)",
        default=(mode == "live"),
    )

    request = {
        "topic": topic,
        "platform": platform,
        "tone": tone,
        "audience": audience,
        "output_types": output_types,
        "research_enabled": research_enabled,
        "test_mode": mode == "demo",
    }

    try:
        with Progress(
            SpinnerColumn(style="bright_cyan"),
            TextColumn("[bold cyan]{task.description}"),
            console=console,
            transient=True,
        ) as progress:

            progress.add_task(
                "TrendPilot is processing your request...",
                total=None,
            )

            result = run_trendpilot(request)

        show_result(result)

    except Exception as exc:
        console.print(
            Panel(
                str(exc),
                title="[bold red]Execution Error[/bold red]",
                border_style="red",
            )
        )


def main():
    while True:
        console.print()

        show_banner()

        menu = Table(
            title="MAIN MENU",
            border_style="bright_cyan",
            show_header=False,
            box=None,
        )

        menu.add_column("Option", style="bright_cyan")
        menu.add_column("Action", style="white")

        menu.add_row("1", "Create Content")
        menu.add_row("2", "View Generation History")
        menu.add_row("3", "View Saved Preferences")
        menu.add_row("4", "Exit")

        console.print(menu)

        choice = Prompt.ask(
            "\n[bold cyan]Select an option[/bold cyan]",
            choices=["1", "2", "3", "4"],
            default="1",
        )

        if choice == "1":
            create_content()

        elif choice == "2":
            show_history()

        elif choice == "3":
            show_preferences()

        else:
            console.print(
                Panel.fit(
                    "[bold bright_cyan]Thank you for using TrendPilot![/bold bright_cyan]",
                    border_style="bright_cyan",
                )
            )
            break


if __name__ == "__main__":
    main()
