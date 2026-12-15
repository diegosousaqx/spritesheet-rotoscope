---
name: character-side
description: >-
  Creates consistent, anatomically accurate 2D/2.5D side-profile character
  spritesheets in either clean HD cel-shaded rotoscoping or pixel art from
  reference videos, GIFs, or multi-pose sheets using a gated pipeline
  (MediaPipe body-part guides, canonical white-bg character ref, cel-shaded AI
  paint-over on chroma green, deterministic finalization, and executable QA
  checks). Part of the SpriteMachine plugin; use whenever the user wants to
  animate a side-view humanoid game character cycle (walk, run, jump, idle,
  crouch, aim, attack) for Godot or another 2D/2.5D engine.
---

# SpriteMachine — Side-Profile Character (`character-side`)

Build consistent, flicker-free side-profile character spritesheets in **HD cel-shading** or **pixel art** by splitting work cleanly between deterministic Python geometry and AI cel-shading:

```text
Reference (GIF / MP4 / static sheet) + Character Input (image or description)
  -> Setup: Read or create project `spritemachine.json` (style: hd vs pixel)
  -> Gate 0: Inspect input & pick keyframes
  -> Gate 1 & 2: Align + MediaPipe heavy color-coded body-part grid (4x2 / 3x2 / 2x2)
  -> Gate 3A: Canonical character reference (isolated single side-profile pose on solid #FFFFFF white — saved & reused across all cycles)
  -> Gate 3B: AI cel-shaded paint-over on flat #00FF00 chroma green
  -> Gate 4: Chroma-key + anti-bleed downscale (`--style hd|pixel`) + horizontal strip + QA
```

**Core rule:** Never advance past a gate if its script exits non-zero or its visual preview fails inspection.

## Project Style Setup (`spritemachine.json`)

Before running Gate 0, check for `spritemachine.json` at the **project root**:

- **If it exists:** load `style` (`"hd"` or `"pixel"`), `cell_size`, `target_h`, `floor_y`, and `engine`, and reuse them across all cycles/characters (allow explicit per-character overrides if the user asks).
- **If it does NOT exist:** ask the user **once** which visual style they want for the project, then save `spritemachine.json` at the project root:

| Style (`--style`) | Visual Output | Default Gate 4 Dimensions | Alpha & Colors | Godot Texture Filter |
|---|---|---|---|---|
| **`hd`** | Clean cel-shaded rotoscoping (anime / Hollow Knight / 2.5D) | `256×256` (`target_h=228`, `floor_y=248`, up to `320` without upscale) | Smooth anti-aliased alpha, full cel colors (no destructive quantization) | `Linear` |
| **`pixel`** | Rotoscoping + pixel art | `128×128` (`target_h=114`, `floor_y=124`) | Binary alpha `{0, 255}`, locked `MAXCOVERAGE` palette (`--max-colors 14` + `--palette-ref`) | `Nearest` |

Example `spritemachine.json`:

```json
{
  "style": "hd",
  "cell_size": 256,
  "target_h": 228,
  "floor_y": 248,
  "engine": "godot"
}
```

## Running Scripts

Scripts declare PEP 723 dependencies and run portably via `uv run` (or directly with a local `.venv` that has `pillow`, `numpy`, `opencv-python-headless`, `mediapipe`):

- [inspect_input.py](./scripts/inspect_input.py)
- [build_guide.py](./scripts/build_guide.py)
- [finalize_sheet.py](./scripts/finalize_sheet.py)

On first run, `build_guide.py` caches `pose_landmarker_heavy.task` in `~/.cache/sprite-machine/` (or reuses `~/.cache/spritesheet-rotoscope/`, `./models/pose_landmarker_heavy.task`, or `--model`).

---

## Anchor & Grid Cheat Sheet

Choose the mode that fits the animation before running Gate 1:

| Animation | Typical Grid | `--anchor` | Key Flags |
|---|---|---|---|
| **Walk** | `4x2` (8 frames) | `grounded` | `--target-h 256` (guide) / `114` (128px cell) |
| **Run / Sprint** | `4x2` (8 frames) | `preserve_flight` | `--target-h 216` (guide) / `86` (leaning scale calibrated to upright walk) |
| **Jump** | `4x2` (8 frames) | `physics_jump` | `--grounded-slots 1,7,8 --upright-slot 8` (engine physics owns vertical arc) |
| **Idle** | `3x2` (6) or `2x2` (4) | `boot_locked` | Locks X & Y to planted boots so feet never slide while breathing |

**Never feed an `8x1` ultra-wide strip to an image generator.** Always paint in a compact `4x2`, `3x2`, or `2x2` grid (~16:9 / 4:3 native aspect) and let `finalize_sheet.py` repack into a uniform horizontal strip (`hframes = N, vframes = 1`).

---

## Gate 0 — Input Inspection & Keyframe Selection

Run:

```bash
uv run <skill-dir>/scripts/inspect_input.py --input <source> --out-dir <work-dir>
```

Inspect the printed JSON and the generated `gate0_contact_sheet.png` (or `gate0_poses_detected.png`):

- **Pass criteria:** Clean side-profile silhouette, stable camera, recognizable cycle, `bg_hint` is `white` or `green` (if `complex`, warn the user before proceeding).
- **Select keyframes:**
  - Loop cycles (`walk`, `run`): pick 6–8 evenly spaced frames covering 1 complete left+right stride so the last frame flows back into frame 1.
  - `idle`: read the `top_y` / `mid_x` wave from the JSON to isolate 1 full breathing period and pick 4 or 6 timestamps (`--times`).
  - Static sheets (`jump`, `attack`): pick the exact 1-based pose indices (`--frames`), dropping redundant run-up poses.

---

## Gates 1 & 2 — Alignment & Body-Part Guide Grid

Run:

```bash
uv run <skill-dir>/scripts/build_guide.py \
  --input <source> \
  --out-dir <work-dir> \
  --cols 4 --rows 2 \
  --frames 1,3,5,7,9,11,13,15 \
  --anchor preserve_flight \
  --target-h 216
```

*(For long videos, pass `--times 2.0,2.67,3.33,4.0,4.67,5.33` instead of `--frames`.)*

**Automatic checks (must exit 0):**
- Zero edge clipping across all cells.
- MediaPipe heavy pose confidence `>= 0.50` on every frame.
- Skeleton span coverage `>= 0.72` of silhouette (catches missed limbs during motion blur).

**Visual gate (mandatory):** Open `guide_bodyparts_<C>x<R>.png` and verify:
- Color-coded depth order is consistent: **Yellow** = head, **Cyan** = torso, **Bright Green** = near arm, **Dark Blue** = far arm, **Bright Red** = near leg, **Dark Purple** = far leg.
- No swapped front/back limbs and no missing extremities. If a frame fails, adjust `--frames` or `--target-h` and rerun before touching image generation.

---

## Gate 3A — Canonical Character Reference (Shared Across Cycles)

Every character MUST have a single reusable **canonical reference image** saved at a shared path (e.g., `<character-dir>/character_ref.png`): **one isolated full-body standing pose on a flat solid `#FFFFFF` white background**, rendered in hard-edged cel-shading and facing the same side-profile direction as the Gate 2 guide (`--facing`).

1. **If `<character-dir>/character_ref.png` already exists** (2nd+ animation cycle of the same character, or the user already supplied an isolated single-pose side-profile image on flat `#FFFFFF` white): **reuse that exact file unchanged** as `<PATH_TO_CHAR_REF>` in Gate 3B so identity and proportions stay locked across cycles.
2. **If it does NOT exist** (user gave a text description, a scene/colored background, a frontal/3/4 portrait, or a multi-pose sheet/strip): **generate or isolate it first** using the **Gate 3A Character Reference Template** in [prompt-templates.md](./references/prompt-templates.md), save it to `<character-dir>/character_ref.png`, and pass the visual gate below before running Gate 3B.

**Never pass a multi-frame strip, a scene image, or a raw unnormalized input directly into Gate 3B.**

**Visual gate (mandatory when newly generated):** Inspect `<character-dir>/character_ref.png` before moving to Gate 3B. Verify:
- Single full-body neutral standing pose matching the guide's facing direction (`left`/`right`) with generous margin (zero clipping).
- Exact character identity, proportions, and colors from the user's source (no invented accents or mismatched left/right limb colors).
- Flat hard-edged cel-shading on a completely uniform `#FFFFFF` solid white background (zero ground shadow, zero floor line, zero text, zero extra turnaround views).

---

## Gate 3B — Cel-Shaded Paint-Over (Image Generation)

Read the **Gate 3B Paint-Over Grid Template** in [prompt-templates.md](./references/prompt-templates.md) and invoke your client's image generation/editing tool (e.g., Antigravity `image-generator` / Nano Banana) with:
1. The canonical single-pose white-background reference (`<character-dir>/character_ref.png` from Gate 3A).
2. `guide_bodyparts_<C>x<R>.png` from Gate 2.

**Critical prompt invariants:**
- Request **flat hard-edged cel-shading** (NOT pixel art — Python handles pixel downscaling and palette locking deterministically).
- Request a **flat solid `#00FF00` chroma-key green background** with zero grid lines, zero floor lines, zero cast shadows, and zero text (protects pale/white character details on outer edges).
- Match the exact `<C>x<R>` grid layout, treat guide colors as **pose-only markers**, and keep near/far limbs in the **exact same base color** as the character reference (separate overlaps only with crisp silhouette edges or subtle darker ambient shadow — never a lighter or differently tinted far limb).

**Visual gate (mandatory):** Inspect the generated image before finalizing. Verify character identity, pose fidelity, consistent near/far limb colors matching `<character-dir>/character_ref.png` across every cell (no lighter/tinted far arm or leg, no frame-to-frame color flip, no guide-color bleed), zero cell-edge clipping, and uniform `#00FF00` background. Regenerate if any cell is broken.

---

## Gate 4 — Finalization, Cross-Cycle Lock & Acceptance QA

Run (pass `--style hd` or `--style pixel` from `spritemachine.json`; cell/target/floor defaults follow `--style` unless explicitly overridden):

```bash
uv run <skill-dir>/scripts/finalize_sheet.py \
  --input <work-dir>/generated_grid.jpg \
  --out-dir <work-dir>/out \
  --name <cycle-name> \
  --style pixel \
  --cols 4 --rows 2 \
  --anchor grounded \
  --max-colors 14 \
  --fps 8
```

**Cross-animation consistency (for 2nd+ cycle of the same character):**
- Reuse the exact same `<character-dir>/character_ref.png` from Gate 3A in Gate 3B (identity lock, both `hd` and `pixel`).
- In `pixel` mode, pass `--palette-ref <first-cycle>_godot_strip.png` to lock onto the exact shared palette (color lock).
- Pass `--compare <walk_strip.png> ...` to generate `compare.png` and verify head/body scale matches across animations (for leaning/crouched poses like `run`, calibrate `--target-h` against the upright `walk` strip until head sizes match in `compare.png`).

**Automatic checks (must exit 0):**
- Exact horizontal strip dimensions (`cell_w * N` × `cell_h`).
- Zero edge clipping and `no_upscale` (`scale <= 1.0`, prevents blurry HD upscaling).
- Style-specific edge & color quality:
  - `pixel`: binary alpha only (`{0, 255}`) and palette count within limit (matched to `--palette-ref` when provided).
  - `hd`: clean anti-aliased alpha with zero green chroma bleed (`no_chroma_edge_bleed`).
- Inter-frame color consistency (`color_drift <= 0.25` for `boot_locked`, `<= 0.35` for dynamic anchors — measured internally in `hd` without altering exported cel colors).
- Anchor-specific stability (`foot_drift <= 2px` for `grounded`/`boot_locked`, floor contact for `preserve_flight`/`physics_jump`).

**Final visual approval:** Inspect `<name>_godot_strip.png`, `preview.gif`, `onion_skin.png`, and `compare.png` (if present). In Godot 4.x, drop `<name>_godot_strip.png` into `Sprite3D` / `AnimatedSprite3D` with `Hframes = N`, `Vframes = 1`, and Texture Filter = `Nearest` (`pixel`) or `Linear` (`hd`).
