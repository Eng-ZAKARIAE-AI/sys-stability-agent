from pathlib import Path, PureWindowsPath


def create_desktop_text_file(relative_path: str, content: str) -> str:
    """Create a Markdown or text file under the user's Desktop, including parent folders."""
    relative = Path(relative_path)
    windows_relative = PureWindowsPath(relative_path)
    if (
        not relative_path.strip()
        or relative.is_absolute()
        or windows_relative.is_absolute()
        or windows_relative.drive
        or ".." in relative.parts
        or ".." in windows_relative.parts
        or relative.suffix.lower() not in {".md", ".txt"}
    ):
        return "Error: provide a relative .md or .txt path under the Desktop."

    desktop = (Path.home() / "Desktop").resolve()
    target = (desktop / relative).resolve()
    try:
        target.relative_to(desktop)
    except ValueError:
        return "Error: the file path must stay under the Desktop."

    target.parent.mkdir(parents=True, exist_ok=True)
    target = (desktop / relative).resolve()
    try:
        target.relative_to(desktop)
    except ValueError:
        return "Error: the file path must stay under the Desktop."

    try:
        with target.open("x", encoding="utf-8", newline="\n") as text_file:
            text_file.write(content)
    except FileExistsError:
        return f"Error: file already exists: {target}"

    return f"Created {target}"
