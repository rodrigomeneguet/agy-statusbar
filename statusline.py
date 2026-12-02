#!/usr/bin/env python3
"""Cyberpunk-themed statusline for the Antigravity CLI (agy v1.5.x).

Renders a terminal status bar with payload-first quota tracking (5h + weekly),
context monitoring, workspace/VCS detection, agent state, and multi-theme
rendering using Python 3.10+ standard library only.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
import os
import re
import subprocess
import sys
import time
from typing import Any
import unicodedata

# Cache and throttle intervals
CACHE_TTL_MS = 30000
QUOTA_LOCK_TTL_S = 15.0
QUOTA_BACKOFF_BASE_S = 30.0
QUOTA_BACKOFF_MAX_S = 300.0

# Subprocess timeouts in seconds
GIT_TIMEOUT = 0.8
USAGE_TIMEOUT = 10.0

# Model family and variant identifiers
_THIRD_PARTY_TOKENS = (
    "claude",
    "gpt",
    "chatgpt",
    "openai",
    "anthropic",
    "sonnet",
    "opus",
    "haiku",
)
_GEMINI_FAMILY_TOKENS = (
    "gemini",
    "orchestrator",
    "hydrogen",
    "argon",
    "carbon",
    "neon",
)
_GEMINI_VARIANT_TOKENS = ("argon", "neon", "carbon", "hydrogen")

DEFAULT_FOOTER_ITEMS = [
    "project-path",
    "git-branch",
    "model-name",
    "context-used",
    "token-count",
    "quota",
    "cycle-mode",
    "agent-state",
    "sandbox",
    "cost",
    "memory-usage",
    "quota-reset-countdown",
]


def _log(msg: str) -> None:
    """Log diagnostic messages to stderr."""
    sys.stderr.write(f"statusline: {msg}\n")


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

# ANSI Macchiato / Cyberpunk Neon palette
RESET = "\033[0m"
BOLD = "\033[1m"
GRAY = "\033[38;2;147;153;178m"
GREEN = "\033[38;2;166;227;161m"
YELLOW = "\033[38;2;249;226;175m"
ORANGE = "\033[38;2;250;179;135m"
RED = "\033[38;2;243;139;168m"
BLUE = "\033[38;2;137;180;250m"
MAGENTA = "\033[38;2;203;166;247m"
CYAN = "\033[38;2;137;220;235m"

_NO_VC_LABELS = {
    "zh-tw": "無版本控制",
    "jp": "バージョン管理なし",
    "pt": "Sem controle de versão",
    "us": "No VC",
}

_NO_MODEL_LABELS = {
    "zh-tw": "未選擇模型",
    "jp": "モデル未選択",
    "pt": "Sem modelo",
    "us": "No model",
}

_NA_LABELS = {
    "zh-tw": "無",
    "jp": "なし",
    "pt": "N/D",
    "us": "N/A",
}

_AGENT_STATE_LABELS = {
    "pt": {
        "idle": "Pronto",
        "working": "Trabalhando",
        "tool_use": "Ferramenta",
        "reviewing": "Revisando",
        "authenticating": "Autenticando",
        "initializing": "Inicializando",
        "error": "Erro",
    },
    "us": {
        "idle": "Idle",
        "working": "Working",
        "tool_use": "Tool Use",
        "reviewing": "Reviewing",
        "authenticating": "Authenticating",
        "initializing": "Initializing",
        "error": "Error",
    },
    "zh-tw": {
        "idle": "待命",
        "working": "執行中",
        "tool_use": "使用工具",
        "reviewing": "審查中",
        "authenticating": "驗證中",
        "initializing": "初始化",
        "error": "錯誤",
    },
    "jp": {
        "idle": "待機中",
        "working": "実行中",
        "tool_use": "ツール実行",
        "reviewing": "確認中",
        "authenticating": "認証中",
        "initializing": "初期化中",
        "error": "エラー",
    },
}

_AGENT_STATE_COLORS = {
    "idle": GREEN,
    "working": CYAN,
    "tool_use": BLUE,
    "reviewing": YELLOW,
    "authenticating": YELLOW,
    "initializing": GRAY,
    "error": RED,
}

_CYCLE_MODE_LABELS = {
    "pt": {
        "plan": "Plano",
        "accept-edits": "Aceitar Edições",
        "auto": "Auto",
    },
    "us": {
        "plan": "Plan",
        "accept-edits": "Accept Edits",
        "auto": "Auto",
    },
    "zh-tw": {
        "plan": "規劃",
        "accept-edits": "自動編輯",
        "auto": "自動",
    },
    "jp": {
        "plan": "計画",
        "accept-edits": "編集許可",
        "auto": "自動",
    },
}

_CYCLE_MODE_COLORS = {
    "plan": MAGENTA,
    "accept-edits": YELLOW,
    "auto": ORANGE,
}

_SANDBOX_ON_LABELS = {
    "pt": "Ativo",
    "us": "On",
    "zh-tw": "開啟",
    "jp": "有効",
}

_ITEM_LABELS = {
    "pt": {
        "project-path": "Projeto",
        "git-branch": "Git",
        "model-name": "Modelo",
        "context-used": "Contexto",
        "token-count": "Tokens",
        "quota": "Cota",
        "quota-reset-countdown": "Reset",
        "memory-usage": "RAM",
        "agent-state": "Estado",
        "cycle-mode": "Modo",
        "cost": "Custo",
        "plan-tier": "Plano",
        "sandbox": "Sandbox",
    },
    "us": {
        "project-path": "Project",
        "git-branch": "Git",
        "model-name": "Model",
        "context-used": "Context",
        "token-count": "Tokens",
        "quota": "Quota",
        "quota-reset-countdown": "Reset",
        "memory-usage": "RAM",
        "agent-state": "State",
        "cycle-mode": "Mode",
        "cost": "Cost",
        "plan-tier": "Plan",
        "sandbox": "Sandbox",
    },
    "zh-tw": {
        "project-path": "專案",
        "git-branch": "Git 分支",
        "model-name": "模型",
        "context-used": "Context",
        "token-count": "Token",
        "quota": "額度",
        "quota-reset-countdown": "重置",
        "memory-usage": "記憶體",
        "agent-state": "狀態",
        "cycle-mode": "模式",
        "cost": "費用",
        "plan-tier": "方案",
        "sandbox": "沙盒",
    },
    "jp": {
        "project-path": "プロジェクト",
        "git-branch": "Gitブランチ",
        "model-name": "モデル",
        "context-used": "コンテキスト",
        "token-count": "トークン数",
        "quota": "クオータ",
        "quota-reset-countdown": "リセット",
        "memory-usage": "メモリ",
        "agent-state": "状態",
        "cycle-mode": "モード",
        "cost": "コスト",
        "plan-tier": "プラン",
        "sandbox": "サンドボックス",
    },
}

_ICONS_NERD = {
    "project-path": "",
    "git-branch": "",
    "model-name": "󰚩",
    "context-used": "",
    "token-count": "",
    "quota": "⚡",
    "quota-reset-countdown": "",
    "memory-usage": "",
    "agent-state": "",
    "cycle-mode": "",
    "cost": "",
    "plan-tier": "",
    "sandbox": "",
}

_ICONS_UNICODE = {
    "project-path": "📂",
    "git-branch": "🌿",
    "model-name": "🤖",
    "context-used": "📊",
    "token-count": "🪙",
    "quota": "⚡",
    "quota-reset-countdown": "⏳",
    "memory-usage": "💻",
    "agent-state": "🔄",
    "cycle-mode": "🔀",
    "cost": "💰",
    "plan-tier": "👑",
    "sandbox": "🔒",
}


def format_tokens(n: int | float | None) -> str:
    """Format token count to human-readable string (e.g., 1500 -> '1.5k')."""
    if n is None:
        return "0"
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if n >= 1_000:
        return f"{n / 1_000:.1f}k"
    return str(n)


def _no_vc_label(lang: str) -> str:
    """Return localized 'No VC' fallback label."""
    return _NO_VC_LABELS.get(lang, _NO_VC_LABELS["us"])


def get_git_branch(lang: str, cwd: str | None = None) -> str:
    """Detect current Git branch with dirty-state indicator.

    Returns branch name with '*' suffix if working tree is dirty,
    or a localized 'no VC' message if Git is unavailable or fails.
    """
    run_kwargs: dict[str, Any] = {
        "stdout": subprocess.PIPE,
        "stderr": subprocess.PIPE,
        "text": True,
        "timeout": GIT_TIMEOUT,
    }
    if cwd:
        if not os.path.isdir(cwd):
            return _no_vc_label(lang)
        run_kwargs["cwd"] = cwd

    try:
        branch_proc = subprocess.run(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            **run_kwargs,
        )
        if branch_proc.returncode == 0:
            branch = branch_proc.stdout.strip() or "HEAD"
            status_proc = subprocess.run(
                ["git", "status", "--porcelain"],
                **run_kwargs,
            )
            is_dirty = bool(status_proc.stdout.strip())
            return f"{branch}*" if is_dirty else branch
    except FileNotFoundError:
        pass
    except subprocess.TimeoutExpired:
        _log("git branch detection timed out")
    except Exception as e:
        _log(f"git branch error: {e}")

    return _no_vc_label(lang)


def resolve_workspace_dir(data: dict[str, Any]) -> str:
    """Resolve active workspace directory from payload with os.getcwd() fallback."""
    workspace = data.get("workspace")
    ws_dict = workspace if isinstance(workspace, dict) else {}
    for candidate in (ws_dict.get("current_dir"), data.get("cwd"), ws_dict.get("project_dir")):
        if isinstance(candidate, str) and candidate.strip():
            return candidate.strip()
    return os.getcwd()


def resolve_vcs_display(data: dict[str, Any], lang: str, workspace_dir: str) -> str:
    """Resolve VCS display string respecting payload vcs.type before spawning git."""
    if "vcs" in data:
        vcs = data.get("vcs")
        if not isinstance(vcs, dict):
            return _no_vc_label(lang)
        vcs_type = str(vcs.get("type") or "").strip().lower()
        if vcs_type == "git":
            return get_git_branch(lang, cwd=workspace_dir)
        if vcs_type:
            return vcs_type
        return _no_vc_label(lang)

    # Full v1.5.x CLI payloads omit `vcs` outside a repository
    if "product" in data and "agent_state" in data:
        return _no_vc_label(lang)

    return get_git_branch(lang, cwd=workspace_dir)


def get_cli_memory_mb() -> int:
    """Read RSS memory usage in MB from /proc/{pid}/status.

    Tries the parent process first (the Agy CLI), then falls back
    to the current process. Returns 0 if /proc is unavailable.
    """
    try:
        ppid = os.getppid()
        if os.path.exists(f"/proc/{ppid}/status"):
            with open(f"/proc/{ppid}/status", "r", encoding="utf-8") as f:
                for line in f:
                    if line.startswith("VmRSS:"):
                        parts = line.split()
                        if len(parts) >= 2:
                            return int(parts[1]) // 1024
    except (FileNotFoundError, PermissionError, ValueError, OSError):
        pass
    try:
        if os.path.exists("/proc/self/status"):
            with open("/proc/self/status", "r", encoding="utf-8") as f:
                for line in f:
                    if line.startswith("VmRSS:"):
                        parts = line.split()
                        if len(parts) >= 2:
                            return int(parts[1]) // 1024
    except (FileNotFoundError, PermissionError, ValueError, OSError):
        pass
    return 0


def format_reset_seconds(diff_seconds: int | float) -> str:
    """Convert remaining seconds to a compact human-readable countdown."""
    if diff_seconds <= 0:
        return "now"

    minutes = (int(diff_seconds) + 59) // 60
    if minutes < 60:
        return f"{minutes}m"

    hours = minutes // 60
    mins = minutes % 60
    if hours >= 24:
        days = hours // 24
        rem_hours = hours % 24
        return f"{days}d {rem_hours}h" if rem_hours else f"{days}d"

    return f"{hours}h {mins}m" if mins else f"{hours}h"


def format_reset_time(reset_time_str: str) -> str:
    """Convert ISO 8601 reset time to human-readable countdown.

    Returns '' for epoch-0 sentinel values or parse failures,
    'now' if in the past, or compact format like '3h 29m', '1d 5h'.
    """
    try:
        ts = reset_time_str.replace("Z", "+00:00")
        reset_dt = datetime.fromisoformat(ts)
        if reset_dt.tzinfo is None:
            reset_dt = reset_dt.replace(tzinfo=timezone.utc)
        if reset_dt.year <= 1970:
            return ""
        diff_seconds = int((reset_dt - datetime.now(timezone.utc)).total_seconds())
        return format_reset_seconds(diff_seconds)
    except Exception:
        return ""


def parse_usage_json(payload: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Extract normalized quota buckets from `agy usage --json` output."""
    if not isinstance(payload, dict):
        return {}
    cmd = payload.get("command")
    cmd_data = cmd.get("data") if isinstance(cmd, dict) else {}
    groups = cmd_data.get("groups") if isinstance(cmd_data, dict) else []
    if not isinstance(groups, list):
        return {}

    buckets: dict[str, dict[str, Any]] = {}
    for group in groups:
        if not isinstance(group, dict):
            continue
        for bucket in group.get("buckets") or []:
            if not isinstance(bucket, dict):
                continue
            bucket_id = bucket.get("id")
            if not isinstance(bucket_id, str) or not bucket_id:
                continue
            entry: dict[str, Any] = {}
            for key in (
                "remaining_fraction",
                "remaining_amount",
                "limit",
                "total_amount",
                "max_amount",
                "total",
                "reset_time",
                "reset_in_seconds",
                "window",
                "disabled",
            ):
                if key in bucket and bucket[key] is not None:
                    entry[key] = bucket[key]
            buckets[bucket_id] = entry
    return buckets


def fetch_live_quota() -> dict[str, Any] | None:
    """Fetch real quota buckets via `agy usage --json` subprocess.

    Protected with DISABLE_QUOTA_HOOK=1 to prevent recursive invocation.
    Returns normalized cache dict or None on failure.
    """
    env = os.environ.copy()
    env["DISABLE_QUOTA_HOOK"] = "1"
    try:
        proc = subprocess.run(
            ["agy", "usage", "--json"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=USAGE_TIMEOUT,
            env=env,
        )
        if proc.returncode != 0 or not proc.stdout.strip():
            return None
        payload = json.loads(proc.stdout)
        buckets = parse_usage_json(payload)
        if not buckets:
            return None
        return {
            "buckets": buckets,
            "updatedAt": int(time.time() * 1000),
        }
    except FileNotFoundError:
        _log("'agy' command not found — fallback quota fetch disabled")
    except subprocess.TimeoutExpired:
        _log("agy usage --json timed out")
    except (json.JSONDecodeError, ValueError, TypeError, OSError) as e:
        _log(f"agy usage --json error: {e}")
    return None


def _detect_model_family(model_name: str) -> str:
    """Classify a model display name or ID into '3p', 'gemini', or ''."""
    lower = model_name.lower()
    if any(tok in lower for tok in _THIRD_PARTY_TOKENS):
        return "3p"
    if any(tok in lower for tok in _GEMINI_FAMILY_TOKENS):
        return "gemini"
    return ""


def _bucket_percentage(bucket: dict[str, Any]) -> float | None:
    """Extract clamped remaining percentage (0..100) from a quota bucket."""
    if bucket.get("remaining_fraction") is not None:
        try:
            frac = float(bucket["remaining_fraction"])
            pct = frac * 100.0 if frac <= 1.0 else frac
            return max(0.0, min(100.0, pct))
        except (ValueError, TypeError):
            return None

    if bucket.get("remaining_amount") is not None:
        try:
            amt = float(bucket["remaining_amount"])
            for limit_key in ("limit", "total_amount", "max_amount", "total"):
                if bucket.get(limit_key) is not None:
                    limit_val = float(bucket[limit_key])
                    if limit_val > 0:
                        return max(0.0, min(100.0, (amt / limit_val) * 100.0))
            if isinstance(bucket["remaining_amount"], float) and 0.0 <= amt <= 1.0:
                return max(0.0, min(100.0, amt * 100.0))
            return max(0.0, min(100.0, amt))
        except (ValueError, TypeError):
            return None

    reset_in_sec = bucket.get("reset_in_seconds")
    if reset_in_sec is not None and not isinstance(reset_in_sec, bool):
        try:
            if float(reset_in_sec) >= 0:
                return 0.0
        except (ValueError, TypeError):
            pass

    reset_time = bucket.get("reset_time")
    if isinstance(reset_time, str) and reset_time.strip():
        try:
            ts = reset_time.strip().replace("Z", "+00:00")
            reset_dt = datetime.fromisoformat(ts)
            if reset_dt.year > 1970:
                return 0.0
        except ValueError:
            pass

    return None


def _bucket_reset_str(bucket: dict[str, Any]) -> str:
    """Extract reset countdown preferring reset_in_seconds over reset_time."""
    if bucket.get("reset_in_seconds") is not None:
        try:
            secs = float(bucket["reset_in_seconds"])
            if secs >= 0:
                return format_reset_seconds(secs)
        except (ValueError, TypeError):
            pass

    reset_time = bucket.get("reset_time")
    if isinstance(reset_time, str) and reset_time.strip():
        return format_reset_time(reset_time.strip())
    return ""


def _classify_window(bucket_id: str, bucket: dict[str, Any]) -> str:
    """Classify a bucket into '5h', 'weekly', or 'other'."""
    window = str(bucket.get("window") or "").lower()
    bid = bucket_id.lower()
    if window == "5h" or "5h" in bid:
        return "5h"
    if window in ("weekly", "7d") or "weekly" in bid or "7d" in bid:
        return "weekly"
    return "other"


def _select_quota_windows(quota_map: dict[str, Any], model_name: str) -> dict[str, dict[str, Any]]:
    """Select active 5h/weekly quota windows matching the active model.

    Skips disabled buckets, matches Gemini vs 3p family and Gemini variants
    (e.g., gemini-argon-wtu-weekly), and falls back safely to prefix/lowest.
    """
    if not isinstance(quota_map, dict):
        return {}

    enabled: list[tuple[str, dict[str, Any], float]] = []
    for bid, bucket in quota_map.items():
        if not isinstance(bid, str) or not isinstance(bucket, dict):
            continue
        if bucket.get("disabled"):
            continue
        pct = _bucket_percentage(bucket)
        if pct is None:
            continue
        enabled.append((bid, bucket, pct))

    if not enabled:
        return {}

    lower_model = (model_name or "").lower()
    family = _detect_model_family(lower_model)

    if family == "3p":
        candidates = [
            item
            for item in enabled
            if item[0].lower().startswith("3p")
            or any(t in item[0].lower() for t in ("claude", "gpt"))
        ]
    elif family == "gemini":
        candidates = [
            item
            for item in enabled
            if item[0].lower().startswith("gemini")
            or any(t in item[0].lower() for t in _GEMINI_FAMILY_TOKENS)
        ]
    else:
        model_tokens = [tok for tok in re.split(r"[^a-z0-9]+", lower_model) if len(tok) >= 3]
        candidates = [
            item
            for item in enabled
            if any(tok in item[0].lower() for tok in model_tokens)
        ]

    if not candidates:
        candidates = enabled

    windows: dict[str, dict[str, Any]] = {}
    grouped: dict[str, list[tuple[str, dict[str, Any], float, bool]]] = {}

    for bid, bucket, pct in candidates:
        bid_lower = bid.lower()
        bid_variants = [v for v in _GEMINI_VARIANT_TOKENS if v in bid_lower]
        if bid_variants:
            matches_model = any(v in lower_model for v in bid_variants)
            if lower_model and not matches_model:
                # Only keep non-matching variant bucket if nothing else exists for that window
                is_variant_match = False
                variant_mismatch = True
            else:
                is_variant_match = matches_model
                variant_mismatch = False
        else:
            is_variant_match = False
            variant_mismatch = False

        win = _classify_window(bid, bucket)
        if variant_mismatch:
            continue
        grouped.setdefault(win, []).append((bid, bucket, pct, is_variant_match))

    # If variant filtering removed all buckets, fall back to unfiltered candidates
    if not grouped:
        for bid, bucket, pct in candidates:
            win = _classify_window(bid, bucket)
            grouped.setdefault(win, []).append((bid, bucket, pct, False))

    for win, entries in grouped.items():
        preferred = [e for e in entries if e[3]] or entries
        chosen_id, chosen_bucket, chosen_pct, _ = min(preferred, key=lambda e: e[2])
        windows[win] = {
            "id": chosen_id,
            "remaining_percentage": chosen_pct,
            "refreshes_in": _bucket_reset_str(chosen_bucket),
        }

    return windows


def get_semantic_color(pct: float, reverse: bool = False) -> str:
    """Return ANSI color based on percentage threshold.

    When reverse=False: low % = green (good), high % = red (bad).
    When reverse=True: high % = green (good), low % = red (bad).
    """
    if reverse:
        if pct >= 75:
            return GREEN
        if pct >= 50:
            return YELLOW
        if pct >= 25:
            return ORANGE
        return RED

    if pct < 25:
        return GREEN
    if pct < 50:
        return YELLOW
    if pct < 75:
        return ORANGE
    return RED


def make_progress_bar(pct: float, theme: str = "capsule", width: int = 10, reverse: bool = False) -> str:
    """Render a themed progress bar with semantic coloring.

    Supports 'capsule' (▕█░▏), 'retro' ([■□]), and 'minimal' (●) themes.
    """
    ratio = max(0.0, min(1.0, pct / 100.0))
    filled = int(ratio * width)
    empty = width - filled
    color = get_semantic_color(pct, reverse)

    if theme == "retro":
        return f"{color}[" + "■" * filled + "□" * empty + f"]{RESET}"
    if theme == "capsule":
        return f"{color}▕" + "█" * filled + f"{GRAY}" + "░" * empty + f"{color}▏{RESET}"
    return f"{color}●{RESET}"


def get_model_color(name: str | None) -> str:
    """Return ANSI color for known AI model families.

    Supports Gemini 4 (Hydrogen/Argon/Carbon/Neon), Orchestrator, Claude, and GPT.
    """
    lower = (name or "").lower()
    if any(tok in lower for tok in ("claude", "sonnet", "opus", "haiku")):
        return "\033[38;2;221;80;19m"
    if "orchestrator" in lower:
        return MAGENTA
    if any(tok in lower for tok in ("gemini", "hydrogen", "argon", "carbon", "neon")):
        return "\033[38;2;71;150;227m"
    if "gpt" in lower or "chatgpt" in lower:
        return "\033[38;2;116;170;156m"
    return BLUE


def strip_ansi(s: str) -> str:
    """Remove all ANSI escape sequences from a string."""
    return re.sub(r"\x1b\[[0-9;]*[a-zA-Z]|\x1b\].*?\x07|\x1b\][^\x07\x1b]*?(?:\x07|\x1b\\)", "", s)


def get_display_width(s: str) -> int:
    """Calculate display width handling emojis, PUA (Nerd Fonts), and East Asian characters."""
    width = 0
    for char in s:
        cp = ord(char)
        if unicodedata.combining(char) or cp in (0xFE0E, 0xFE0F, 0x200D):
            continue
        # Nerd Fonts / Powerline PUA glyphs occupy 1 terminal cell (matches glibc wcwidth)
        if (0xE000 <= cp <= 0xF8FF) or (0xF0000 <= cp <= 0x10FFFD):
            width += 1
            continue
        if (0x1F000 <= cp <= 0x1F9FF) or (0x2600 <= cp <= 0x27BF):
            width += 2
            continue
        w = unicodedata.east_asian_width(char)
        width += 2 if w in ("F", "W") else 1
    return width


def _merge_ui_settings(base: dict[str, Any], patch: dict[str, Any]) -> dict[str, Any]:
    """Return a new merged settings dict preserving nested ui/statusline/footer keys."""
    if not isinstance(patch, dict):
        return base

    merged = dict(base)
    for k, v in patch.items():
        if k != "ui":
            merged[k] = v

    if isinstance(patch.get("ui"), dict):
        ui = dict(merged.get("ui") or {})
        patch_ui = patch["ui"]
        for k, v in patch_ui.items():
            if k in ("statusline", "footer") and isinstance(v, dict):
                nested = dict(ui.get(k) or {})
                nested.update(v)
                ui[k] = nested
            else:
                ui[k] = v
        merged["ui"] = ui

    return merged


def _apply_statusline_config(base: dict[str, Any], custom_config: dict[str, Any]) -> dict[str, Any]:
    """Merge dedicated statusline_config.json into normalized settings['ui'] structure."""
    if not isinstance(custom_config, dict):
        return base

    merged = dict(base)
    ui = dict(merged.get("ui") or {})
    sl = dict(ui.get("statusline") or {})
    footer = dict(ui.get("footer") or {})

    if isinstance(custom_config.get("ui"), dict):
        merged = _merge_ui_settings(merged, {"ui": custom_config["ui"]})
        ui = dict(merged.get("ui") or {})
        sl = dict(ui.get("statusline") or {})
        footer = dict(ui.get("footer") or {})

    if isinstance(custom_config.get("language"), str):
        ui["language"] = custom_config["language"]

    if isinstance(custom_config.get("footer"), dict):
        footer.update(custom_config["footer"])
        ui["footer"] = footer

    if isinstance(custom_config.get("statusline"), dict):
        sl.update(custom_config["statusline"])

    for key, val in custom_config.items():
        if key not in ("ui", "language", "footer", "statusline"):
            sl[key] = val

    if sl:
        ui["statusline"] = sl
    if ui:
        merged["ui"] = ui
    return merged


def get_settings(project_dir: str | None = None) -> dict[str, Any]:
    """Load and merge settings with priority: project > statusline_config > legacy.

    Legacy sources (~/.gemini/settings.json, ~/.gemini/antigravity-cli/settings.json)
    are read for backwards compatibility.
    """
    home = os.path.expanduser("~")
    global_path = os.path.join(home, ".gemini", "settings.json")
    cli_path = os.path.join(home, ".gemini", "antigravity-cli", "settings.json")
    statusline_config_path = os.path.join(home, ".gemini", "statusline_config.json")
    active_dir = project_dir or os.getcwd()
    project_path = os.path.join(active_dir, ".gemini", "settings.json")

    settings: dict[str, Any] = {}

    for spath in (global_path, cli_path):
        if os.path.exists(spath):
            try:
                with open(spath, "r", encoding="utf-8") as f:
                    settings = _merge_ui_settings(settings, json.load(f))
            except (json.JSONDecodeError, OSError, ValueError, TypeError) as e:
                _log(f"failed to read settings from {spath}: {e}")

    if os.path.exists(statusline_config_path):
        try:
            with open(statusline_config_path, "r", encoding="utf-8") as f:
                settings = _apply_statusline_config(settings, json.load(f))
        except (json.JSONDecodeError, OSError, ValueError, TypeError) as e:
            _log(f"failed to read statusline config: {e}")

    if os.path.exists(project_path):
        try:
            with open(project_path, "r", encoding="utf-8") as f:
                settings = _merge_ui_settings(settings, json.load(f))
        except (json.JSONDecodeError, OSError, ValueError, TypeError) as e:
            _log(f"failed to read project settings: {e}")

    return settings


def _find_model_quota(fallback_model: str, models_cache: dict[str, Any]) -> dict[str, Any]:
    """Match a model name against legacy quota cache using 4-level fuzzy matching."""
    norm_model = re.sub(r"[^a-z0-9]+", "", fallback_model.lower())

    if norm_model in models_cache:
        return models_cache[norm_model]

    for k, v in models_cache.items():
        if norm_model and (norm_model in k or k in norm_model):
            return v

    for family in ("claude", "gemini", "gpt"):
        if family in norm_model:
            best = None
            for k, v in models_cache.items():
                if family in k and (not best or v["remaining_percentage"] < best["remaining_percentage"]):
                    best = v
            if best:
                return best

    all_vals = list(models_cache.values())
    if all_vals:
        return min(all_vals, key=lambda x: x["remaining_percentage"])

    return {"remaining_percentage": 100.0, "refreshes_in": ""}


def _read_fetch_state(state_path: str) -> dict[str, Any]:
    """Read background quota fetch throttle/backoff state."""
    try:
        if os.path.exists(state_path):
            with open(state_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    return data
    except (OSError, json.JSONDecodeError, ValueError, TypeError):
        pass
    return {}


def _write_fetch_state(state_path: str, state: dict[str, Any]) -> None:
    """Persist background quota fetch throttle/backoff state."""
    try:
        os.makedirs(os.path.dirname(state_path), exist_ok=True)
        with open(state_path, "w", encoding="utf-8") as f:
            json.dump(state, f)
    except OSError:
        pass


def _is_quota_fetch_throttled(state_path: str, now: float | None = None) -> bool:
    """Return True if a background fetch is in flight or inside backoff window."""
    current = time.time() if now is None else now
    state = _read_fetch_state(state_path)
    in_flight_since = float(state.get("in_flight_since") or 0.0)
    next_retry_at = float(state.get("next_retry_at") or 0.0)
    if current - in_flight_since < QUOTA_LOCK_TTL_S:
        return True
    if current < next_retry_at:
        return True
    return False


def _trigger_background_quota_fetch(cache_dir: str) -> None:
    """Spawn detached `statusline.py --fetch-quota` if not throttled or hooked."""
    if os.environ.get("DISABLE_QUOTA_HOOK"):
        return

    state_path = os.path.join(cache_dir, "quota_fetch_state.json")
    now = time.time()
    if _is_quota_fetch_throttled(state_path, now=now):
        return

    state = _read_fetch_state(state_path)
    _write_fetch_state(
        state_path,
        {
            "in_flight_since": now,
            "failures": int(state.get("failures") or 0),
            "next_retry_at": float(state.get("next_retry_at") or 0.0),
        },
    )

    try:
        script_path = os.path.abspath(__file__)
        env = os.environ.copy()
        env["DISABLE_QUOTA_HOOK"] = "1"
        subprocess.Popen(
            [sys.executable, script_path, "--fetch-quota"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            env=env,
        )
    except (OSError, FileNotFoundError) as e:
        _log(f"failed to start background quota fetch: {e}")


def _resolve_quota_windows(data: dict[str, Any], model_match_name: str, cache_dir: str) -> dict[str, dict[str, Any]]:
    """Resolve quota windows payload-first, falling back to cache and async agy usage."""
    payload_quota = data.get("quota")
    if isinstance(payload_quota, dict) and payload_quota:
        windows = _select_quota_windows(payload_quota, model_match_name)
        if windows:
            return windows

    cache_path = os.path.join(cache_dir, "real_quota_cache.json")
    cache_data: dict[str, Any] | None = None
    need_update = True

    try:
        if os.path.exists(cache_path):
            with open(cache_path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                if isinstance(loaded, dict):
                    cache_data = loaded
                    if int(time.time() * 1000) - int(cache_data.get("updatedAt") or 0) < CACHE_TTL_MS:
                        need_update = False
    except (FileNotFoundError, json.JSONDecodeError, ValueError, TypeError, OSError):
        pass

    if need_update:
        _trigger_background_quota_fetch(cache_dir)

    if cache_data:
        if isinstance(cache_data.get("buckets"), dict):
            windows = _select_quota_windows(cache_data["buckets"], model_match_name)
            if windows:
                return windows
        if isinstance(cache_data.get("models"), dict) and cache_data["models"]:
            legacy = _find_model_quota(model_match_name, cache_data["models"])
            return {"other": legacy}

    return {}


def _format_quota_display(
    windows: dict[str, dict[str, Any]],
    theme: str,
    progress_width: int,
    na_label: str,
) -> tuple[str, str, str]:
    """Format quota value, quota semantic color, and reset countdown string."""
    if not windows:
        pct = 100.0
        color = get_semantic_color(pct, reverse=True)
        bar = make_progress_bar(pct, theme, progress_width, reverse=True)
        return f"{color}{BOLD}100%{RESET} {bar}", color, na_label

    w5 = windows.get("5h")
    w7 = windows.get("weekly")

    if w5 and w7:
        p5 = float(w5["remaining_percentage"])
        p7 = float(w7["remaining_percentage"])
        c5 = get_semantic_color(p5, reverse=True)
        c7 = get_semantic_color(p7, reverse=True)
        bar5 = make_progress_bar(p5, theme, progress_width, reverse=True)
        quota_str = (
            f"{c5}{BOLD}5h {int(p5)}%{RESET} {bar5} "
            f"{GRAY}·{RESET} {c7}{BOLD}7d {int(p7)}%{RESET}"
        )
        overall_color = get_semantic_color(min(p5, p7), reverse=True)
        r5 = str(w5.get("refreshes_in") or "")
        r7 = str(w7.get("refreshes_in") or "")
        if r5 and r7:
            countdown = f"5h {r5} · 7d {r7}"
        elif r5:
            countdown = f"5h {r5}"
        elif r7:
            countdown = f"7d {r7}"
        else:
            countdown = na_label
        return quota_str, overall_color, countdown

    win_key = "5h" if w5 else ("weekly" if w7 else next(iter(windows)))
    entry = windows[win_key]
    pct = float(entry["remaining_percentage"])
    color = get_semantic_color(pct, reverse=True)
    bar = make_progress_bar(pct, theme, progress_width, reverse=True)
    prefix = "5h " if win_key == "5h" else ("7d " if win_key == "weekly" else "")
    quota_str = f"{color}{BOLD}{prefix}{int(pct)}%{RESET} {bar}"
    refreshes_in = str(entry.get("refreshes_in") or "")
    return quota_str, color, refreshes_in or na_label


def _resolve_context_metrics(data: dict[str, Any], cache_dir: str) -> tuple[int, int, float]:
    """Extract token counts and context usage percentage with conversation cache."""
    raw_ctx = data.get("context_window")
    context_window = raw_ctx if isinstance(raw_ctx, dict) else {}

    raw_conv_id = data.get("conversation_id")
    conv_id = raw_conv_id.strip() if isinstance(raw_conv_id, str) else ""
    safe_conv_id = re.sub(r"[^a-zA-Z0-9_-]", "", conv_id)

    total_input = int(context_window.get("total_input_tokens") or 0)
    total_output = int(context_window.get("total_output_tokens") or 0)

    raw_size = context_window.get("context_window_size")
    context_size = int(raw_size) if raw_size is not None else 0

    used_pct_raw = context_window.get("used_percentage")
    remaining_pct_raw = context_window.get("remaining_percentage")
    if used_pct_raw is not None:
        used_pct_num = float(used_pct_raw)
    elif remaining_pct_raw is not None:
        used_pct_num = max(0.0, min(100.0, 100.0 - float(remaining_pct_raw)))
    else:
        used_pct_num = 0.0

    # Handle nullable current_usage safely without assuming dict
    _ = context_window.get("current_usage")

    if safe_conv_id:
        ctx_cache_path = os.path.join(cache_dir, f"ctx_{safe_conv_id}.json")
        if total_input == 0 and total_output == 0:
            try:
                if os.path.exists(ctx_cache_path):
                    with open(ctx_cache_path, "r", encoding="utf-8") as f:
                        cached_ctx = json.load(f)
                    if isinstance(cached_ctx, dict):
                        total_input = int(cached_ctx.get("total_input_tokens") or 0)
                        total_output = int(cached_ctx.get("total_output_tokens") or 0)
                        if cached_ctx.get("used_percentage") is not None and used_pct_num == 0.0:
                            used_pct_num = float(cached_ctx["used_percentage"])
            except (FileNotFoundError, json.JSONDecodeError, ValueError, TypeError, OSError):
                pass
        else:
            try:
                os.makedirs(cache_dir, exist_ok=True)
                with open(ctx_cache_path, "w", encoding="utf-8") as f:
                    json.dump(
                        {
                            "total_input_tokens": total_input,
                            "total_output_tokens": total_output,
                            "used_percentage": used_pct_num,
                        },
                        f,
                        indent=2,
                    )
            except OSError as e:
                _log(f"failed to write context cache: {e}")

    if context_size > 0 and total_input > 0 and used_pct_num == 0.0:
        used_pct_num = (total_input / context_size) * 100.0

    return total_input, context_size, max(0.0, min(100.0, used_pct_num))


def _format_model_display(data: dict[str, Any], lang: str) -> tuple[str, str]:
    """Return (display_name_with_effort, raw_model_match_string)."""
    raw_model = data.get("model")
    model_obj = raw_model if isinstance(raw_model, dict) else {}
    display_name = str(model_obj.get("display_name") or "").strip()
    model_id = str(model_obj.get("id") or "").strip()
    effort = str(model_obj.get("effort") or "").strip()

    base_name = display_name or model_id
    if not base_name:
        return _NO_MODEL_LABELS.get(lang, _NO_MODEL_LABELS["us"]), ""

    match_name = f"{display_name} {model_id}".strip()
    if effort and f"({effort.lower()})" not in base_name.lower():
        return f"{base_name} [{effort}]", match_name
    return base_name, match_name


def _format_cost(cost_obj: Any) -> tuple[str | None, str]:
    """Format cost.total_usd if present."""
    if not isinstance(cost_obj, dict) or cost_obj.get("total_usd") is None:
        return None, GRAY
    try:
        total = float(cost_obj["total_usd"])
    except (ValueError, TypeError):
        return None, GRAY
    prefix = "~$" if cost_obj.get("estimated") else "$"
    formatted = f"{prefix}{total:.2f}" if (total == 0.0 or total >= 0.01) else f"{prefix}{total:.4f}"
    color = GREEN if total < 1.0 else (YELLOW if total < 5.0 else ORANGE)
    return formatted, color


def _render_item(
    item_id: str,
    value: str,
    color: str,
    theme: str,
    nerd_fonts: bool,
    lang_labels: dict[str, str],
) -> str:
    """Render a single statusline item for the selected visual theme."""
    bg_pill = "\033[48;2;44;46;58m"
    fg_caps = "\033[38;2;44;46;58m"
    label = lang_labels.get(item_id, item_id)
    icon = _ICONS_NERD.get(item_id, "") if nerd_fonts else _ICONS_UNICODE.get(item_id, "")

    if item_id in ("model-name", "quota"):
        content_str = f"{label}: {value}"
    else:
        content_str = f"{label}: {color}{BOLD}{value}{RESET}"

    if theme == "capsule":
        pill_body = content_str.replace(RESET, f"{RESET}{bg_pill}")
        pill_content = f"{bg_pill}{color}{icon}{RESET}{bg_pill} {pill_body} {RESET}"
        if nerd_fonts:
            return f"{fg_caps}{RESET}{pill_content}{fg_caps}{RESET}"
        return f"{fg_caps}({RESET}{pill_content}{fg_caps}){RESET}"
    if theme == "retro":
        return f"{color}[{RESET} {color}{icon}{RESET} {content_str} {color}]{RESET}"
    return f"{color}{icon}{RESET} {content_str}"


def _safe_int(value: Any, default: int) -> int:
    """Safely convert value to int, returning default on invalid inputs."""
    if value is None or isinstance(value, bool):
        return default
    try:
        return int(value)
    except (ValueError, TypeError):
        return default


def main() -> None:
    """Read JSON from stdin and render the statusline to stdout."""
    try:
        input_data = sys.stdin.read()
        if not input_data.strip():
            return

        try:
            data = json.loads(input_data)
        except json.JSONDecodeError as je:
            _log(f"JSON decode error: {je}")
            return

        if not isinstance(data, dict):
            _log("input is not a JSON object")
            return

        workspace_dir = resolve_workspace_dir(data)
        settings = get_settings(project_dir=workspace_dir)

        ui_config = settings.get("ui") if isinstance(settings.get("ui"), dict) else {}
        lang = str(ui_config.get("language") or "pt")
        sl_config = ui_config.get("statusline") if isinstance(ui_config.get("statusline"), dict) else {}
        theme = str(sl_config.get("theme") or "capsule")
        nerd_fonts = bool(sl_config.get("nerdFonts", False))
        progress_width = max(1, _safe_int(sl_config.get("progressBarWidth"), 8))

        footer_cfg = ui_config.get("footer") if isinstance(ui_config.get("footer"), dict) else {}
        custom_footer = footer_cfg.get("items")
        user_defined_footer = isinstance(custom_footer, list) and len(custom_footer) > 0
        footer_items = list(custom_footer) if user_defined_footer else list(DEFAULT_FOOTER_ITEMS)

        cache_dir = os.path.expanduser("~/.gemini/tmp")
        total_input, context_size, used_pct_num = _resolve_context_metrics(data, cache_dir)
        used_pct = f"{used_pct_num:.1f}%"
        context_color = get_semantic_color(used_pct_num, reverse=False)

        model_display, model_match_name = _format_model_display(data, lang)
        model_color = get_model_color(model_match_name or model_display)

        na_label = _NA_LABELS.get(lang, _NA_LABELS["pt"])
        quota_windows = _resolve_quota_windows(data, model_match_name, cache_dir)
        quota_str, quota_color, countdown_val = _format_quota_display(
            quota_windows, theme, progress_width, na_label
        )

        rss_mem = get_cli_memory_mb()
        token_count = (
            f"{format_tokens(total_input)} / {format_tokens(context_size)}"
            if context_size > 0
            else format_tokens(total_input)
        )
        git_branch = resolve_vcs_display(data, lang, workspace_dir)
        project_name = os.path.basename(os.path.normpath(workspace_dir)) or workspace_dir

        # Conditional v1.5.x fields
        raw_agent_state = data.get("agent_state")
        agent_state_key = str(raw_agent_state).strip().lower() if raw_agent_state else ""
        if not user_defined_footer and agent_state_key == "idle":
            agent_state_val: str | None = None
        elif agent_state_key:
            state_map = _AGENT_STATE_LABELS.get(lang, _AGENT_STATE_LABELS["us"])
            agent_state_val = state_map.get(agent_state_key, str(raw_agent_state))
        else:
            agent_state_val = None

        raw_cycle_mode = data.get("cycle_mode")
        cycle_key = str(raw_cycle_mode).strip().lower() if raw_cycle_mode else ""
        if cycle_key:
            mode_map = _CYCLE_MODE_LABELS.get(lang, _CYCLE_MODE_LABELS["us"])
            cycle_mode_val: str | None = mode_map.get(cycle_key, str(raw_cycle_mode))
        else:
            cycle_mode_val = None

        cost_val, cost_color = _format_cost(data.get("cost"))

        raw_tier = data.get("plan_tier")
        plan_tier_val = str(raw_tier).strip() if isinstance(raw_tier, str) and raw_tier.strip() else None

        raw_sandbox = data.get("sandbox")
        sandbox_enabled = isinstance(raw_sandbox, dict) and raw_sandbox.get("enabled") is True
        sandbox_val = _SANDBOX_ON_LABELS.get(lang, _SANDBOX_ON_LABELS["us"]) if sandbox_enabled else None

        values: dict[str, str | None] = {
            "project-path": project_name,
            "git-branch": git_branch,
            "model-name": f"{model_color}{BOLD}{model_display}{RESET}",
            "context-used": f"{used_pct} {make_progress_bar(used_pct_num, theme, progress_width, reverse=False)}",
            "token-count": token_count,
            "quota": quota_str,
            "quota-reset-countdown": countdown_val,
            "memory-usage": f"{rss_mem}MB",
            "agent-state": agent_state_val,
            "cycle-mode": cycle_mode_val,
            "cost": cost_val,
            "plan-tier": plan_tier_val,
            "sandbox": sandbox_val,
        }

        colors = {
            "project-path": BLUE,
            "git-branch": YELLOW if "*" in git_branch else GREEN,
            "model-name": model_color,
            "context-used": context_color,
            "token-count": GRAY,
            "quota": quota_color,
            "quota-reset-countdown": GRAY,
            "memory-usage": GRAY,
            "agent-state": _AGENT_STATE_COLORS.get(agent_state_key, GRAY),
            "cycle-mode": _CYCLE_MODE_COLORS.get(cycle_key, MAGENTA),
            "cost": cost_color,
            "plan-tier": CYAN,
            "sandbox": GREEN,
        }

        if theme == "capsule":
            separator = " "
        elif theme == "retro":
            separator = f"{GRAY}═══{RESET}"
        else:
            separator = f" {GRAY}│{RESET} "

        lang_labels = _ITEM_LABELS.get(lang) or _ITEM_LABELS["us"]
        raw_term_width = _safe_int(data.get("terminal_width"), 80)
        border_margin = 4 if theme == "retro" else 2
        term_width = max(40, (raw_term_width if raw_term_width > 0 else 80) - border_margin)

        lines: list[str] = []
        current_line = ""

        for item in footer_items:
            val = values.get(item)
            if val is None:
                continue
            rendered = _render_item(item, val, colors[item], theme, nerd_fonts, lang_labels)
            to_add = rendered if current_line == "" else f"{separator}{rendered}"

            if (
                current_line != ""
                and get_display_width(strip_ansi(current_line))
                + get_display_width(strip_ansi(to_add))
                > term_width
            ):
                lines.append(current_line)
                current_line = rendered
            else:
                current_line += to_add

        if current_line != "":
            lines.append(current_line)

        if theme == "retro":
            for line in lines:
                print(f"{GRAY}╔{RESET}{line}{GRAY}╗{RESET}")
        else:
            for line in lines:
                print(line)

        sys.stdout.flush()

    except Exception as e:
        _log(f"unexpected error: {e}")


def _run_fetch_quota_cli() -> int:
    """Execute background `--fetch-quota` flow with backoff tracking."""
    cache_dir = os.path.expanduser("~/.gemini/tmp")
    state_path = os.path.join(cache_dir, "quota_fetch_state.json")
    now = time.time()

    try:
        cache = fetch_live_quota()
        if cache:
            os.makedirs(cache_dir, exist_ok=True)
            cache_path = os.path.join(cache_dir, "real_quota_cache.json")
            with open(cache_path, "w", encoding="utf-8") as f:
                json.dump(cache, f, indent=2)
            _write_fetch_state(state_path, {"in_flight_since": 0.0, "failures": 0, "next_retry_at": 0.0})
            return 0
    except OSError as e:
        _log(f"failed to write quota cache: {e}")
    except Exception as e:
        _log(f"quota fetch failed: {e}")

    state = _read_fetch_state(state_path)
    failures = int(state.get("failures") or 0) + 1
    delay = min(QUOTA_BACKOFF_MAX_S, QUOTA_BACKOFF_BASE_S * (2 ** (failures - 1)))
    _write_fetch_state(
        state_path,
        {
            "in_flight_since": 0.0,
            "failures": failures,
            "next_retry_at": now + delay,
        },
    )
    return 0


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--fetch-quota":
        sys.exit(_run_fetch_quota_cli())
    else:
        main()
