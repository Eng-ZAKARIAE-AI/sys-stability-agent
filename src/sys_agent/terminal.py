"""Interactive presentation shared by the agent's terminal sessions."""

import re
import time
from collections.abc import Iterator
from contextlib import contextmanager

import psutil
from rich.console import Console, Group
from rich.markdown import Markdown
from rich.padding import Padding
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich.theme import Theme

from config.settings import Settings

MINT = "#52f5c5"
VIOLET = "#b69bff"
AMBER = "#ffca75"
CORAL = "#ff768e"
MUTED = "#90a5bf"
LINE = "#425771"
DEVELOPER = "ZakariaELhaddouchi"
PORTFOLIO_URL = "https://zakariae-elhaddouchi.wuaze.com/"
THEME = Theme(
    {
        "markdown.strong": f"bold {MINT}",
        "markdown.code": f"bold {AMBER}",
        "markdown.h2": f"bold {VIOLET}",
        "markdown.item.bullet": MINT,
    }
)

# Keep the wordmark in fixed-width pieces so each part can have its own color.
LOGO = (
    ("██████ ██    ██ ██████", "    ╱╱", " █████  ██████ ██████ ██    ██ ███████"),
    ("██      ██  ██  ██    ", "   ╱╱ ", "██   ██ ██     ██     ████  ██    ██  "),
    ("██████   ████   ██████", "  ╱╱  ", "███████ ██ ███ █████  ██ ██ ██    ██  "),
    ("    ██    ██        ██", " ╱╱   ", "██   ██ ██  ██ ██     ██  ████    ██  "),
    ("██████    ██    ██████", "╱╱    ", "██   ██ ██████ ██████ ██    ██    ██  "),
)
SYSTEMS = {"windows": "Windows", "macos": "macOS", "linux": "Linux"}
COMMANDS = {
    "/status": "Refresh the session and local system snapshot",
    "/raw": "Show the last reply as plain text for copying",
    "/clear": "Redraw the screen and keep the conversation",
    "/help": "Show these local commands",
    "/exit": "Close the session",
}


def _clean(text: str) -> str:
    """Keep response text out of the terminal's control channel."""
    return re.sub(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]", "", text.replace("\r\n", "\n"))


def _meter(label: str, value: float, color: str) -> Text:
    filled = round(value / 10)
    return Text.assemble(
        (label + "  ", MUTED),
        ("▰" * filled, color if value < 90 else AMBER),
        ("▱" * (10 - filled), LINE),
        (f" {value:>3.0f}%", "bold"),
    )


class AgentConsole:
    def __init__(
        self,
        config: Settings,
        host: str,
        *,
        runtime: str = "Direct",
        console: Console | None = None,
    ) -> None:
        self.console = console or Console(theme=THEME, highlight=False, markup=False, emoji=False)
        self.interactive = self.console.is_interactive
        self.target = config.operating_system
        self.host = host
        self.runtime = runtime
        if config.local_llm:
            self.provider = f"Local  /  127.0.0.1:{config.llm_port}"
            self.model = _clean(config.llm_model_name)
            self._api_key = ""
        elif config.llm_provider.strip().lower() == "gemini":
            self.provider = "Gemini"
            self.model = _clean(config.gemini_model)
            self._api_key = config.gemini_api_key
        else:
            self.provider = "OpenRouter"
            self.model = _clean(config.openrouter_model)
            self._api_key = config.openrouter_api_key
        self.last_reply = ""
        self.turn = 0
        self.started = time.monotonic()

    @property
    def width(self) -> int:
        return min(100, self.console.width)

    def _heading(self, label: str, right: str, color: str = MINT) -> None:
        if not self.interactive:
            self.console.print(Text(f"{label}  {right}"))
            return
        line = Text.assemble(("  ▸ ", color), (label, f"bold {color}"))
        gap = self.width - line.cell_len - len(right) - 4
        if gap > 0:
            line.append(" " + "─" * gap + " ", LINE)
        else:
            line.append("  ")
        line.append(right, MUTED)
        self.console.print(line)

    def welcome(self) -> None:
        if self.interactive and self.width >= 72:
            self.console.print()
            gradient = ("#a2ffea", "#73ffdb", MINT, "#27dcbf", "#15bfb8")
            for (left, slash, right), color in zip(LOGO, gradient):
                self.console.print(
                    Text.assemble(
                        ("   " + left, color), (" " + slash + " ", VIOLET), (right, "#dbeafe")
                    )
                )
        if self.interactive and self.console.color_system and not self.console.legacy_windows:
            credit = Text("   Developed by ", MUTED)
            credit.append(DEVELOPER, f"underline {VIOLET} link {PORTFOLIO_URL}")
            self.console.print(credit)
        else:
            self.console.print(Text(f"Developed by {DEVELOPER}  {PORTFOLIO_URL}"), soft_wrap=True)
        self.status()
        if self.interactive:
            hints = Text("  ")
            for command in COMMANDS:
                hints.append(command, f"bold {MINT}")
                hints.append("   " if self.width >= 44 else " ")
            self.console.print(hints)
        else:
            self.console.print("Type /help for local commands or /exit to quit.")

    def status(self) -> None:
        local = self.target == self.host
        shell = "cmd.exe" if self.target == "windows" else "/bin/sh"
        access = "Approval required" if local else "Guidance only"
        self.console.print()
        self._heading("SYSTEM STABILITY AGENT", self.runtime.upper())
        fields = [
            ("TARGET", f"{SYSTEMS[self.target]}  /  {shell}", MINT),
            ("PROVIDER", self.provider, VIOLET),
            ("FIXES", access, AMBER),
            ("MODEL", self.model, "default"),
        ]
        if not self.interactive:
            for label, value, _ in fields:
                self.console.print(Text(f"{label:<10}{value}"))
        else:
            grid = Table.grid(padding=(0, 2), expand=True)
            columns = 2 if self.width >= 74 else 1
            for _ in range(columns):
                grid.add_column(style=MUTED, no_wrap=True)
                grid.add_column(ratio=1, overflow="fold")
            for index in range(0, len(fields), columns):
                row = []
                for label, value, color in fields[index : index + columns]:
                    row.extend([Text(label), Text(value, color)])
                grid.add_row(*row)
            body = Group(grid, Text(""), self._snapshot()) if local else grid
            self.console.print(Panel(body, border_style=LINE, padding=(0, 2), width=self.width))
        if not local:
            self.console.print(
                Text(f"  Local tools disabled. The host runs {SYSTEMS[self.host]}.", AMBER)
            )

    def _snapshot(self) -> Text:
        try:
            cpu = psutil.cpu_percent(interval=0.12)
            memory = psutil.virtual_memory().percent
            minutes = int(time.time() - psutil.boot_time()) // 60
        except (OSError, psutil.Error):
            return Text("Local metrics unavailable", MUTED)
        gap = "    " if self.width >= 74 else "\n"
        return Text.assemble(
            _meter("CPU", cpu, MINT),
            gap,
            _meter("RAM", memory, VIOLET),
            gap,
            ("UPTIME  ", MUTED),
            f"{minutes // 60}h {minutes % 60:02d}m",
        )

    def read(self) -> str | None:
        """Handle local shortcuts without forwarding them to the model."""
        while True:
            if self.interactive:
                self.console.print(
                    Text.assemble(
                        (f"\n  {self.turn + 1:02d}  ", MUTED),
                        ("operator", f"bold {MINT}"),
                        ("@" + self.target, VIOLET),
                        ("  ❯ ", f"bold {MINT}"),
                    ),
                    end="",
                )
            message = input("" if self.interactive else "You > ").strip()
            command = message.lower()
            if not message:
                continue
            if command in {"exit", "quit", "/exit", "/quit"}:
                return None
            if command == "/status":
                self.status()
            elif command == "/raw":
                self.console.print(Text(self.last_reply or "No reply yet."), soft_wrap=True)
            elif command == "/clear":
                if self.interactive:
                    self.console.clear()
                self.welcome()
            elif command == "/help":
                self._heading("LOCAL COMMANDS", "NO MODEL CALL")
                for name, description in COMMANDS.items():
                    self.console.print(Text.assemble((f"  {name:<10}", MINT), description))
            else:
                self.turn += 1
                self.started = time.monotonic()
                return message

    @contextmanager
    def pending(self, approved: bool) -> Iterator[None]:
        # A password prompt must never compete with a live spinner for the same line.
        if approved and self.target == self.host:
            self.console.print(Text("  APPROVAL  Intervention authorized by operator", AMBER))
        if self.interactive and not approved:
            with self.console.status(
                Text(f"Waiting for {self.provider}", MUTED), spinner="dots", spinner_style=MINT
            ):
                yield
        else:
            yield

    def reply(self, response: str) -> None:
        elapsed = time.monotonic() - self.started
        if self.interactive:
            self.console.print()
        self._heading(f"AGENT  /  {self.turn:02d}", f"{elapsed:.2f}s", VIOLET)
        self.last_reply = _clean(response)
        if not self.last_reply.strip():
            self.console.print(Text("  No text returned by the model.", AMBER))
        elif self.interactive:
            markdown = Markdown(self.last_reply, hyperlinks=False, code_theme="one-dark")
            self.console.print(Padding(markdown, (0, 2)), width=self.width)
        else:
            self.console.print(Text(self.last_reply), soft_wrap=True)

    def error(self, message: str) -> None:
        self._heading("ERROR", self.provider, CORAL)
        if self._api_key:
            message = message.replace(self._api_key, "[redacted]")
        self.console.print(Text("  " + _clean(message), CORAL))

    def close(self) -> None:
        noun = "turn" if self.turn == 1 else "turns"
        self.console.print(Text(f"\n  Session closed  /  {self.turn} {noun}", MUTED))
