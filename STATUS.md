# Status do Projeto — Spritesheet Rotoscope

> Última atualização: **2026-12-15**  
> Fase atual: **v1.1 — Gate 3A (referência canônica `#FFFFFF`) + check de consistência de cor (`color_drift`) validados**

---

## Resumo dos Componentes

| Componente | Caminho | Status | Notas |
|---|---|---|---|
| One-pager / Spec | `docs/ideas/spritesheet-rotoscope.md` | Concluído | Direção A fechada (Godot 4.6 + Nano Banana) |
| Skill principal | `.agents/skills/spritesheet-rotoscope/SKILL.md` | Concluído | Padrão aberto Agent Skills, Gates 0–4 com Gate 3A (ref canônica `#FFFFFF`) e Gate 3B |
| Templates de prompt | `.agents/skills/spritesheet-rotoscope/references/prompt-templates.md` | Concluído | Templates validados para Gate 3A (ref `#FFFFFF`) e Gate 3B (`walk`, `run`, `jump`, `idle`) |
| Gate 0 CLI | `.agents/skills/spritesheet-rotoscope/scripts/inspect_input.py` | Validado | Testado em `.gif`, `.mp4` e folha estática `.png` |
| Gates 1–2 CLI | `.agents/skills/spritesheet-rotoscope/scripts/build_guide.py` | Validado | MediaPipe Heavy (`VIDEO`/`IMAGE`), 4 modos de âncora, cobertura `>= 72%` |
| Gate 4 CLI | `.agents/skills/spritesheet-rotoscope/scripts/finalize_sheet.py` | Validado | Chroma-key + `inpaint`, alpha binário, paleta compartilhada (`--palette-ref`), `color_drift`, `compare.png` |
| Instalador multi-client | `install.py` | Validado | Testado em diretório temporário; suporta Antigravity, Claude, Cursor, Codex, projeto e `--dest` |

---

## Matriz de Cycles Validados (Personagem Noir 128×128)

Todos os 4 cycles abaixo passaram nos Gates 0–4 com a CLI unificada, compartilhando a mesma paleta de 14 cores e a mesma escala corporal:

| Cycle | Entrada testada | Grade Gate 3 | Strip Godot 4.6 | Modo `--anchor` | Métricas Gate 4 | Status |
|---|---|---|---|---|---|---|
| **Walk** | `inputs/walk_cycle.gif` (8f, fundo branco) | `4×2` | `1024×128` (`hframes=8`) | `grounded` | `foot_drift=0px`, `height_var=3.5%`, `14/14` cores | Validado |
| **Run** | `inputs/run_cycle_sideview.gif` (15f, 25fps, watermark + blur) | `4×2` | `1024×128` (`hframes=8`) | `preserve_flight` | `flight=0..7px`, `height_var=5.8%`, `14/14` cores | Validado |
| **Jump** | `inputs/jumping_animation_steps.png` (folha estática 10 poses) | `4×2` | `1024×128` (`hframes=8`) | `physics_jump` | `grounded_drift=0px`, ápice `66px` vs pé `110px`, `14/14` cores | Validado |
| **Idle** | `inputs/idle_man_ref.mp4` (10s, 24fps, chroma verde real) | `3×2` | `768×128` (`hframes=6`) | `boot_locked` | `foot_drift=0px`, `height_var=0.9%`, `color_drift=0.077/0.25`, `14/14` cores (revalidado com Gate 3A em `spike/test_idle_suite/`) | Validado |

---

## Problemas Descobertos e Já Resolvidos

- [x] **Aspect ratio de tira `8×1` esmagava sprites na IA** → resolvido usando grades `4×2` / `3×2` no Gate 3 e remontando para tira horizontal `N×1` só no Gate 4.
- [x] **Fundo branco comia o rosto pálido na borda externa** → resolvido usando fundo chroma-key `#00FF00` + `cv2.inpaint` antes do downscale `INTER_AREA`.
- [x] **Quantização `MEDIANCUT` acinzentava detalhes claros raros** → resolvido trocando para `MAXCOVERAGE` + `--palette-ref` entre cycles.
- [x] **MediaPipe `lite` perdia pernas em frames com *motion blur*** → resolvido adotando `pose_landmarker_heavy` + modo `VIDEO` (2 passadas) + gate de cobertura do esqueleto `>= 72%`.
- [x] **Traços finos em alta resolução falhavam detecção na pose encolhida do pulo** → resolvido normalizando o probe do `IMAGE` mode para ~260px com `INTER_AREA` + margem de 60px.
- [x] **Membro de trás mudando de cor/tom entre frames ou puxando cor do guia** → resolvido reforçando cor base idêntica entre membros no template do Gate 3B e adicionando o check `color_consistency` (`frame_color_drifts`) no Gate 4.
- [x] **Skill não gerava referência compartilhada em fundo branco quando o input não era pose única** → resolvido dividindo o Gate 3 em **Gate 3A** (geração/isolamento obrigatório de `character_ref.png` em `#FFFFFF` + template dedicado) e **Gate 3B** (pintura da grade em `#00FF00`), com duplo lock entre cycles (`character_ref.png` + `--palette-ref`).

---

## Limitações Abertas / Backlog de Evolução

- [ ] **Vídeos `.mp4` com fundo natural (sem fundo branco ou chroma-key)** — adicionar segmentação de pessoa automática (ex.: MediaPipe Selfie/Image Segmenter ou `rembg`) no `build_guide.py`.
- [ ] **Cycles com armas/objetos na mão (`aim`, `shoot`, `reload`, ataque corpo a corpo)** — testar consistência de prop no Gate 3 e confirmar âncora X pelo quadril com braços estendidos.
- [ ] **Cycles adicionais planejados** — `crouch`, `hit`, `death` (one-shots).
- [ ] **Calibração automática de escala entre cycles por comprimento de osso** — substituir ajuste manual de `--target-h` em poses inclinadas (ex.: `run`).
- [ ] **Teste real dentro do Godot 4.6** — validar `Sprite3D` + `AnimationPlayer` + shaders/iluminação 2.5D no projeto do jogo.
- [ ] **Teste limpo de `uv run` em máquina/pasta sem `.venv`** — confirmar execução zero-setup em ambiente zerado.
- [ ] **Limpeza opcional da pasta `spike/`** — após migrar os sprites finais para o projeto Godot, `spike/` pode ser arquivada ou removida.
