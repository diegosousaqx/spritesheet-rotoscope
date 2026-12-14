# Spritesheet Rotoscope Skill (Pipeline Guiado por Gates)

## Problem Statement
Como podemos permitir que um dev solo sem experiência em desenho ou animação produza um *walk cycle* lateral em estilo pixel/low-res rotoscopiado (~128px de altura) para seu jogo 2/2.5D no Godot 4.6, partindo de vídeos ou GIFs prontos da internet, combinando guias corporais em Python, pintura cel-shading via Nano Banana e critérios de aceite executáveis em cada etapa?

## Recommended Direction
Construir uma **Skill de agente (`SKILL.md`) + um conjunto enxuto de scripts Python CLI** (sem servidor MCP) que executa o pipeline **Guia Corporal → IA Cel-Shading em Tira → Pós-processamento Determinístico → Validação Executável**. Em vez de pedir para a IA inventar anatomia ou pixel art diretamente a partir de vídeos crus, o Python isola um ciclo limpo de 6–8 poses-chave, remove o fundo, trava os pés na mesma linha de base e gera uma **tira-guia com partes do corpo diferenciadas por cor** (separando membro da frente e de trás e removendo roupa/ruído do ator).

O **Nano Banana** (invocado diretamente pelo agente) atua apenas onde é forte: receber a **ficha do personagem + a tira-guia** e pintar o personagem em **cel-shading de alto contraste** (cores chapadas + sombras duras, sem *anti-aliasing* suave nem textura de filme). Em seguida, o Python faz o trabalho determinístico: fatia a tira, remove fundo residual, faz o downscale limpo para a resolução-alvo (~128px de altura, *nearest-neighbor* / pixel-snap), trava na paleta fixa do personagem (~12–16 cores), exporta uma **tira horizontal uniforme para Godot 4.6** (`hframes = N`, `vframes = 1`, filtro *Nearest*) e gera automaticamente **métricas de aceite + GIF animado + imagem *onion-skin***. Nenhuma etapa avança sem passar no seu gate.

## Key Assumptions to Validate
- [ ] **O Nano Banana respeita a grade da tira-guia sem desalinhar nem trocar membros.** *Como testar:* rodar um teste real com 1 tira-guia de 6–8 poses + 1 ficha de personagem antes de automatizar o resto (se 8 frames degradar a grade, dividir em lotes de 4 frames).
- [ ] **Vídeos/GIFs laterais da internet permitem segmentação corporal limpa o suficiente para servir de molde.** *Como testar:* rodar o script de extração + segmentação/pose em 1–2 referências reais (começando pelo manequim caminhando) antes de fechar o pipeline.
- [ ] **Downscale + quantização de paleta em Python sobre cel-shading duro.** *Como testar:* passar 1 frame cel-shading gerado pelo Nano Banana pelo pós-processamento em 96px / 128px / 160px e comparar lado a lado com a referência.
- [ ] **Os critérios automáticos + GIF/*onion-skin* permitem aprovar/reprovar uma etapa em menos de 15 segundos.** *Como testar:* validar o primeiro *walk cycle* completo no Godot 4.6 (`Sprite3D` / `AnimatedSprite3D`).

## MVP Scope
**Entra (o mínimo para provar 1 personagem + 1 *walk cycle* lateral em loop limpo rodando no Godot 4.6):**
- **Skill (`SKILL.md`):** protocolo rígido de rotoscopia passo a passo, regras de prompt para cel-shading duro (fundo sólido contrastante, sem gradiente, sem contorno cartoon grosso) e parada obrigatória em cada gate.
- **Gate 0 — Validação da Entrada:** checklist + script curto checando formato (vídeo/GIF), FPS, resolução, contagem de frames e estabilidade do perfil lateral.
- **Gate 1 — Seletor de Poses-Chave (`extract_cycle.py`):** isola 1 passo completo em 6–8 frames-chave (contato, queda, passagem, subida — ambos os lados), remove fundo e normaliza altura + linha Y dos pés.
- **Gate 2 — Gerador de Tira Corporal (`build_guide.py`):** gera a tira-guia única (grid uniforme + mapa colorido separando cabeça, tronco, braço/perna frente e trás) para entrada no Nano Banana.
- **Gate 3 — Pintura Cel-Shading via Nano Banana:** o agente gera a tira pintada usando ficha do personagem + tira-guia; aprovação visual humana antes do pós-processamento.
- **Gate 4 — Pós-processamento + Gatekeeper (`finalize_sheet.py`):** fatia a tira, remove fundo residual, aplica downscale limpo (~128px altura), trava na paleta de N cores, exporta o PNG horizontal uniforme pronto para `hframes = N, vframes = 1` no Godot 4.6 e valida automaticamente:
  - dimensões exatas de célula e transparência limpa (sem halo);
  - estabilidade da linha dos pés (anti *foot-sliding*) e variação máxima de altura;
  - paleta dentro do limite de N cores;
  - gera `preview.gif` + `onion_skin.png` para aceite final.

**Fica de fora do MVP:**
- Qualquer animação além do *walk cycle* lateral (idle, mira, tiro, corrida entram só depois de o *walk* ficar impecável no Godot 4.6).

## Not Doing (and Why)
- **Servidor MCP** — Complexidade de infraestrutura desnecessária para 1 dev solo; `SKILL.md` + scripts Python CLI entregam o mesmo fluxo com debug direto.
- **Exportação de JSON/metadados customizados** — O Godot 4.6 fatia tiras horizontais uniformes nativamente via `hframes`/`vframes` em `Sprite3D`/`AnimatedSprite3D`.
- **Efeitos de câmera/pós-processamento no sprite (grão de filme, aberração cromática, iluminação ambiente)** — Isso pertence aos shaders/iluminação da engine 2.5D; assar isso no spritesheet destrói a consistência de luz.
- **Múltiplas direções (4-way / 8-way) e roupas modulares** — Multiplica exponencialmente o escopo antes de provar a qualidade de um único ciclo lateral.
- **Treino local de LoRA / ComfyUI / ControlNet** — Foge da restrição de usar geração na nuvem (Nano Banana) + Python local leve.
- **Download/scraping automático de vídeos da internet** — A escolha e download do vídeo/GIF ficam manuais para evitar ruído e referências ruins.

## Decisions Locked
- **Modelo de imagem:** Nano Banana (invocado pelo agente).
- **Engine alvo:** Godot v4.6 (2.5D, tira horizontal uniforme `hframes = N, vframes = 1`, filtro *Nearest*).
- **Referência visual:** Proporção humana realista, perfil lateral, ~128px de altura, cel-shading noir de alto contraste.
