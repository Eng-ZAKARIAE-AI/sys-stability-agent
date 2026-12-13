"""Desktop screenshot capture for Linux, Windows, and macOS."""

import base64
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

from config.settings import settings


def _image_result(filepath: Path) -> dict[str, str]:
    return {
        "filepath": str(filepath),
        "image_base64": base64.b64encode(filepath.read_bytes()).decode("ascii"),
        "error": "",
    }


def take_screenshot() -> dict[str, Any]:
    """
    Capture the local desktop and return the file path and base64 PNG image.

    Returns:
        dict with keys:
        - "filepath": str - path to saved PNG file
        - "image_base64": str - base64 encoded PNG data
        - "error": str - error message if capture failed (optional)
    """
    # Create timestamped filename
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    screenshot_dir = Path(tempfile.gettempdir()) / "agent_screenshots"
    filepath = screenshot_dir / f"screen_{timestamp}.png"
    try:
        screenshot_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        if settings.operating_system in ("windows", "macos"):
            from PIL import ImageGrab

            with ImageGrab.grab() as image:
                image.save(filepath, "PNG")
            return _image_result(filepath)
    except (ImportError, OSError, subprocess.SubprocessError) as exc:
        return {"filepath": "", "image_base64": "", "error": f"Screenshot failed: {exc}"}

    # Ensure DISPLAY is set for X11
    env = os.environ.copy()
    if "DISPLAY" not in env:
        env["DISPLAY"] = ":0"

    # Detect display server type
    session_type = env.get("XDG_SESSION_TYPE", "").lower()
    is_wayland = session_type == "wayland"

    # Build fallback command list based on environment
    commands = []

    # 1. gnome-screenshot (primary for Ubuntu GNOME)
    if shutil.which("gnome-screenshot"):
        commands.append(["gnome-screenshot", "-f", str(filepath)])

    # 2. grim (Wayland native)
    if is_wayland and shutil.which("grim"):
        commands.append(["grim", str(filepath)])

    # 3. scrot (X11)
    if not is_wayland and shutil.which("scrot"):
        commands.append(["scrot", str(filepath)])

    # 4. import (ImageMagick fallback)
    if shutil.which("import"):
        commands.append(["import", "-window", "root", str(filepath)])

    if not commands:
        return {
            "filepath": "",
            "image_base64": "",
            "error": (
                "No screenshot tool available. Install one of: "
                "gnome-screenshot (recommended), grim (Wayland), scrot (X11), or imagemagick (import)"
            ),
        }

    # Try each command in order
    last_error = ""
    for cmd in commands:
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
                env=env,
            )
            if result.returncode == 0 and filepath.exists() and filepath.stat().st_size > 0:
                return _image_result(filepath)
            else:
                last_error = (
                    f"Command '{' '.join(cmd)}' failed with exit code {result.returncode}: "
                    f"{result.stderr.strip()}"
                )
        except subprocess.TimeoutExpired:
            last_error = f"Command '{' '.join(cmd)}' timed out after 10 seconds"
        except OSError as exc:
            last_error = f"Command '{' '.join(cmd)}' raised OSError: {exc}"

    return {
        "filepath": "",
        "image_base64": "",
        "error": f"All screenshot methods failed. Last error: {last_error}",
    }
