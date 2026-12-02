# ⚡ agy-statusbar

Barra de status **payload-first** em Python 3.10+ puro (zero dependências externas) para o **Antigravity CLI (`agy` v1.5.x)**.

Exibe em tempo real: disponibilidade de quota (`5h` + semanal `7d`), contexto utilizado, modelo ativo e nível de esforço (`effort`), estado do agente, modo de execução, workspace/VCS, custo estimado, RAM e muito mais — com temas `capsule`, `retro` e `minimal`, suporte a Nerd Fonts ou emojis e i18n (`pt`, `us`, `zh-tw`, `jp`).

<p align="center">
  <img src="Agy-Statusbar.png" alt="Amostra da Agy Statusbar" style="max-width:100%;height:auto;border-radius:8px;">
</p>

---

## ✨ Recursos

### Itens clássicos
| Item | Descrição |
|---|---|
| 📂 **Projeto** (`project-path`) | Nome do diretório ativo (`workspace.current_dir` / `cwd`) |
| 🌿 **Git** (`git-branch`) | Branch atual + `*` se houver alterações (respeita `vcs.type` do payload) |
| 🤖 **Modelo** (`model-name`) | Modelo ativo + `effort` com cor por família (Gemini 4 🔵, Orchestrator 🟣, Claude 🟠, GPT 🟢) |
| 📊 **Contexto** (`context-used`) | `%` do context window utilizado + barra de progresso semântica |
| 🪙 **Tokens** (`token-count`) | Tokens de entrada / tamanho do context window |
| ⚡ **Disponibilidade** (`quota`) | Quota `5h` e semanal `7d` lida direto do payload `stdin` (Gemini / `3p`) |
| ⏳ **Reset Quota** (`quota-reset-countdown`) | Contagem regressiva das janelas `5h` e `7d` |
| 💻 **RAM** (`memory-usage`) | Consumo de memória RSS do processo do Agy CLI |

### Itens nativos v1.5.x (opcionais / condicionais)
| Item | Descrição |
|---|---|
| 🔄 **Estado** (`agent-state`) | Estado do agente (`working`, `tool_use`, `reviewing`, `error`, etc.; oculto em `idle` no layout padrão) |
| 🔀 **Modo** (`cycle-mode`) | Modo Shift+Tab (`plan`, `accept-edits`, `auto`) quando ativo |
| 🔒 **Sandbox** (`sandbox`) | Indicador exibido apenas quando o terminal sandbox estiver ativo |
| 💰 **Custo** (`cost`) | Estimativa de gasto em USD (`cost.total_usd`) quando reportada |
| 👑 **Plano** (`plan-tier`) | Tier de assinatura (`plan_tier`), habilitável em `footer.items` |

### 🎨 Tema Capsule (padrão)
Cada item é renderizado como uma cápsula visual `(icon Label: Valor)` com fundo sutil e cores semânticas:

```text
(🔄 Estado: Trabalhando ) (🔀 Modo: Plano ) (📂 Projeto: meu-app ) (🌿 Git: main )
(🤖 Modelo: Gemini 4 Hydrogen [high] ) (📊 Contexto: 14.2% ▕█░░░░░░░░░▏ ) (🪙 Tokens: 50.0k / 1.0M )
(⚡ Disponibilidade: 5h 78% ▕███████░░░▏ · 7d 87% ) (⏳ Reset Quota: 5h 1h 41m · 7d 6d 6h ) (💻 RAM: 128MB )
```

### 🔠 Suporte a Nerd Fonts
O projeto suporta nativamente [Nerd Fonts](https://www.nerdfonts.com/) para exibir ícones minimalistas de terminal no lugar de emojis.

Você pode ativar respondendo `S` no instalador interativo, passando `--nerd-fonts`, ou definindo `"nerdFonts": true` em `~/.gemini/statusline_config.json`:

```json
{
  "statusline": {
    "nerdFonts": true
  }
}
```

#### 📦 Instalação das Fontes

**No Linux (Fedora/KDE/Ubuntu):**
1. Baixe o pacote de sua fonte preferida (ex: `JetBrainsMono.tar.xz`) na página de [Releases do Nerd Fonts](https://github.com/ryanoasis/nerd-fonts/releases).
2. Extraia os arquivos `.ttf` para `~/.local/share/fonts/` (ou `/usr/share/fonts/`).
3. Atualize o cache de fontes:
   ```bash
   fc-cache -fv ~/.local/share/fonts/
   ```
4. **Configuração no KDE (Konsole):** Vá em *Configurações* -> *Editar perfil atual* -> *Aparência* e selecione `JetBrainsMono Nerd Font` (tamanho recomendado: 11).

**No Windows (Windows Terminal / VS Code):**
1. Baixe a fonte `.zip` desejada em [nerdfonts.com](https://www.nerdfonts.com/font-downloads).
2. Extraia e instale as fontes (**Instalar para todos os usuários**).
3. **No Windows Terminal:** *Configurações* (Ctrl + ,) -> Perfil -> *Aparência* -> *Fonte* -> `JetBrainsMono NFM`.
4. **No VS Code:** *Configurações* (Ctrl + ,) -> `Terminal Font Family` -> adicione `'JetBrainsMono Nerd Font'`.

---

## 🚀 Instalação

### One-Liner (modo interativo — recomendado)
```bash
git clone https://github.com/rodrigomeneguet/agy-statusbar.git /tmp/agy-statusbar \
  && python3 /tmp/agy-statusbar/install.py \
  && rm -rf /tmp/agy-statusbar
```

> **ℹ️ Modo não-interativo (CI/automação):**
> ```bash
> git clone https://github.com/rodrigomeneguet/agy-statusbar.git /tmp/agy-statusbar \
>   && python3 /tmp/agy-statusbar/install.py --no-nerd-fonts \
>   && rm -rf /tmp/agy-statusbar
> ```
> Também aceita `--nerd-fonts` ou a variável de ambiente `ENABLE_NERDFONTS=true|false`. Sem flags e sem TTY, preserva as preferências já salvas em `~/.gemini/statusline_config.json`.

### Manual
1. Copie `statusline.py` para `~/.gemini/statusline.py` (`chmod +x ~/.gemini/statusline.py`).
2. Adicione **somente** o bloco oficial `statusLine` em `~/.gemini/antigravity-cli/settings.json`:

```json
{
  "statusLine": {
    "type": "command",
    "command": "python3 /home/SEU_USUARIO/.gemini/statusline.py",
    "enabled": true
  }
}
```

---

## ⚙️ Configuração

Na v2.0.0, a configuração do CLI e as preferências visuais da barra ficam separadas para evitar alertas de schema no `agy`:

- **`~/.gemini/antigravity-cli/settings.json`**: contém apenas o bloco oficial `statusLine` (`type`, `command`, `enabled`, `padding`, `stack_with_default`).
- **`~/.gemini/statusline_config.json`**: centraliza as preferências da barra.

**Ordem de prioridade:** `<projeto>/.gemini/settings.json` > `~/.gemini/statusline_config.json` > configurações legadas (`~/.gemini/settings.json`).

### Exemplo de `~/.gemini/statusline_config.json`

```json
{
  "language": "pt",
  "statusline": {
    "theme": "capsule",
    "nerdFonts": false,
    "progressBarWidth": 10
  },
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
      "memory-usage"
    ]
  }
}
```

### Opções de `theme`

| Valor | Aparência |
|---|---|
| `capsule` | `(icon Label: Valor)` — padrão |
| `retro` | `[ icon Label: Valor ]` com bordas `╔╗` |
| `minimal` | `icon Label: Valor` sem decoração |

### Idiomas disponíveis (`language`)

| Código | Idioma |
|---|---|
| `pt` | Português (padrão) |
| `us` | English |
| `zh-tw` | 繁體中文 |
| `jp` | 日本語 |

---

## 🔍 Como funciona a Quota (`v2.0.0`)

1. **Payload-first (padrão):** O `statusline.py` lê o objeto `quota` diretamente do JSON enviado pelo Antigravity CLI via `stdin`, selecionando automaticamente o pool do modelo ativo (`gemini-5h` / `gemini-weekly` / variantes como `gemini-argon-wtu-weekly` para Gemini, ou `3p-5h` / `3p-weekly` para Claude/GPT), ignorando buckets com `disabled: true` e priorizando `reset_in_seconds` com fallback para `reset_time`.
2. **Fallback no boot de sessão:** Se `quota` vier ausente no `stdin`, lê o cache local em `~/.gemini/tmp/real_quota_cache.json` (TTL de 30s) e, quando necessário, dispara uma atualização assíncrona via `agy usage --json` protegida por lock, backoff exponencial e `DISABLE_QUOTA_HOOK=1` — sem bloquear o redraw.

---

## 🎨 Cores semânticas

| Faixa | Cor | Significado |
|---|---|---|
| ≥ 75% | 🟢 Verde | Seguro |
| 50–74% | 🟡 Amarelo | Atenção |
| 25–49% | 🟠 Laranja | Alerta |
| < 25% | 🔴 Vermelho | Crítico |

- **Quota / Disponibilidade:** quanto maior, melhor (verde = muita quota restante)
- **Contexto utilizado:** quanto menor, melhor (verde = pouco uso)

---

## 📄 Licença

MIT
