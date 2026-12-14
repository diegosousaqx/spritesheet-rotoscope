# Spritesheet Rotoscope Skill

Skill portátil (padrão aberto **Agent Skills**) + scripts Python CLI para gerar spritesheets 2D/2.5D consistentes e anatomicamente corretos a partir de vídeos, GIFs ou folhas de poses — sem precisar desenhar anatomia à mão.

O pipeline separa o que código faz com 100% de precisão do que IA generativa faz melhor:

```text
Referência (GIF / MP4 / folha de poses)
  ├─ Gate 0 (inspect_input.py)   -> Analisa entrada, gera contact sheet numerado e identifica ciclo
  ├─ Gates 1–2 (build_guide.py)  -> Extrai poses, ancora e gera grade corporal colorida (MediaPipe Heavy)
  ├─ Gate 3 (Agente / IA imagem) -> Pinta o personagem em cel-shading duro sobre chroma-key #00FF00
  └─ Gate 4 (finalize_sheet.py)  -> Remove fundo, downscale sem halo, trava paleta/escala, gera strip Godot + QA
```

> Acompanhamento de cycles validados, métricas e pendências: veja [`STATUS.md`](./STATUS.md).

---

## Estrutura do Projeto

```text
.
├── .agents/skills/spritesheet-rotoscope/   # Fonte canônica da Skill (auto-descoberta)
│   ├── SKILL.md                            # Protocolo completo dos 5 Gates
│   ├── references/
│   │   └── prompt-templates.md             # Templates de prompt cel-shading (Gate 3)
│   └── scripts/
│       ├── inspect_input.py                # Gate 0: inspeção e seleção de frames
│       ├── build_guide.py                  # Gates 1–2: alinhamento + guia corporal
│       └── finalize_sheet.py               # Gate 4: pós-processamento + QA + strip Godot
├── install.py                              # Instalador multi-client (zero dependências)
├── docs/ideas/spritesheet-rotoscope.md     # One-pager de concepção e decisões
├── spike/                                  # Testes validados (walk, run, jump, idle)
├── STATUS.md                               # Registro vivo de status e limitações
└── README.md
```

---

## Pré-requisitos

- **Python 3.10+**
- **[uv](https://docs.astral.sh/uv/)** *(recomendado)* — os scripts usam cabeçalho PEP 723, então `uv run` instala as dependências automaticamente (`pillow`, `numpy`, `opencv-python-headless`, `mediapipe`) sem precisar criar `.venv` manual.
- **Um client de agente com suporte a Skills** e geração/edição de imagem com referência (ex.: Antigravity com Nano Banana, Claude Code, Cursor, Codex).
- **Internet na primeira execução** (apenas para baixar pacotes no cache do `uv` e o modelo `pose_landmarker_heavy.task` em `~/.cache/spritesheet-rotoscope/`).

*(Opcional sem `uv`: crie um `.venv` local e instale `pip install pillow numpy opencv-python-headless mediapipe`.)*

---

## Instalação Passo a Passo

### 1. Clone ou baixe este repositório

```powershell
git clone <url-do-repo>
cd "spritesheet rotoscope"
```

### 2. Instale a Skill no client ou projeto desejado

Use o `install.py` (Python stdlib pura, sem dependências):

```powershell
# Instalação global (fica disponível em qualquer workspace da máquina)
python install.py --client antigravity          # ~/.gemini/config/skills/spritesheet-rotoscope
python install.py --client claude               # ~/.claude/skills/spritesheet-rotoscope
python install.py --client cursor               # ~/.cursor/skills/spritesheet-rotoscope
python install.py --client codex                # ~/.codex/skills/spritesheet-rotoscope
python install.py --client all                  # Todos os clients globais acima

# Instalação local em um projeto específico (ex.: seu repo do Godot)
python install.py --project C:\caminho\do\seu-jogo

# Instalação em qualquer diretório customizado
python install.py --dest C:\qualquer\pasta\skills
```

Para atualizar uma instalação existente, adicione `--force`.

*(Alternativa via CLI aberta, caso o repositório esteja publicado no GitHub: `npx skills add <owner>/<repo>` — a pasta `.agents/skills/spritesheet-rotoscope/` já segue a especificação aberta.)*

### 3. Verifique a instalação

Confirme que o arquivo `SKILL.md` e a pasta `scripts/` existem no destino informado pelo instalador e teste o Gate 0:

```powershell
uv run <pasta-da-skill>/scripts/inspect_input.py --help
```

---

## Como Usar (Resumo Rápido)

1. Coloque uma **imagem limpa de 1 única pose do personagem** (fundo branco) e o **vídeo/GIF/folha de referência** no seu projeto (ex.: `inputs/`).
2. Peça ao agente para criar o spritesheet usando a skill `spritesheet-rotoscope` (informando o tipo de animação: `walk`, `run`, `jump`, `idle`, etc.).
3. O agente executa **Gate 0 → Gates 1–2 → Gate 3 → Gate 4**, validando métricas automáticas e artefatos visuais (`guide_bodyparts_*.png`, imagem gerada, `preview.gif`, `onion_skin.png` e `compare.png`) antes de avançar.
4. Para os cycles seguintes do mesmo personagem, passe `--palette-ref <primeiro-strip>.png` no Gate 4 para manter **exatamente a mesma paleta** entre todas as animações.

### Importação no Godot 4.6 (2.5D)

O Gate 4 exporta tiras horizontais uniformes (`<anim>_godot_strip.png`, célula padrão `128×128`):

1. Arraste `<anim>_godot_strip.png` para o projeto Godot.
2. Em `Sprite3D` (ou `Sprite2D`):
   - `Hframes` = quantidade de frames (`8` para `walk`/`run`/`jump`, `6` para `idle`)
   - `Vframes` = `1`
   - `Texture Filter` = `Nearest`
3. Anime a propriedade `frame` no `AnimationPlayer` (ou importe via `AnimatedSprite3D`).

---

## Modos de Âncora Suportados

| Modo (`--anchor`) | Uso típico | Comportamento |
|---|---|---|
| `grounded` | `walk` | Pés travados na linha de chão (`--floor-y`), X balanceado pelo quadril |
| `preserve_flight` | `run` | Preserva elevação real de frames aéreos acima do chão global |
| `physics_jump` | `jump` | Poses terrestres no chão (`--grounded-slots`), poses aéreas centralizadas para a física da engine controlar o arco |
| `boot_locked` | `idle` | Trava X e Y nas botas plantadas para evitar deslizamento durante respiração |

---

## Limitações Atuais

1. **Fundo natural complexo (rua, sala, cenário real) não é recortado automaticamente:** o `build_guide.py` suporta fundo claro (`white`) e chroma-key verde (`green`). Vídeos com fundo complexo são sinalizados com aviso no Gate 0 e exigem remoção de fundo prévia (ou futura integração com segmentação de pessoa).
2. **Apenas visão lateral (side-view / 2.5D perfil):** animações top-down, isométricas puras ou 4/8 direções ainda não foram testadas nem calibradas no mapa frente/trás do esqueleto.
3. **Calibração manual de altura para poses inclinadas/agachadas:** no Gate 4, animações com tronco muito inclinado (ex.: `run` com `--target-h 86` vs. `walk` com `114`) ainda usam ajuste manual de `--target-h` conferido no `compare.png`, em vez de calibração automática pelo comprimento dos ossos.
4. **Objetos e armas na mão (props) ainda não foram validados:** o MediaPipe rastreia articulações humanas, não armas/espadas; cycles como `aim`/`shoot` exigem validação prática para garantir consistência do objeto entre frames.
5. **Dependência do modelo de imagem no Gate 3:** a consistência de identidade depende de um modelo que aceite múltiplas imagens de referência (ficha do personagem + grade corporal) e respeite grades `4×2` / `3×2` / `2×2`. Personagens com roupa verde-limão precisam trocar o fundo do Gate 3 para magenta (`#FF00FF`).
6. **Chaveamento inicial requer rede na primeira execução em máquina nova:** `uv run` e o download automático do `pose_landmarker_heavy.task` (~30 MB) precisam de internet uma única vez para popular o cache local.
