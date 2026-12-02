"""Tests for install.py"""
import json
import os
import sys
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import install


class TestInstallMain:
    def test_basic_install_separates_cli_and_visual_config(self, tmp_path: Path):
        fake_home = tmp_path / "home"
        cli_dir = fake_home / ".gemini" / "antigravity-cli"
        cli_dir.mkdir(parents=True)

        # Pre-existing CLI settings with official statusLine properties
        cli_settings_path = cli_dir / "settings.json"
        cli_settings_path.write_text(
            json.dumps(
                {
                    "theme": "Default",
                    "statusLine": {
                        "padding": 1,
                        "stack_with_default": True,
                    },
                }
            ),
            encoding="utf-8",
        )

        # Legacy ~/.gemini/settings.json must NOT be touched
        legacy_settings_path = fake_home / ".gemini" / "settings.json"
        legacy_settings_path.write_text(json.dumps({"other": "keep"}), encoding="utf-8")

        with (
            patch("os.path.expanduser", return_value=str(fake_home)),
            patch("sys.argv", ["install.py"]),
            patch("sys.stdin", StringIO("n\n")),
            patch.dict(os.environ, {}, clear=True),
        ):
            install.main()

        dest_script = fake_home / ".gemini" / "statusline.py"
        assert dest_script.exists()

        cli_data = json.loads(cli_settings_path.read_text(encoding="utf-8"))
        assert "ui" not in cli_data
        assert cli_data["theme"] == "Default"
        assert cli_data["statusLine"] == {
            "type": "command",
            "command": f"python3 {dest_script}",
            "enabled": True,
            "padding": 1,
            "stack_with_default": True,
        }

        # Legacy settings.json untouched
        assert json.loads(legacy_settings_path.read_text(encoding="utf-8")) == {"other": "keep"}

        # Visual config stored in statusline_config.json
        sl_cfg_path = fake_home / ".gemini" / "statusline_config.json"
        assert sl_cfg_path.exists()
        sl_cfg = json.loads(sl_cfg_path.read_text(encoding="utf-8"))
        assert sl_cfg["statusline"]["nerdFonts"] is False

    def test_creates_gemini_and_cli_dirs(self, tmp_path: Path):
        fake_home = tmp_path / "fresh_home"
        fake_home.mkdir()

        with (
            patch("os.path.expanduser", return_value=str(fake_home)),
            patch("sys.argv", ["install.py", "--no-nerd-fonts"]),
        ):
            install.main()

        assert (fake_home / ".gemini").is_dir()
        assert (fake_home / ".gemini" / "antigravity-cli").is_dir()
        assert (fake_home / ".gemini" / "antigravity-cli" / "settings.json").is_file()
        assert (fake_home / ".gemini" / "statusline_config.json").is_file()

    def test_nerd_fonts_flag(self, tmp_path: Path):
        fake_home = tmp_path / "home"
        with (
            patch("os.path.expanduser", return_value=str(fake_home)),
            patch("sys.argv", ["install.py", "--nerd-fonts"]),
        ):
            install.main()

        sl_cfg = json.loads((fake_home / ".gemini" / "statusline_config.json").read_text(encoding="utf-8"))
        assert sl_cfg["statusline"]["nerdFonts"] is True
        cli_cfg = json.loads(
            (fake_home / ".gemini" / "antigravity-cli" / "settings.json").read_text(encoding="utf-8")
        )
        assert "ui" not in cli_cfg

    def test_no_nerd_fonts_flag(self, tmp_path: Path):
        fake_home = tmp_path / "home"
        with (
            patch("os.path.expanduser", return_value=str(fake_home)),
            patch("sys.argv", ["install.py", "--no-nerd-fonts"]),
        ):
            install.main()

        sl_cfg = json.loads((fake_home / ".gemini" / "statusline_config.json").read_text(encoding="utf-8"))
        assert sl_cfg["statusline"]["nerdFonts"] is False

    def test_preserves_existing_preferences_in_non_interactive_mode(self, tmp_path: Path):
        fake_home = tmp_path / "home"
        gemini_dir = fake_home / ".gemini"
        gemini_dir.mkdir(parents=True)
        cfg_path = gemini_dir / "statusline_config.json"
        cfg_path.write_text(
            json.dumps(
                {
                    "language": "us",
                    "statusline": {
                        "theme": "retro",
                        "nerdFonts": True,
                        "progressBarWidth": 14,
                    },
                    "footer": {"items": ["model-name", "quota"]},
                }
            ),
            encoding="utf-8",
        )

        non_tty = StringIO("")
        with (
            patch("os.path.expanduser", return_value=str(fake_home)),
            patch("sys.argv", ["install.py"]),
            patch("sys.stdin", non_tty),
            patch.dict(os.environ, {}, clear=True),
        ):
            install.main()

        sl_cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        assert sl_cfg["language"] == "us"
        assert sl_cfg["statusline"]["theme"] == "retro"
        assert sl_cfg["statusline"]["nerdFonts"] is True
        assert sl_cfg["statusline"]["progressBarWidth"] == 14
        assert sl_cfg["footer"] == {"items": ["model-name", "quota"]}

    def test_interactive_tty_yes(self, tmp_path: Path):
        fake_home = tmp_path / "home"

        class FakeTty(StringIO):
            def isatty(self) -> bool:
                return True

        with (
            patch("os.path.expanduser", return_value=str(fake_home)),
            patch("sys.argv", ["install.py"]),
            patch("sys.stdin", FakeTty("s\n")),
            patch("builtins.input", return_value="s"),
            patch.dict(os.environ, {}, clear=True),
        ):
            install.main()

        sl_cfg = json.loads((fake_home / ".gemini" / "statusline_config.json").read_text(encoding="utf-8"))
        assert sl_cfg["statusline"]["nerdFonts"] is True

    def test_copy_failure(self, tmp_path: Path):
        fake_home = tmp_path / "home"
        with (
            patch("os.path.expanduser", return_value=str(fake_home)),
            patch("shutil.copy", side_effect=PermissionError("denied")),
            pytest.raises(SystemExit),
        ):
            install.main()

    def test_env_var_nerdfonts(self, tmp_path: Path):
        fake_home = tmp_path / "home"
        with (
            patch("os.path.expanduser", return_value=str(fake_home)),
            patch("sys.argv", ["install.py"]),
            patch.dict(os.environ, {"ENABLE_NERDFONTS": "true"}),
        ):
            install.main()

        sl_cfg = json.loads((fake_home / ".gemini" / "statusline_config.json").read_text(encoding="utf-8"))
        assert sl_cfg["statusline"]["nerdFonts"] is True

    def test_env_var_no_nerdfonts(self, tmp_path: Path):
        fake_home = tmp_path / "home"
        with (
            patch("os.path.expanduser", return_value=str(fake_home)),
            patch("sys.argv", ["install.py"]),
            patch.dict(os.environ, {"ENABLE_NERDFONTS": "false"}),
        ):
            install.main()

        sl_cfg = json.loads((fake_home / ".gemini" / "statusline_config.json").read_text(encoding="utf-8"))
        assert sl_cfg["statusline"]["nerdFonts"] is False
