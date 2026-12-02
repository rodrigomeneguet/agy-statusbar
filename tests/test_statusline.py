"""Comprehensive tests for statusline.py (v2.0.0 / Antigravity CLI v1.5.x)."""
from datetime import datetime, timedelta, timezone
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from unittest.mock import MagicMock, mock_open, patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import statusline


# ==============================================================================
# format_tokens
# ==============================================================================
class TestFormatTokens:
    def test_none_returns_zero(self):
        assert statusline.format_tokens(None) == "0"

    def test_zero(self):
        assert statusline.format_tokens(0) == "0"

    def test_small_number(self):
        assert statusline.format_tokens(42) == "42"

    def test_boundary_999(self):
        assert statusline.format_tokens(999) == "999"

    def test_thousands(self):
        assert statusline.format_tokens(1000) == "1.0k"

    def test_thousands_with_fraction(self):
        assert statusline.format_tokens(1500) == "1.5k"

    def test_large_thousands(self):
        assert statusline.format_tokens(99999) == "100.0k"

    def test_millions(self):
        assert statusline.format_tokens(1000000) == "1.0M"

    def test_millions_with_fraction(self):
        assert statusline.format_tokens(1500000) == "1.5M"

    def test_large_millions(self):
        assert statusline.format_tokens(9999999) == "10.0M"

    def test_negative_number(self):
        result = statusline.format_tokens(-500)
        assert result == "-500" or result.endswith("k")

    def test_float_input(self):
        result = statusline.format_tokens(1500.7)
        assert "1" in result and "k" in result


# ==============================================================================
# get_git_branch & resolve_vcs_display
# ==============================================================================
class TestGetGitBranch:
    @patch("subprocess.run")
    def test_returns_branch_name(self, mock_run):
        mock_run.side_effect = [
            MagicMock(returncode=0, stdout="main\n"),
            MagicMock(returncode=0, stdout=""),
        ]
        result = statusline.get_git_branch("pt")
        assert result == "main"

    @patch("subprocess.run")
    def test_dirty_branch_adds_asterisk(self, mock_run):
        mock_run.side_effect = [
            MagicMock(returncode=0, stdout="main\n"),
            MagicMock(returncode=0, stdout=" M file.py\n"),
        ]
        result = statusline.get_git_branch("pt")
        assert result == "main*"

    @patch("subprocess.run")
    def test_passes_cwd_when_dir_exists(self, mock_run, tmp_path: Path):
        mock_run.side_effect = [
            MagicMock(returncode=0, stdout="feat/x\n"),
            MagicMock(returncode=0, stdout=""),
        ]
        result = statusline.get_git_branch("pt", cwd=str(tmp_path))
        assert result == "feat/x"
        assert mock_run.call_args_list[0].kwargs["cwd"] == str(tmp_path)

    @patch("subprocess.run")
    def test_git_not_installed_all_langs(self, mock_run):
        mock_run.side_effect = FileNotFoundError
        assert statusline.get_git_branch("pt") == "Sem controle de versão"
        assert statusline.get_git_branch("us") == "No VC"
        assert statusline.get_git_branch("zh-tw") == "無版本控制"
        assert statusline.get_git_branch("jp") == "バージョン管理なし"

    @patch("subprocess.run")
    def test_git_timeout(self, mock_run):
        mock_run.side_effect = subprocess.TimeoutExpired(cmd="git", timeout=0.8)
        result = statusline.get_git_branch("pt")
        assert result == "Sem controle de versão"

    @patch("subprocess.run")
    def test_branch_with_special_chars(self, mock_run):
        mock_run.side_effect = [
            MagicMock(returncode=0, stdout="feature/JIRA-123\n"),
            MagicMock(returncode=0, stdout=""),
        ]
        result = statusline.get_git_branch("pt")
        assert result == "feature/JIRA-123"


class TestResolveWorkspaceAndVcs:
    def test_workspace_priority_current_dir_over_cwd(self):
        data = {
            "cwd": "/tmp/start",
            "workspace": {"current_dir": "/tmp/current", "project_dir": "/tmp/proj"},
        }
        assert statusline.resolve_workspace_dir(data) == "/tmp/current"

    def test_workspace_fallback_to_cwd(self):
        data = {"cwd": "/tmp/start", "workspace": {}}
        assert statusline.resolve_workspace_dir(data) == "/tmp/start"

    @patch("statusline.get_git_branch")
    def test_vcs_non_git_skips_git_subprocess(self, mock_git):
        result = statusline.resolve_vcs_display({"vcs": {"type": "jj"}}, "pt", "/tmp/x")
        assert result == "jj"
        mock_git.assert_not_called()

    @patch("statusline.get_git_branch")
    def test_vcs_null_skips_git_subprocess(self, mock_git):
        result = statusline.resolve_vcs_display({"vcs": None}, "pt", "/tmp/x")
        assert result == "Sem controle de versão"
        mock_git.assert_not_called()

    @patch("statusline.get_git_branch")
    def test_full_cli_payload_without_vcs_skips_git(self, mock_git):
        result = statusline.resolve_vcs_display(
            {"product": "antigravity", "agent_state": "idle"},
            "us",
            "/tmp/x",
        )
        assert result == "No VC"
        mock_git.assert_not_called()

    @patch("statusline.get_git_branch", return_value="main*")
    def test_vcs_git_runs_git_in_workspace_dir(self, mock_git):
        result = statusline.resolve_vcs_display(
            {"vcs": {"type": "git"}},
            "pt",
            "/tmp/repo",
        )
        assert result == "main*"
        mock_git.assert_called_once_with("pt", cwd="/tmp/repo")


# ==============================================================================
# get_cli_memory_mb
# ==============================================================================
class TestGetCliMemoryMb:
    @patch("os.path.exists", return_value=True)
    @patch("builtins.open", new_callable=mock_open, read_data="VmRSS:\t  12345 kB\n")
    def test_reads_from_parent_process(self, mock_file, mock_exists):
        assert statusline.get_cli_memory_mb() == 12

    @patch("os.path.exists", return_value=True)
    @patch("builtins.open", new_callable=mock_open, read_data="")
    def test_no_vm_info_returns_zero(self, mock_file, mock_exists):
        assert statusline.get_cli_memory_mb() == 0

    @patch("os.path.exists", return_value=False)
    def test_proc_not_found_returns_zero(self, mock_exists):
        assert statusline.get_cli_memory_mb() == 0

    @patch("os.path.exists", return_value=True)
    @patch("builtins.open", side_effect=PermissionError)
    def test_permission_error_returns_zero(self, mock_file, mock_exists):
        assert statusline.get_cli_memory_mb() == 0


# ==============================================================================
# get_semantic_color & make_progress_bar
# ==============================================================================
class TestGetSemanticColor:
    def test_normal_thresholds(self):
        assert statusline.get_semantic_color(10, reverse=False) == statusline.GREEN
        assert statusline.get_semantic_color(25, reverse=False) == statusline.YELLOW
        assert statusline.get_semantic_color(50, reverse=False) == statusline.ORANGE
        assert statusline.get_semantic_color(75, reverse=False) == statusline.RED

    def test_reverse_thresholds(self):
        assert statusline.get_semantic_color(80, reverse=True) == statusline.GREEN
        assert statusline.get_semantic_color(60, reverse=True) == statusline.YELLOW
        assert statusline.get_semantic_color(30, reverse=True) == statusline.ORANGE
        assert statusline.get_semantic_color(10, reverse=True) == statusline.RED


class TestMakeProgressBar:
    def test_themes_and_clamping(self):
        assert "█" * 10 in statusline.make_progress_bar(150, "capsule", 10, False)
        assert "░" * 10 in statusline.make_progress_bar(-50, "capsule", 10, False)
        assert "■" * 10 in statusline.make_progress_bar(100, "retro", 10, False)
        assert "□" * 10 in statusline.make_progress_bar(0, "retro", 10, False)
        assert "●" in statusline.make_progress_bar(50, "minimal", 10, False)


# ==============================================================================
# get_model_color
# ==============================================================================
class TestGetModelColor:
    def test_claude_and_anthropic_names(self):
        assert statusline.get_model_color("Claude Sonnet 5.5") == "\033[38;2;221;80;19m"
        assert statusline.get_model_color("Claude Opus 5.5") == "\033[38;2;221;80;19m"

    def test_gemini_4_variants(self):
        gemini_blue = "\033[38;2;71;150;227m"
        assert statusline.get_model_color("Gemini 4 Hydrogen (High)") == gemini_blue
        assert statusline.get_model_color("Gemini 4 Argon (Medium)") == gemini_blue
        assert statusline.get_model_color("Gemini 4 Carbon (Low)") == gemini_blue
        assert statusline.get_model_color("Gemini 4 Neon (XHigh)") == gemini_blue

    def test_orchestrator(self):
        assert statusline.get_model_color("Orchestrator (Neon)") == statusline.MAGENTA

    def test_gpt(self):
        assert statusline.get_model_color("GPT-5") == "\033[38;2;116;170;156m"
        assert statusline.get_model_color("ChatGPT Plus") == "\033[38;2;116;170;156m"

    def test_unknown_and_none(self):
        assert statusline.get_model_color("SomeRandomModel") == statusline.BLUE
        assert statusline.get_model_color(None) == statusline.BLUE
        assert statusline.get_model_color("") == statusline.BLUE


# ==============================================================================
# strip_ansi & get_display_width
# ==============================================================================
class TestStripAnsiAndWidth:
    def test_strip_ansi(self):
        assert statusline.strip_ansi("\033[38;2;255;0;0mred\033[0m") == "red"
        assert statusline.strip_ansi("") == ""

    def test_get_display_width(self):
        assert statusline.get_display_width("hello") == 5
        assert statusline.get_display_width("\ue725") == 1
        assert statusline.get_display_width("\U000f0000") == 1
        assert statusline.get_display_width("📂") == 2
        assert statusline.get_display_width("ab📂") == 4
        # Variation selector should not add extra column width
        assert statusline.get_display_width("⚙️") == 2


# ==============================================================================
# format_reset_seconds & format_reset_time
# ==============================================================================
class TestFormatResetTime:
    def test_format_reset_seconds(self):
        assert statusline.format_reset_seconds(0) == "now"
        assert statusline.format_reset_seconds(120) == "2m"
        assert statusline.format_reset_seconds(3600) == "1h"
        assert statusline.format_reset_seconds(5400) == "1h 30m"
        assert statusline.format_reset_seconds(90000) == "1d 1h"
        assert statusline.format_reset_seconds(86400) == "1d"

    def test_now_and_past(self):
        now = datetime.now(timezone.utc)
        assert statusline.format_reset_time(now.isoformat().replace("+00:00", "Z")) == "now"
        past = now - timedelta(hours=1)
        assert statusline.format_reset_time(past.isoformat().replace("+00:00", "Z")) == "now"

    def test_epoch_zero_sentinel_returns_empty(self):
        assert statusline.format_reset_time("1970-01-01T00:00:00Z") == ""

    def test_future_hours_and_days(self):
        future_h = datetime.now(timezone.utc) + timedelta(hours=2)
        assert "h" in statusline.format_reset_time(future_h.isoformat().replace("+00:00", "Z"))
        future_d = datetime.now(timezone.utc) + timedelta(days=1, hours=5)
        assert "d" in statusline.format_reset_time(future_d.isoformat().replace("+00:00", "Z"))

    def test_invalid_format(self):
        assert statusline.format_reset_time("not-a-date") == ""


# ==============================================================================
# get_settings (priority: project > statusline_config.json > legacy)
# ==============================================================================
class TestGetSettings:
    def test_priority_order_project_over_statusline_config_over_legacy(self, tmp_path: Path):
        fake_home = tmp_path / "home"
        (fake_home / ".gemini" / "antigravity-cli").mkdir(parents=True)
        project_dir = tmp_path / "proj"
        (project_dir / ".gemini").mkdir(parents=True)

        # Legacy global + cli settings
        (fake_home / ".gemini" / "settings.json").write_text(
            json.dumps({"ui": {"language": "us", "statusline": {"theme": "minimal", "progressBarWidth": 8}}}),
            encoding="utf-8",
        )
        (fake_home / ".gemini" / "antigravity-cli" / "settings.json").write_text(
            json.dumps({"ui": {"language": "jp"}}),
            encoding="utf-8",
        )

        # Dedicated statusline_config.json overrides legacy
        (fake_home / ".gemini" / "statusline_config.json").write_text(
            json.dumps(
                {
                    "language": "zh-tw",
                    "statusline": {"theme": "retro", "nerdFonts": True},
                    "footer": {"items": ["model-name", "quota"]},
                }
            ),
            encoding="utf-8",
        )

        # Project settings overrides statusline_config.json
        (project_dir / ".gemini" / "settings.json").write_text(
            json.dumps({"ui": {"language": "pt"}}),
            encoding="utf-8",
        )

        with patch("os.path.expanduser", return_value=str(fake_home)):
            settings = statusline.get_settings(project_dir=str(project_dir))

        assert settings["ui"]["language"] == "pt"
        assert settings["ui"]["statusline"]["theme"] == "retro"
        assert settings["ui"]["statusline"]["nerdFonts"] is True
        assert settings["ui"]["statusline"]["progressBarWidth"] == 8
        assert settings["ui"]["footer"]["items"] == ["model-name", "quota"]

    def test_no_settings_files(self, tmp_path: Path):
        with patch("os.path.expanduser", return_value=str(tmp_path)):
            settings = statusline.get_settings(project_dir=str(tmp_path))
        assert settings == {}

    def test_corrupted_json_handled_gracefully(self, tmp_path: Path):
        fake_home = tmp_path / "home"
        (fake_home / ".gemini").mkdir(parents=True)
        (fake_home / ".gemini" / "statusline_config.json").write_text("{bad json", encoding="utf-8")
        with patch("os.path.expanduser", return_value=str(fake_home)):
            settings = statusline.get_settings(project_dir=str(tmp_path))
        assert settings == {}


# ==============================================================================
# Quota selection & agy usage --json fallback
# ==============================================================================
class TestQuotaSelection:
    def test_gemini_5h_and_weekly_and_argon_variant(self):
        quota = {
            "gemini-5h": {"remaining_fraction": 0.78, "reset_in_seconds": 6060},
            "gemini-weekly": {"remaining_fraction": 0.87, "reset_in_seconds": 520000},
            "gemini-argon-wtu-weekly": {"remaining_fraction": 0.42, "reset_in_seconds": 360000},
            "3p-5h": {"remaining_fraction": 1.0, "reset_time": "1970-01-01T00:00:00Z"},
            "3p-weekly": {"remaining_fraction": 1.0, "reset_time": "1970-01-01T00:00:00Z"},
        }

        # Hydrogen should ignore argon-specific bucket
        hydro = statusline._select_quota_windows(quota, "Gemini 4 Hydrogen (High)")
        assert int(hydro["5h"]["remaining_percentage"]) == 78
        assert hydro["weekly"]["id"] == "gemini-weekly"
        assert int(hydro["weekly"]["remaining_percentage"]) == 87
        assert hydro["5h"]["refreshes_in"] == "1h 41m"

        # Argon should prefer gemini-argon-wtu-weekly for weekly
        argon = statusline._select_quota_windows(quota, "Gemini 4 Argon (Medium)")
        assert argon["weekly"]["id"] == "gemini-argon-wtu-weekly"
        assert int(argon["weekly"]["remaining_percentage"]) == 42

    def test_third_party_pool_selection(self):
        quota = {
            "gemini-5h": {"remaining_fraction": 0.25, "reset_in_seconds": 1800},
            "gemini-weekly": {"remaining_fraction": 0.50, "reset_in_seconds": 86400},
            "3p-5h": {"remaining_fraction": 0.90, "reset_in_seconds": 7200},
            "3p-weekly": {"remaining_fraction": 0.95, "reset_in_seconds": 172800},
        }
        res = statusline._select_quota_windows(quota, "Claude Sonnet 5.5 (High)")
        assert res["5h"]["id"] == "3p-5h"
        assert int(res["5h"]["remaining_percentage"]) == 90
        assert res["weekly"]["id"] == "3p-weekly"
        assert int(res["weekly"]["remaining_percentage"]) == 95

    def test_disabled_buckets_are_ignored(self):
        quota = {
            "gemini-5h": {"remaining_fraction": 0.10, "disabled": True, "reset_in_seconds": 600},
            "gemini-weekly": {"remaining_fraction": 0.80, "reset_in_seconds": 86400},
        }
        res = statusline._select_quota_windows(quota, "Gemini 4 Hydrogen")
        assert "5h" not in res
        assert int(res["weekly"]["remaining_percentage"]) == 80

    def test_remaining_amount_and_reset_in_seconds_preference(self):
        future = (datetime.now(timezone.utc) + timedelta(hours=5)).isoformat().replace("+00:00", "Z")
        quota = {
            "future-5h": {
                "remaining_amount": 30,
                "limit": 100,
                "reset_in_seconds": 900,
                "reset_time": future,
            }
        }
        res = statusline._select_quota_windows(quota, "Unknown New Model")
        assert int(res["5h"]["remaining_percentage"]) == 30
        assert res["5h"]["refreshes_in"] == "15m"

    def test_bucket_percentage_omitted_fraction_with_valid_reset_is_zero(self):
        assert statusline._bucket_percentage({"reset_in_seconds": 1800}) == 0.0
        assert statusline._bucket_percentage({"reset_in_seconds": 0}) == 0.0
        assert statusline._bucket_percentage({"reset_time": "2026-12-02T16:00:00Z"}) == 0.0
        assert statusline._bucket_percentage({"reset_time": "1970-01-01T00:00:00Z"}) is None
        assert statusline._bucket_percentage({}) is None

        windows = statusline._select_quota_windows(
            {"gemini-5h": {"reset_in_seconds": 900}},
            "Gemini 4 Hydrogen",
        )
        assert windows["5h"]["remaining_percentage"] == 0.0
        assert windows["5h"]["refreshes_in"] == "15m"

    def test_parse_usage_json_from_real_v15_shape(self):
        usage_payload = {
            "status": "SUCCESS",
            "command": {
                "name": "usage",
                "data": {
                    "groups": [
                        {
                            "name": "Gemini Models",
                            "buckets": [
                                {
                                    "id": "gemini-weekly",
                                    "window": "weekly",
                                    "remaining_fraction": 0.8675,
                                    "reset_time": "2026-12-08T20:15:28Z",
                                },
                                {
                                    "id": "gemini-5h",
                                    "window": "5h",
                                    "remaining_fraction": 0.7847,
                                    "reset_time": "2026-12-02T15:49:43Z",
                                },
                            ],
                        },
                        {
                            "name": "Claude and GPT models",
                            "buckets": [
                                {
                                    "id": "3p-weekly",
                                    "window": "weekly",
                                    "remaining_fraction": 1,
                                    "reset_time": "1970-01-01T00:00:00Z",
                                },
                                {
                                    "id": "3p-5h",
                                    "window": "5h",
                                    "remaining_fraction": 1,
                                    "reset_time": "1970-01-01T00:00:00Z",
                                },
                            ],
                        },
                    ]
                },
            },
        }
        buckets = statusline.parse_usage_json(usage_payload)
        assert set(buckets.keys()) == {"gemini-weekly", "gemini-5h", "3p-weekly", "3p-5h"}
        assert buckets["gemini-5h"]["window"] == "5h"

    @patch("subprocess.run")
    def test_fetch_live_quota_sets_disable_hook_env(self, mock_run):
        mock_run.return_value = MagicMock(
            returncode=0,
            stdout=json.dumps(
                {
                    "command": {
                        "data": {
                            "groups": [
                                {
                                    "buckets": [
                                        {
                                            "id": "gemini-5h",
                                            "window": "5h",
                                            "remaining_fraction": 0.75,
                                            "reset_time": "2026-12-02T16:00:00Z",
                                        }
                                    ]
                                }
                            ]
                        }
                    }
                }
            ),
        )
        res = statusline.fetch_live_quota()
        assert res is not None
        assert "buckets" in res
        assert mock_run.call_args.kwargs["env"]["DISABLE_QUOTA_HOOK"] == "1"

    def test_quota_fallback_reads_cache_and_throttles_spawn(self, tmp_path: Path):
        cache_dir = tmp_path / ".gemini" / "tmp"
        cache_dir.mkdir(parents=True)
        cache_file = cache_dir / "real_quota_cache.json"
        cache_file.write_text(
            json.dumps(
                {
                    "updatedAt": int(time.time() * 1000),
                    "buckets": {
                        "gemini-5h": {"remaining_fraction": 0.65, "reset_in_seconds": 1800},
                        "gemini-weekly": {"remaining_fraction": 0.85, "reset_in_seconds": 86400},
                    },
                }
            ),
            encoding="utf-8",
        )
        with patch("subprocess.Popen") as mock_popen:
            windows = statusline._resolve_quota_windows({}, "Gemini 4 Hydrogen", str(cache_dir))
            mock_popen.assert_not_called()
        assert int(windows["5h"]["remaining_percentage"]) == 65
        assert int(windows["weekly"]["remaining_percentage"]) == 85

    def test_quota_backoff_blocks_repeated_spawn(self, tmp_path: Path):
        state_path = tmp_path / "quota_fetch_state.json"
        state_path.write_text(
            json.dumps({"in_flight_since": 0.0, "failures": 2, "next_retry_at": time.time() + 120}),
            encoding="utf-8",
        )
        assert statusline._is_quota_fetch_throttled(str(state_path)) is True

    def test_legacy_models_cache_fallback(self, tmp_path: Path):
        cache_dir = tmp_path / ".gemini" / "tmp"
        cache_dir.mkdir(parents=True)
        (cache_dir / "real_quota_cache.json").write_text(
            json.dumps(
                {
                    "updatedAt": int(time.time() * 1000),
                    "models": {
                        "gemini4hydrogen": {"remaining_percentage": 55.0, "refreshes_in": "2h"},
                    },
                }
            ),
            encoding="utf-8",
        )
        windows = statusline._resolve_quota_windows({}, "Gemini 4 Hydrogen", str(cache_dir))
        assert windows["other"]["remaining_percentage"] == 55.0

    def test_run_fetch_quota_cli_success_and_backoff(self, tmp_path: Path):
        fake_home = tmp_path / "home"
        with (
            patch("os.path.expanduser", side_effect=lambda p: p.replace("~", str(fake_home))),
            patch(
                "statusline.fetch_live_quota",
                return_value={"buckets": {"gemini-5h": {"remaining_fraction": 0.8}}, "updatedAt": 123},
            ),
        ):
            assert statusline._run_fetch_quota_cli() == 0

        cache_file = fake_home / ".gemini" / "tmp" / "real_quota_cache.json"
        assert cache_file.exists()

        with (
            patch("os.path.expanduser", side_effect=lambda p: p.replace("~", str(fake_home))),
            patch("statusline.fetch_live_quota", return_value=None),
        ):
            assert statusline._run_fetch_quota_cli() == 0

        state_file = fake_home / ".gemini" / "tmp" / "quota_fetch_state.json"
        state = json.loads(state_file.read_text(encoding="utf-8"))
        assert state["failures"] == 1
        assert state["next_retry_at"] > time.time()

    def test_trigger_background_quota_fetch_spawns_with_hook_guard(self, tmp_path: Path):
        cache_dir = tmp_path / "tmp"
        cache_dir.mkdir()
        with (
            patch("subprocess.Popen") as mock_popen,
            patch.dict(os.environ, {}, clear=True),
        ):
            statusline._trigger_background_quota_fetch(str(cache_dir))
            mock_popen.assert_called_once()
            assert mock_popen.call_args.kwargs["env"]["DISABLE_QUOTA_HOOK"] == "1"


# ==============================================================================
# main() integration tests for Antigravity CLI v1.5.x
# ==============================================================================
class TestMainV2:
    def _run_main(self, payload: dict, settings: dict, tmp_path: Path) -> tuple[str, str]:
        fake_home = tmp_path / "home"
        (fake_home / ".gemini" / "tmp").mkdir(parents=True, exist_ok=True)
        out = StringIO()
        err = StringIO()
        with (
            patch("os.path.expanduser", side_effect=lambda p: p.replace("~", str(fake_home))),
            patch("statusline.get_settings", return_value=settings),
            patch("statusline.get_cli_memory_mb", return_value=128),
            patch("sys.stdin", StringIO(json.dumps(payload))),
            patch("sys.stdout", out),
            patch("sys.stderr", err),
            patch.dict(os.environ, {"DISABLE_QUOTA_HOOK": "1"}),
        ):
            statusline.main()
        return statusline.strip_ansi(out.getvalue()), err.getvalue()

    def test_full_v15_payload_gemini4_5h_weekly_effort_state_mode_cost(self, tmp_path: Path):
        repo_dir = tmp_path / "my-project"
        repo_dir.mkdir()
        payload = {
            "cwd": str(repo_dir),
            "conversation_id": "conv-abc-123",
            "transcript_path": "/home/user/.gemini/antigravity/brain/conv-abc-123/transcript.jsonl",
            "email": "secret-user@example.com",
            "model": {
                "id": "gemini-4-hydrogen-high",
                "display_name": "Gemini 4 Hydrogen",
                "effort": "high",
            },
            "workspace": {"current_dir": str(repo_dir), "project_dir": str(repo_dir)},
            "version": "1.5.22",
            "product": "antigravity",
            "context_window": {
                "total_input_tokens": 50000,
                "total_output_tokens": 10000,
                "context_window_size": 1048576,
                "used_percentage": 14.2,
                "current_usage": {"input_tokens": 20000, "output_tokens": 500},
            },
            "quota": {
                "gemini-5h": {"remaining_fraction": 0.78, "reset_in_seconds": 3600},
                "gemini-weekly": {"remaining_fraction": 0.87, "reset_in_seconds": 518400},
            },
            "agent_state": "working",
            "vcs": {"type": "git"},
            "cycle_mode": "plan",
            "sandbox": {"enabled": True},
            "plan_tier": "Pro",
            "terminal_width": 200,
            "cost": {"total_usd": 0.42, "estimated": False},
        }
        settings = {
            "ui": {
                "language": "pt",
                "statusline": {"theme": "capsule"},
                "footer": {
                    "items": [
                        "agent-state",
                        "cycle-mode",
                        "sandbox",
                        "project-path",
                        "git-branch",
                        "model-name",
                        "context-used",
                        "token-count",
                        "quota",
                        "quota-reset-countdown",
                        "cost",
                        "plan-tier",
                        "memory-usage",
                    ]
                },
            }
        }
        with patch("statusline.get_git_branch", return_value="feat/v2*"):
            plain, err = self._run_main(payload, settings, tmp_path)

        assert "Trabalhando" in plain
        assert "Plano" in plain
        assert "Ativo" in plain
        assert "my-project" in plain
        assert "feat/v2*" in plain
        assert "Gemini 4 Hydrogen [high]" in plain
        assert "14.2%" in plain
        assert "50.0k / 1.0M" in plain
        assert "Cota: 5h 78%" in plain
        assert "7d 87%" in plain
        assert "Reset: 5h 1h · 7d 6d" in plain
        assert "$0.42" in plain
        assert "Pro" in plain
        assert "128MB" in plain
        # Privacy: email and transcript_path must never appear in stdout, stderr, or cache
        assert "secret-user@example.com" not in plain + err
        assert "transcript.jsonl" not in plain + err

    def test_third_party_model_and_disabled_bucket(self, tmp_path: Path):
        payload = {
            "model": {"id": "claude-sonnet-5-5-high", "display_name": "Claude Sonnet 5.5 (High)", "effort": "high"},
            "context_window": {"total_input_tokens": 12000, "remaining_percentage": 90.0, "context_window_size": 200000},
            "quota": {
                "gemini-5h": {"remaining_fraction": 0.15, "reset_in_seconds": 900},
                "3p-5h": {"remaining_fraction": 0.92, "reset_in_seconds": 7200},
                "3p-weekly": {"remaining_fraction": 0.50, "disabled": True, "reset_in_seconds": 86400},
            },
            "terminal_width": 160,
        }
        with patch("statusline.get_git_branch", return_value="main"):
            plain, _ = self._run_main(payload, {"ui": {"language": "us"}}, tmp_path)

        # Effort '(High)' already in display_name -> should not duplicate '[high]'
        assert "Claude Sonnet 5.5 (High)" in plain
        assert "[high]" not in plain
        # Computed from remaining_percentage=90 -> 10.0% used
        assert "10.0%" in plain
        # Selected 3p-5h (92%), ignored disabled 3p-weekly and gemini-5h
        assert "5h 92%" in plain
        assert "15%" not in plain

    def test_session_boot_null_fields_and_empty_conversation_id(self, tmp_path: Path):
        payload = {
            "cwd": str(tmp_path),
            "conversation_id": "",
            "model": None,
            "context_window": {
                "total_input_tokens": 0,
                "total_output_tokens": 0,
                "context_window_size": 0,
                "used_percentage": 0,
                "current_usage": None,
            },
            "agent_state": "idle",
            "sandbox": {"enabled": False},
            "terminal_width": 120,
        }
        with patch("statusline.get_git_branch", return_value="No VC"):
            plain, err = self._run_main(payload, {"ui": {"language": "pt"}}, tmp_path)

        assert err == ""
        assert "Sem modelo" in plain
        assert "Gemini 3.5 Flash" not in plain
        # Sandbox disabled and idle agent_state omitted under default footer
        assert "Sandbox" not in plain
        assert "Estado" not in plain
        # Empty conversation_id must NOT create ctx_.json or ctx_default.json
        tmp_dir = tmp_path / "home" / ".gemini" / "tmp"
        assert list(tmp_dir.glob("ctx_*.json")) == []

    def test_themes_i18n_nerdfonts_and_wrapping(self, tmp_path: Path):
        payload = {
            "model": {"display_name": "Gemini 4 Neon"},
            "context_window": {"total_input_tokens": 1000, "context_window_size": 100000, "used_percentage": 1.0},
            "quota": {"gemini-5h": {"remaining_fraction": 0.80, "reset_in_seconds": 1800}},
            "terminal_width": 44,
        }
        with patch("statusline.get_git_branch", return_value="main"):
            retro_plain, _ = self._run_main(
                payload,
                {"ui": {"language": "zh-tw", "statusline": {"theme": "retro", "nerdFonts": True}}},
                tmp_path,
            )
            wide_payload = dict(payload, terminal_width=140)
            minimal_plain, _ = self._run_main(
                wide_payload,
                {"ui": {"language": "jp", "statusline": {"theme": "minimal", "nerdFonts": False}}},
                tmp_path,
            )

        assert "╔[" in retro_plain
        assert "模型" in retro_plain
        assert retro_plain.count("\n") >= 2
        assert "│" in minimal_plain
        assert "モデル" in minimal_plain
        assert "●" in minimal_plain

    def test_empty_and_invalid_json(self, tmp_path: Path):
        out = StringIO()
        with patch("sys.stdin", StringIO("")), patch("sys.stdout", out):
            statusline.main()
        assert out.getvalue() == ""

        err = StringIO()
        with patch("sys.stdin", StringIO("{bad")), patch("sys.stderr", err):
            statusline.main()
        assert "JSON decode error" in err.getvalue()

    def test_context_cache_restores_used_percentage_when_payload_has_zero(self, tmp_path: Path):
        cache_dir = tmp_path / "tmp"
        cache_dir.mkdir()
        (cache_dir / "ctx_conv-zero.json").write_text(
            json.dumps(
                {
                    "total_input_tokens": 50000,
                    "total_output_tokens": 10000,
                    "used_percentage": 14.2,
                }
            ),
            encoding="utf-8",
        )
        payload = {
            "conversation_id": "conv-zero",
            "context_window": {
                "total_input_tokens": 0,
                "total_output_tokens": 0,
                "used_percentage": 0,
                "context_window_size": 1048576,
            },
        }
        total_in, ctx_size, used_pct = statusline._resolve_context_metrics(payload, str(cache_dir))
        assert total_in == 50000
        assert ctx_size == 1048576
        assert used_pct == 14.2

        # Fallback calculation when cache had tokens without used_percentage and payload sent used_percentage=0
        (cache_dir / "ctx_conv-calc.json").write_text(
            json.dumps({"total_input_tokens": 250000, "total_output_tokens": 5000}),
            encoding="utf-8",
        )
        payload_calc = {
            "conversation_id": "conv-calc",
            "context_window": {
                "total_input_tokens": 0,
                "total_output_tokens": 0,
                "used_percentage": 0,
                "context_window_size": 1000000,
            },
        }
        total_in2, _, used_pct2 = statusline._resolve_context_metrics(payload_calc, str(cache_dir))
        assert total_in2 == 250000
        assert used_pct2 == 25.0

    def test_capsule_preserves_bg_pill_across_internal_resets(self):
        bg_pill = "\033[48;2;44;46;58m"
        quota_val, quota_color, _ = statusline._format_quota_display(
            {
                "5h": {"remaining_percentage": 78.0, "refreshes_in": "1h"},
                "weekly": {"remaining_percentage": 87.0, "refreshes_in": "6d"},
            },
            theme="capsule",
            progress_width=8,
            na_label="N/D",
        )
        for nerd_fonts in (True, False):
            rendered = statusline._render_item(
                "quota",
                quota_val,
                quota_color,
                theme="capsule",
                nerd_fonts=nerd_fonts,
                lang_labels=statusline._ITEM_LABELS["pt"],
            )
            # Every internal RESET inside the pill body must be immediately followed by bg_pill
            # until the final RESET closing pill_content before the right cap.
            start_idx = rendered.index(bg_pill)
            end_marker = f"{statusline.RESET}\033[38;2;44;46;58m"
            end_idx = rendered.rindex(end_marker)
            pill_inner = rendered[start_idx:end_idx]
            parts = pill_inner.split(statusline.RESET)
            assert len(parts) >= 4
            for segment in parts[1:]:
                assert segment.startswith(bg_pill)
            assert rendered.endswith(statusline.RESET)
