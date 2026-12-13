"""Tests for the screenshot capture tool."""

import base64
import re
import subprocess
import sys
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from sys_agent.tools import screenshot
from sys_agent.tools.screenshot import take_screenshot

PNG = b"\x89PNG\r\n\x1a\nsynthetic"


@pytest.fixture(autouse=True)
def fake_desktop(monkeypatch, tmp_path):
    """Keep tests independent of the real desktop and its permissions."""
    monkeypatch.setattr(screenshot.settings, "operating_system", "linux")
    monkeypatch.setattr(screenshot.tempfile, "gettempdir", lambda: str(tmp_path))
    monkeypatch.setattr(screenshot.shutil, "which", lambda name: name == "gnome-screenshot")

    def capture(cmd, **kwargs):
        assert cmd[:2] == ["gnome-screenshot", "-f"]
        Path(cmd[-1]).write_bytes(PNG)
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr(screenshot.subprocess, "run", capture)


def test_take_screenshot_returns_dict():
    """Test that take_screenshot returns a dict with expected keys."""
    result = take_screenshot()
    assert isinstance(result, dict)
    assert "filepath" in result
    assert "image_base64" in result
    assert "error" in result


def test_take_screenshot_filepath_format(tmp_path):
    """Test that filepath follows expected naming pattern when successful."""
    result = take_screenshot()
    assert not result["error"]
    assert Path(result["filepath"]).parent == tmp_path / "agent_screenshots"
    assert re.search(r"screen_\d{8}_\d{6}\.png$", result["filepath"])


def test_take_screenshot_base64_valid():
    """Test that base64 string is valid and decodes to PNG when successful."""
    result = take_screenshot()
    if not result["error"] and result["image_base64"]:
        # Should be valid base64
        try:
            decoded = base64.b64decode(result["image_base64"])
            assert len(decoded) > 0
            # Check PNG signature (first 8 bytes)
            assert decoded[:8] == b"\x89PNG\r\n\x1a\n"
        except Exception as exc:  # noqa: BLE001
            pytest.fail(f"Invalid base64 or not a PNG: {exc}")


def test_take_screenshot_file_exists():
    """Test that file actually exists on disk when successful."""
    result = take_screenshot()
    if not result["error"]:
        path = Path(result["filepath"])
        assert path.exists(), f"Screenshot file not found at {result['filepath']}"
        assert path.stat().st_size > 0, "Screenshot file is empty"


def test_take_screenshot_directory_created(tmp_path):
    """Test that the screenshot directory is created."""
    take_screenshot()
    screenshot_dir = tmp_path / "agent_screenshots"
    assert screenshot_dir.exists(), "Screenshot directory was not created"
    assert screenshot_dir.is_dir(), "Screenshot path is not a directory"


@pytest.mark.parametrize("system", ["windows", "macos"])
def test_native_capture(monkeypatch, system):
    monkeypatch.setattr(screenshot.settings, "operating_system", system)
    image = SimpleNamespace(save=lambda path, fmt: path.write_bytes(PNG))
    grab = Mock(return_value=nullcontext(image))
    monkeypatch.setitem(sys.modules, "PIL", SimpleNamespace(ImageGrab=SimpleNamespace(grab=grab)))
    result = take_screenshot()
    grab.assert_called_once_with()
    assert not result["error"]
    assert base64.b64decode(result["image_base64"]) == PNG


def test_screenshot_in_headless_environment(monkeypatch):
    """Test behavior in headless environments (should return error gracefully)."""
    monkeypatch.setattr(screenshot.shutil, "which", lambda _: None)
    result = take_screenshot()
    assert "No screenshot tool available" in result["error"]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
