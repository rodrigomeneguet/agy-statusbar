# Changelog

Todas as mudanças notáveis neste projeto serão documentadas aqui.

Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.0.0/),
e este projeto adere ao [Versionamento Semântico](https://semver.org/lang/pt-BR/).

---

## [Unreleased]

---

## [2.0.0] — 2026-12-02

### ✅ Adicionado
- **Cota 100% payload-first (contrato oficial Antigravity CLI `v1.5.x`):** leitura direta do objeto `quota` via `stdin` com exibição compacta simultânea da janela curta (`5h`) e semanal (`7d`), cores semânticas por janela e contagem regressiva de reset (`reset_in_seconds` preferencial com fallback para `reset_time`).
- **Seleção inteligente de pools e variantes:** suporte automático aos pools Gemini (`gemini-5h`, `gemini-weekly`, variantes como `gemini-argon-wtu-weekly`) e third-party (`3p-5h`, `3p-weekly`), ignorando buckets com `disabled: true` e suportando `remaining_amount` além de `remaining_fraction`.
- **Fallback assíncrono via `agy usage --json`:** quando `quota` está ausente no `stdin` (boot inicial), consulta `~/.gemini/tmp/real_quota_cache.json` (TTL 30s) e agenda atualização em background com lock, backoff exponencial e guard anti-loop `DISABLE_QUOTA_HOOK=1` sem bloquear o redraw.
- **Novos campos e itens opcionais do payload `v1.5.x`:** suporte a `agent-state`, `cycle-mode`, `cost`, `plan-tier` e `sandbox` (exibido apenas quando ativo), com ícones Nerd Font + emoji, traduções em `pt`, `us`, `zh-tw` e `jp`, rótulos compactos (`Cota` / `Reset`) e ordenação equilibrada para manter os blocos principais estáveis em 2 linhas.
- **Workspace, VCS e esforço do modelo:** resolução de projeto e `git` via `workspace.current_dir` / `cwd`, respeito a `vcs.type` (evitando subprocesso `git` fora de repositórios Git), exibição compacta de `model.effort` e detecção de cor para **Gemini 4 (Hydrogen/Argon/Carbon/Neon)** e **Orchestrator**.

### 🔄 Alterado
- **Separação de configuração no `install.py`:** grava apenas o bloco oficial `statusLine` em `~/.gemini/antigravity-cli/settings.json` (preservando `padding`, `stack_with_default`, etc.) e centraliza as preferências visuais em `~/.gemini/statusline_config.json`, sem escrever `ui.statusline.*` nos `settings.json` do CLI.
- **Prioridade de configuração em `get_settings()`:** `<projeto>/.gemini/settings.json` > `~/.gemini/statusline_config.json` > arquivos legados (`~/.gemini/settings.json`, `~/.gemini/antigravity-cli/settings.json`).
- **Null-safety completa no boot:** tratamento seguro de `model: null`, `conversation_id: ""` (sem criar cache `ctx_default.json`), `context_window.current_usage: null`, `context_window_size: 0` e fallback via `remaining_percentage`.
- **Zero vazamento de privacidade:** campos como `email` e `transcript_path` nunca são gravados em cache ou logs (`stderr`).

### ❌ Removido
- **Descoberta legada de daemon local:** removidas integralmente `find_agy_processes()` (`ps auxww`), `get_listening_ports()` (`lsof`) e `request_user_status()` (POST HTTPS/SSL para `127.0.0.1` / `GetUserStatus`).
- **Fallback hardcoded de modelo:** removido `"Gemini 3.5 Flash (Medium)"` em favor de rótulo neutro localizado quando `model` é `null`.

---

## [1.4.0] — 2026-06-01

### ✅ Corrigido
- **Conflito de ícone Git branch:** Substituído o caractere Nerd Font de Git branch de `\ue0a0` para `\ue725` (`nf-dev-git`). Isso resolve o bug de renderização no Fedora Linux, onde a fonte de sistema *Adwaita Sans* sobrescrevia o caractere de ramificação da Nerd Font por padrão.

### 🎨 Melhorado
- **Instalador Interativo:** `install.py` agora detecta se o usuário deseja ativar Nerd Fonts e adiciona `"ui": {"statusline": {"nerdFonts": true}}` de forma automática nos arquivos `settings.json` localizados.
- **Guia de Instalação no README:** Adicionadas instruções passo a passo para instalação e configuração de Nerd Fonts no Linux (Fedora/KDE) e Windows (Terminal/VS Code).

### ✅ Corrigido
- **Bug crítico de renderização:** todos os itens da barra sumiam exceto o último. Causa: `current_line = to_add` substituía a linha acumulada a cada iteração em vez de concatenar (`current_line += to_add`).
- **Quota reset não detectava o processo agy:** a implementação anterior usava `/proc/{pid}/cmdline` que falhava silenciosamente. Portada a solução do [AndyAWD](https://github.com/AndyAWD/antigravity-cli-statusline) usando `ps auxww`.
- **Portas TCP não detectadas:** substituída leitura de `/proc/{pid}/net/tcp` (sujeita a problemas de namespace) por `lsof -iTCP -sTCP:LISTEN` diretamente.
- **Loop recursivo no daemon de quota:** adicionado guard `DISABLE_QUOTA_HOOK=1` no ambiente do processo filho para evitar que o daemon se reinvoque.
- **Definição duplicada de `term_width`:** removida a primeira definição redundante com `-20` que era sobrescrita mais adiante.

### 🎨 Melhorado
- **Espaçamento das cápsulas reduzido:** separador entre itens de `"  "` (2 espaços) para `" "` (1 espaço); padding interno das cápsulas de `"( icon "` para `"(icon "` — layout mais compacto sem perder legibilidade.
- **Regex de detecção de processo mais preciso:** `"agy " in lower` substituído por `\bagy(\s|$)` para evitar falso-positivos com nomes de processo que contêm "agy" como substring.
- **Margem de `term_width` ajustada:** de `-15` (copiado do Andy) para `-4` — desconto mínimo que evita overflow sem desperdiçar colunas.

### ⬆️ Dependências / Referências
- Implementação de `find_agy_processes()` portada de [AndyAWD/antigravity-cli-statusline/scripts/fetch-local-quota.mjs](https://github.com/AndyAWD/antigravity-cli-statusline/blob/main/scripts/fetch-local-quota.mjs)

---

## [1.2.0] — 2026-05-30

### ✅ Adicionado
- Detecção de quota real por modelo via daemon local (gRPC `GetUserStatus`)
- Cache de quota em `~/.gemini/tmp/real_quota_cache.json` com TTL de 30s
- Countdown de reset de quota (`refreshes_in`)
- Cache de contexto por conversa (`ctx_{conversation_id}.json`) para evitar "contador zerado"
- Suporte a Nerd Fonts (ícones  em vez de emojis)
- Tema `retro` com bordas `╔╗` e separadores `═══`
- Tema `minimal` sem decoração
- Detecção de cor por provedor de modelo (Gemini 🔵, Claude 🟠, GPT 🟢)
- Match fuzzy de modelo no cache (exato → substring → família → menor quota)
- Suporte multilíngue: `pt`, `us`, `zh-tw`, `jp`

### 🎨 Melhorado
- Barra de progresso com 3 variantes: `capsule`, `retro`, `minimal`
- Cores semânticas 4 estágios: Verde ≥75% / Amarelo ≥50% / Laranja ≥25% / Vermelho <25%
- `get_display_width()` com suporte correto a emojis, PUA (Nerd Fonts) e caracteres East Asian

---

## [1.1.0] — 2026-05-27

### ✅ Adicionado
- Sistema de items configuráveis via `ui.footer.items` no `settings.json`
- Items disponíveis: `project-path`, `git-branch`, `model-name`, `context-used`, `token-count`, `quota`, `quota-reset-countdown`, `memory-usage`
- Smart line-wrapping automático baseado na largura real do terminal
- Instalador automático `install.py` com verificação de dependências

### 🎨 Melhorado
- Paleta Catppuccin Macchiato completa (Verde, Amarelo, Laranja, Vermelho, Azul, Magenta, Ciano)
- RAM lida do processo pai (`ppid`) para refletir o consumo real do Agy CLI

---

## [1.0.0] — 2026-05-26

### ✅ Adicionado
- Versão inicial da statusbar em Python puro
- Exibição de: workspace, Git branch, modelo ativo, contexto, quota (estática 100%), memória
- Integração com `statusLine.command` do Agy CLI
- Paleta de cores ANSI com tema Cyberpunk Neon
