# SpriteMachine — Plugin Modular de Sprites 2D/2.5D (v2.0)

## Problem Statement
Como podemos evoluir o pipeline validado de rotoscopia 2D lateral em pixel art para um **plugin modular (`SpriteMachine`)** que permita a devs solo/indies produzir spritesheets consistentes em **rotoscopia cel-shading HD** ou **pixel art** — mantendo `.agents/skills/` autocontido e portátil entre clients — e que escale naturalmente para novos tipos de assets (outros ângulos, criaturas, objetos/armas, cenários) sem perder a unidade visual do jogo?

## Recommended Direction
Transformar o projeto no plugin **`SpriteMachine`** (`name: "sprite-machine"`, `displayName: "SpriteMachine"`), adotando a **Direção B (Plugin Enxuto + Dual-Style + Style Lock de Projeto)**. O repositório mantém `.agents/skills/` como **única fonte de verdade autocontida** (compatível com o padrão aberto Agent Skills, Claude Code, Cursor e Codex), enquanto um manifesto fino (`plugin.json` + `assets/logo.svg`) permite ao `install.py --client antigravity` empacotar e instalar o bundle completo em `~/.gemini/config/plugins/sprite-machine/` sem duplicação de código no git.

A primeira skill dentro do plugin passa a ser **`character-side`** (`/sprite-machine:character-side`), preservando todos os Gates 0–4 já validados (incluindo o Gate 3A de referência canônica `#FFFFFF`) e introduzindo a escolha explícita de estilo na primeira execução do projeto: **Rotoscopia HD Cel-Shading (`--style hd`, 256–320px por célula, alpha anti-aliased limpo, sem quantização destrutiva)** ou **Rotoscopia + Pixel Art (`--style pixel`, 128px por célula, alpha binário `{0, 255}`, paleta travada `MAXCOVERAGE`)**.

Para resolver a consistência entre múltiplos personagens — e preparar o terreno para futuras skills (`/sprite-machine:character-topdown`, `/sprite-machine:creature`, `/sprite-machine:prop`, `/sprite-machine:tileset`) — o plugin grava um manifesto de estilo **`spritemachine.json` na raiz do projeto do dev** (estilo padrão, resolução base, engine alvo, direção de luz, paleta mestre, com override opcional por personagem). A leitura desse arquivo acontece dentro da própria skill (evitando `rules/AGENTS.md` sempre ativo para não poluir conversas fora de geração de sprites).

## Key Assumptions to Validate
- [ ] **Qualidade do `--style hd` sem halo verde com alpha anti-aliased:** testar `finalize_sheet.py --style hd` sobre `generated_idle_3x2.jpg` (e 1 cycle dinâmico como `walk`/`run`) e inspecionar o strip final sobre fundo escuro e fundo claro para confirmar ausência de franja chroma `#00FF00`.
- [ ] **Resolução real sem upscale acidental no Gate 3B:** confirmar que células de `256×256` / `320×320` em grades `4×2` e `3×2` mantêm `scale <= 1.0` a partir da saída real do gerador de imagem, e validar o guardrail de Gate 4 contra upscale.
- [ ] **Medição de `color_drift` sem alterar pixels no modo `hd`:** validar que quantizar apenas internamente (em cópia temporária) para calcular `frame_color_drifts` detecta troca de cor entre frames sem degradar o cel-shading HD exportado.
- [ ] **Instalação limpa do bundle no Antigravity + portabilidade multi-client:** testar `python install.py --client antigravity` gerando o plugin funcional em `~/.gemini/config/plugins/sprite-machine/` (com slash command `/sprite-machine:character-side`) e confirmar que `--client claude/cursor/codex` e `--project` continuam instalando `.agents/skills/character-side/` sem quebrar.

## MVP Scope (v2.0)
**Entra:**
- **Empacotamento em Plugin (`sprite-machine`):** `plugin.json` (com `name`, `displayName`, `description`, `version`, `logo`, `suggestedPrompts`), `assets/logo.svg` (ou `.png` 128×128+) e atualização do `install.py` para montar o plugin no Antigravity a partir de `.agents/skills/`, avisando caso detecte a skill legada solta `~/.gemini/config/skills/spritesheet-rotoscope`.
- **Renomeação da skill atual para `character-side`:** `.agents/skills/character-side/` (invocável como `/sprite-machine:character-side`).
- **Escolha guiada de estilo + `spritemachine.json` na raiz do projeto:** na 1ª execução (se `spritemachine.json` não existir na raiz), o agente pergunta ao usuário se deseja **Rotoscopia HD Cel-Shading** ou **Rotoscopia + Pixel Art** e persiste a preferência na raiz do projeto para reuso automático nos cycles e assets seguintes.
- **Suporte Dual-Style no `finalize_sheet.py` (`--style pixel | hd`):**
  - `pixel`: comportamento atual (`128×128`, alpha binário `{0, 255}`, quantização `MAXCOVERAGE`, `--palette-ref`, Godot `Filter = Nearest`).
  - `hd`: célula default `256×256` (até `320×320` sem upscale), alpha anti-aliased com despill + `inpaint`, preservação de cores reais (quantização apenas interna para `color_drift`), guardrail `no_upscale`, Godot `Filter = Linear`.
- **Validação ponta a ponta:** rodar a suíte de teste do `Idle` (e 1 cycle dinâmico) em ambos os estilos (`pixel` e `hd`) com todos os checks de Gate 4 verdes.

**Fica de fora da v2.0 (fases seguintes do plugin):**
- Novas skills de asset (`/sprite-machine:prop`, `/sprite-machine:character-topdown`, `/sprite-machine:creature`, `/sprite-machine:tileset`).
- Lotes `2×2` múltiplos para exportação HD em `512×512+`.
- Reconstrução de vídeo com fundo natural complexo (segmentação automática de pessoa).

## Not Doing (and Why)
- **Extrair um módulo Python `core/` compartilhado fora das skills na v2.0** — quebra a portabilidade autocontida de `.agents/skills/` antes mesmo de existir uma 2ª skill; reavaliar só quando houver duplicação real com 2–3 skills.
- **Usar `rules/AGENTS.md` global dentro do plugin** — fica ativo em todas as conversas do workspace mesmo quando o dev não está criando sprites, desperdiçando contexto; `spritemachine.json` lido sob demanda pela skill resolve o mesmo problema sem ruído.
- **Suportar estilos painterly/aquarela/3D no modo `hd` agora** — degradam o recorte chroma-key `#00FF00` e invalidam o check de `color_drift`; manter o modo `hd` focado em cel-shading limpo preserva o determinismo dos gates.
- **Manter `rotoscope` no nome de todas as skills** — futuras skills como `prop` e `tileset` não usam MediaPipe/rotoscopia de esqueleto; nomear por asset (`character-side`, `prop`, `tileset`) evita camisa de força.

## Decisions Locked
- **Plugin:** `name: "sprite-machine"`, `displayName: "SpriteMachine"`, montado a partir de `.agents/skills/` via `install.py`.
- **Primeira skill:** `.agents/skills/character-side/` (`/sprite-machine:character-side`).
- **Configuração de projeto:** `spritemachine.json` na raiz do projeto do dev (padrão do jogo inteiro, com override opcional por personagem).
- **Migração v1 → v2:** `install.py --client antigravity` detecta e avisa caso a skill avulsa legada `~/.gemini/config/skills/spritesheet-rotoscope` ainda esteja instalada.
