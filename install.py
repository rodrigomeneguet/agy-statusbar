#!/usr/bin/env python3
"""Installer for agy-statusbar (Antigravity CLI v1.5.x compatible).

Copies statusline.py to ~/.gemini/statusline.py, registers the official
`statusLine` block in ~/.gemini/antigravity-cli/settings.json without touching
schema-sensitive `ui.*` keys, and stores visual preferences in
~/.gemini/statusline_config.json.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
from typing import Any


def _resolve_nerdfonts_choice(argv: list[str], environ: dict[str, str], is_tty: bool) -> bool | None:
    """Resolve Nerd Fonts preference from CLI flags, env vars, or interactive prompt."""
    c_cyan = "\033[38;2;137;220;235m"
    c_yellow = "\033[38;2;249;226;175m"
    c_reset = "\033[0m"

    if "--nerd-fonts" in argv:
        return True
    if "--no-nerd-fonts" in argv:
        return False

    env_val = environ.get("ENABLE_NERDFONTS")
    if env_val is not None:
        return env_val.strip().lower() in ("true", "1", "yes", "y")

    if is_tty:
        try:
            print(f"\n{c_cyan}Configuração Visual:{c_reset}")
            print("O agy-statusbar suporta ícones tradicionais de Nerd Fonts de forma compacta.")
            nerd_choice = input("Deseja ativar o suporte a Nerd Fonts? [s/N]: ").strip().lower()
            return nerd_choice in ("s", "sim", "y", "yes")
        except EOFError:
            print(
                f"{c_yellow}Instalação não interativa detectada (EOF). "
                f"Preservando configurações existentes.{c_reset}"
            )
            return None

    print(
        f"{c_yellow}Instalação não interativa detectada. "
        f"Preservando configurações existentes.{c_reset}"
    )
    return None


def _build_cli_settings(existing: dict[str, Any], dest_script: str) -> dict[str, Any]:
    """Return updated CLI settings preserving existing official `statusLine` fields."""
    updated = dict(existing)
    existing_sl = updated.get("statusLine")
    status_line = dict(existing_sl) if isinstance(existing_sl, dict) else {}
    status_line["type"] = "command"
    status_line["command"] = f"python3 {dest_script}"
    status_line["enabled"] = True
    updated["statusLine"] = status_line
    return updated


def _build_statusline_config(
    existing: dict[str, Any],
    enable_nerdfonts: bool | None,
) -> dict[str, Any]:
    """Return updated statusline_config.json preserving existing user preferences."""
    updated = dict(existing)
    existing_sl = updated.get("statusline")
    sl_block = dict(existing_sl) if isinstance(existing_sl, dict) else {}

    has_existing_nf = (
        "nerdFonts" in sl_block
        or "nerdFonts" in updated
        or (
            isinstance(updated.get("ui"), dict)
            and isinstance(updated["ui"].get("statusline"), dict)
            and "nerdFonts" in updated["ui"]["statusline"]
        )
    )

    if enable_nerdfonts is not None:
        sl_block["nerdFonts"] = enable_nerdfonts
    elif not has_existing_nf:
        sl_block["nerdFonts"] = False

    updated["statusline"] = sl_block
    return updated


def main() -> None:
    """Install statusline.py and configure Antigravity CLI + visual preferences."""
    c_blue = "\033[38;2;137;180;250m"
    c_green = "\033[38;2;166;227;161m"
    c_yellow = "\033[38;2;249;226;175m"
    c_cyan = "\033[38;2;137;220;235m"
    c_reset = "\033[0m"

    print(f"{c_blue}=================================================={c_reset}")
    print(f"{c_green}   Instalador: Cyberpunk statusline para Agy v2.0{c_reset}")
    print(f"{c_blue}=================================================={c_reset}\n")

    home = os.path.expanduser("~")
    gemini_dir = os.path.join(home, ".gemini")
    cli_dir = os.path.join(gemini_dir, "antigravity-cli")

    if not os.path.exists(gemini_dir):
        try:
            os.makedirs(gemini_dir, exist_ok=True)
            print(f"{c_yellow}Aviso: Diretório ~/.gemini não existia e foi criado automaticamente.{c_reset}")
        except Exception as e:
            print(f"\033[31mErro ao criar ~/.gemini: {e}{c_reset}")
            sys.exit(1)

    if not os.path.exists(cli_dir):
        try:
            os.makedirs(cli_dir, exist_ok=True)
            print(
                f"{c_yellow}Aviso: Diretório ~/.gemini/antigravity-cli não existia "
                f"e foi criado automaticamente.{c_reset}"
            )
        except Exception as e:
            print(f"{c_yellow}Aviso: Não foi possível criar {cli_dir}: {e}{c_reset}")

    dest_script = os.path.join(gemini_dir, "statusline.py")
    source_script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "statusline.py")
    try:
        shutil.copy(source_script, dest_script)
        os.chmod(dest_script, 0o755)
        print(f"{c_green}✔ statusline.py copiado para {dest_script} e marcado como executável.{c_reset}")
    except Exception as e:
        print(f"\033[31mFalha ao copiar statusline.py: {e}{c_reset}")
        sys.exit(1)

    enable_nerdfonts = _resolve_nerdfonts_choice(sys.argv, dict(os.environ), sys.stdin.isatty())

    # 1. Atualizar apenas o bloco oficial `statusLine` em ~/.gemini/antigravity-cli/settings.json
    cli_settings_path = os.path.join(cli_dir, "settings.json")
    configured = False
    try:
        existing_cli_data: dict[str, Any] = {}
        if os.path.exists(cli_settings_path):
            with open(cli_settings_path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                if isinstance(loaded, dict):
                    existing_cli_data = loaded

        updated_cli_data = _build_cli_settings(existing_cli_data, dest_script)
        with open(cli_settings_path, "w", encoding="utf-8") as f:
            json.dump(updated_cli_data, f, indent=2, ensure_ascii=False)
        print(f"{c_green}✔ settings.json atualizado com sucesso em: {cli_settings_path}{c_reset}")
        configured = True
    except Exception as e:
        print(f"{c_yellow}Aviso: Não foi possível atualizar {cli_settings_path}: {e}{c_reset}")

    # 2. Centralizar preferências visuais em ~/.gemini/statusline_config.json
    statusline_cfg_path = os.path.join(gemini_dir, "statusline_config.json")
    try:
        existing_cfg: dict[str, Any] = {}
        if os.path.exists(statusline_cfg_path):
            with open(statusline_cfg_path, "r", encoding="utf-8") as f:
                loaded_cfg = json.load(f)
                if isinstance(loaded_cfg, dict):
                    existing_cfg = loaded_cfg

        updated_cfg = _build_statusline_config(existing_cfg, enable_nerdfonts)
        with open(statusline_cfg_path, "w", encoding="utf-8") as f:
            json.dump(updated_cfg, f, indent=2, ensure_ascii=False)
        print(f"{c_green}✔ statusline_config.json atualizado com sucesso em: {statusline_cfg_path}{c_reset}")
    except Exception as e:
        print(f"{c_yellow}Aviso: Não foi possível gravar {statusline_cfg_path}: {e}{c_reset}")

    if not configured:
        print(f"{c_yellow}Aviso: Não foi possível atualizar ~/.gemini/antigravity-cli/settings.json.{c_reset}")
        print("Adicione manualmente ao ~/.gemini/antigravity-cli/settings.json:")
        print(
            json.dumps(
                {
                    "statusLine": {
                        "type": "command",
                        "command": f"python3 {dest_script}",
                        "enabled": True,
                    }
                },
                indent=2,
            )
        )

    print(f"\n{c_green}🚀 Instalação concluída com sucesso!{c_reset}")
    print(f"{c_yellow}Para ativar a barra de status no Agy, digite dentro da CLI:{c_reset}")
    print(f"{c_cyan}   /statusline on{c_reset}\n")


if __name__ == "__main__":
    main()
