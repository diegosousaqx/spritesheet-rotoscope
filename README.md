# SpriteMachine

Plugin modular (**Antigravity**) + skills portáteis (**padrão aberto Agent Skills**) e scripts Python CLI para produzir spritesheets 2D/2.5D consistentes em **rotoscopia cel-shading HD** ou **pixel art**, sem precisar desenhar anatomia à mão.

O pipeline separa o que código faz com 100% de precisão do que IA generativa faz melhor:

```text
Referência (GIF / MP4 / folha de poses) + Personagem (imagem ou descrição)
  ├─ Setup (spritemachine.json)  -> Define estilo do projeto (hd vs pixel) na 1ª execução
  ├─ Gate 0 (inspect_input.py)   -> Analisa entrada, gera contact sheet numerado e identifica ciclo
  ├─ Gates 1–2 (build_guide.py)  -> Extrai poses, ancora e gera grade corporal colorida (MediaPipe Heavy)
  ├─ Gate 3A (Agente / IA)       -> Gera/reutiliza referência canônica em fundo branco #FFFFFF
  ├─ Gate 3B (Agente / IA)       -> Pinta a grade em cel-shading duro sobre chroma-key #00FF00
  └─ Gate 4 (finalize_sheet.py)  -> Recorta chroma, finaliza (--style hd|pixel), gera strip Godot + QA
```

> Acompanhamento de cycles validados, métricas e roadmap: veja [`STATUS.md`](./STATUS.md) e [`docs/ideas/sprite-machine.md`](./docs/ideas/sprite-machine.md).

---

## Estrutura do Projeto

```text
.
├── plugin.json                             # Manifesto do plugin Antigravity (sprite-machine)
├── assets/
│   └── logo.svg                            # Logo do plugin
├── .agents/skills/                         # Fonte canônica autocontida das skills (padrão aberto)
│   └── character-side/                     # /sprite-machine:character-side
│       ├── SKILL.md                        # Protocolo completo (Setup + Gates 0–4)
│       ├── references/
│       │   └── prompt-templates.md         # Templates Gate 3A (#FFFFFF) e Gate 3B (#00FF00)
│       └── scripts/
│           ├── inspect_input.py            # Gate 0: inspeção e seleção de frames
│           ├── build_guide.py              # Gates 1–2: alinhamento + guia corporal
│           └── finalize_sheet.py           # Gate 4: finalização (--style hd|pixel) + QA + strip Godot
├── install.py                              # Instalador (plugin Antigravity + skills multi-client)
├── docs/ideas/                             # One-pagers de concepção (v1 e v2 SpriteMachine)
├── STATUS.md                               # Registro vivo de status e limitações
└── README.md
```

---

## Pré-requisitos

- **Python 3.10+**
- **[uv](https://docs.astral.sh/uv/)** *(recomendado)* — os scripts usam cabeçalho PEP 723, então `uv run` instala as dependências automaticamente (`pillow`, `numpy`, `opencv-python-headless`, `mediapipe`).
- **Um client de agente com suporte a Plugins/Skills** e geração/edição de imagem com referência (ex.: Antigravity com Nano Banana, Claude Code, Cursor, Codex).
- **Internet na primeira execução** (apenas para baixar pacotes no cache do `uv` e o modelo `pose_landmarker_heavy.task` em `~/.cache/sprite-machine/`).

---

## Instalação

Use o `install.py` (Python stdlib pura, sem dependências):

```powershell
# Antigravity — instala o bundle completo do plugin em ~/.gemini/config/plugins/sprite-machine
python install.py --client antigravity

# Outros clients — instala todas as skills autocontidas de .agents/skills/
python install.py --client claude               # ~/.claude/skills/
python install.py --client cursor               # ~/.cursor/skills/
python install.py --client codex                # ~/.codex/skills/
python install.py --client all                  # Plugin Antigravity + todos os clients acima

# Instalação local em um projeto específico (ex.: seu repo do Godot)
python install.py --project C:\caminho\do\seu-jogo

# Diretório customizado de skills ou de plugins
python install.py --dest C:\qualquer\pasta\skills
python install.py --plugin-dest C:\qualquer\pasta\plugins
```

Para atualizar uma instalação existente, adicione `--force`. Se o instalador detectar a skill legada `~/.gemini/config/skills/spritesheet-rotoscope`, exibirá um aviso recomendando removê-la para evitar duplicidade.

---

## Como Usar (`/sprite-machine:character-side`)

1. Coloque a referência do personagem (imagem ou descrição) e o vídeo/GIF/folha do movimento no seu projeto (ex.: `inputs/`).
2. Invoque `/sprite-machine:character-side` informando o cycle (`walk`, `run`, `jump`, `idle`, etc.).
3. Na **1ª execução no projeto**, o agente pergunta o estilo visual e grava `spritemachine.json` na raiz do projeto:
   - **`hd`** — Rotoscopia cel-shading limpa (`256×256`, alpha suave sem halo, cores reais, Godot `Texture Filter = Linear`).
   - **`pixel`** — Rotoscopia + Pixel Art (`128×128`, alpha binário `{0, 255}`, paleta travada `MAXCOVERAGE`, Godot `Texture Filter = Nearest`).
4. O agente executa **Gate 0 → Gates 1–2 → Gate 3A (`character_ref.png` em `#FFFFFF`) → Gate 3B (`#00FF00`) → Gate 4**, validando métricas automáticas e previews visuais antes de avançar.
5. Nos cycles seguintes do mesmo personagem, o agente reutiliza `character_ref.png` (identidade), `spritemachine.json` (estilo) e `--palette-ref` no modo `pixel`.

### Importação no Godot 4.x (2D / 2.5D)

O Gate 4 exporta tiras horizontais uniformes (`<anim>_godot_strip.png`):

1. Arraste `<anim>_godot_strip.png` para o projeto Godot.
2. Em `Sprite3D` ou `Sprite2D`:
   - `Hframes` = quantidade de frames (`8` para `walk`/`run`/`jump`, `6` para `idle`)
   - `Vframes` = `1`
   - `Texture Filter` = `Nearest` (`--style pixel`) ou `Linear` (`--style hd`)
3. Anime `frame` no `AnimationPlayer` (ou use `AnimatedSprite3D`/`AnimatedSprite2D`).

---

## Modos de Âncora Suportados

| Modo (`--anchor`) | Uso típico | Comportamento |
|---|---|---|
| `grounded` | `walk` | Pés travados na linha de chão (`--floor-y`), X balanceado pelo quadril |
| `preserve_flight` | `run` | Preserva elevação real de frames aéreos acima do chão global |
| `physics_jump` | `jump` | Poses terrestres no chão (`--grounded-slots`), poses aéreas centralizadas para a física da engine |
| `boot_locked` | `idle` | Trava X e Y nas botas plantadas para evitar deslizamento durante respiração |
