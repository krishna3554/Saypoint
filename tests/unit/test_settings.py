import json
import os

from app.core.settings import Preferences, api_key, load_preferences, save_preferences


def test_preferences_only_persist_allowed_fields(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    preferences = Preferences(local_only=False, vision_model="gpt-4.1-mini")
    save_preferences(preferences)
    assert load_preferences() == preferences
    content = (tmp_path / "saypoint/settings.json").read_text()
    assert "OPENAI_API_KEY" not in content
    assert "transcript" not in json.loads(content)


def test_missing_or_corrupt_settings_fail_to_local_only(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    assert load_preferences().local_only
    folder = tmp_path / "saypoint"
    folder.mkdir()
    (folder / "settings.json").write_text('{"local_only": false, "unexpected": 1}')
    assert load_preferences().local_only


def test_secure_key_file_permissions_and_no_interpolation(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    directory = tmp_path / "saypoint"
    directory.mkdir()
    path = directory / ".env"
    path.write_text("OPENAI_API_KEY=synthetic-${DO_NOT_EXPAND}\n")
    path.chmod(0o600)
    assert api_key() == "synthetic-${DO_NOT_EXPAND}"
    path.chmod(0o644)
    # Other configured sources are absent in the synthetic test environment.
    assert api_key() != "synthetic-${DO_NOT_EXPAND}"
    assert os.stat(path).st_mode & 0o777 == 0o644
