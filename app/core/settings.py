"""Only preferences go to disk; capture and question data are never settings."""

import os
import stat
import tempfile
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field


def config_dir():
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "saypoint"


class Preferences(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int = 1
    local_only: bool = True
    vision_model: str = Field(default="gpt-4.1-mini", pattern=r"^[a-zA-Z0-9._:-]{1,100}$")
    transcription_model: str = Field(
        default="gpt-4o-mini-transcribe", pattern=r"^[a-zA-Z0-9._:-]{1,100}$"
    )
    microphone_id: str = ""
    shortcut: str = "<Super><Alt>v"


def load_preferences():
    path = config_dir() / "settings.json"
    try:
        return Preferences.model_validate_json(path.read_text())
    except (OSError, ValueError):
        return Preferences()


def save_preferences(preferences):
    directory = config_dir()
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=directory, prefix="settings-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w") as stream:
            stream.write(preferences.model_dump_json(indent=2))
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, directory / "settings.json")
    finally:
        Path(temporary).unlink(missing_ok=True)


def api_key():
    """Read only approved local sources. Never log, return in UI, or write a key."""
    if os.environ.get("OPENAI_API_KEY", "").strip():
        return os.environ["OPENAI_API_KEY"].strip()
    from dotenv import dotenv_values

    for path in (config_dir() / ".env", Path(__file__).resolve().parents[2] / ".env.local"):
        if path.is_symlink() or not path.is_file():
            continue
        info = path.stat()
        if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) & 0o077:
            continue
        value = dotenv_values(path, interpolate=False).get("OPENAI_API_KEY")
        if value and value.strip():
            return value.strip()
    return None
