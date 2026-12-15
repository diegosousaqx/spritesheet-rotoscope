# Gate 3 Prompt Templates (Character Reference & Cel-Shading Paint-Over)

---

## Gate 3A — Canonical Character Reference Template (Single Pose on Solid White `#FFFFFF`)

Use this template **first** whenever the character does not yet have a saved `<character-dir>/character_ref.png` (for example, when starting from a text description, a scene/textured background, a frontal or 3/4 portrait, or a multi-pose sheet). Save the approved output as `<character-dir>/character_ref.png` and reuse that exact file across every animation cycle (`walk`, `run`, `jump`, `idle`, etc.) for that character.

```text
Generate a single isolated full-body character reference sheet containing
EXACTLY ONE neutral standing pose of the character in clean side profile
facing <DIRECTION> (left or right, matching the rotoscope guide).

Source input:
- <PATH_TO_SOURCE_IMAGE_OR_CHARACTER_DESCRIPTION>

CRITICAL REQUIREMENTS:
1. Single Isolated Full-Body Pose:
   - Draw ONLY ONE figure standing upright in a relaxed neutral side-profile
     stance facing <DIRECTION>, centered in the frame with generous white
     margin on all sides — NO cropped hair, horns, hands, clothing, or boots.
   - Do NOT generate a turnaround, multiple angles, close-ups, or multiple poses.
2. Exact Character Identity & Colors:
   - Preserve the exact face/head silhouette, hair/horns, proportions, clothing,
     and base colors from the source (<SHORT_CHARACTER_VISUAL_SUMMARY>).
   - If converting a frontal or 3/4 reference into a side profile, carry over
     every reference color and material identically across both sides.
   - Keep left and right limbs in the exact same base color (unless the source
     design itself is explicitly asymmetrical).
3. Art Style (High-Contrast Cel-Shading — NOT pixel art):
   - Flat solid base colors with sharp, hard-edged shadows.
   - Crisp clean silhouette, NO soft airbrush gradients, NO painterly smudge,
     NO film grain, NO motion blur, NO glow, NO rim lighting.
4. Background (CRITICAL — Solid Pure White):
   - Completely uniform, flat, solid pure white (#FFFFFF) across the entire
     canvas.
   - Do NOT draw cast ground shadows, floor lines, grids, props, text, labels,
     or color swatches. ONLY the single character figure on flat solid #FFFFFF.
```

---

## Gate 3B — Paint-Over Grid Template (`4x2`, `3x2`, or `2x2` on `#00FF00`)

Use the base template below when calling your client's image generation/editing tool (such as Antigravity `image-generator` / Nano Banana). Always attach:
1. **Canonical single-pose character reference** (`<character-dir>/character_ref.png` from Gate 3A, isolated on solid `#FFFFFF` white).
2. **`guide_bodyparts_<C>x<R>.png`** from Gate 2.

### Base Template (`4x2`, `3x2`, or `2x2`)

```text
Generate a single <COLS>-column by <ROWS>-row sprite sheet (<N> poses total,
aspect ratio <ASPECT>) by rotoscoping the character from the reference image
directly over the exact <N> poses in the pose guide grid.

Reference images:
1. Character design reference: <PATH_TO_CHAR_REF>
2. <COLS>x<ROWS> rotoscope pose guide grid: <PATH_TO_GUIDE_GRID>

CRITICAL REQUIREMENTS:
1. Exact <COLS>x<ROWS> Layout & Alignment: Keep all <N> figures in the exact
   same <COLS>-column x <ROWS>-row grid positions, scale, and vertical
   placement as the pose guide grid. Every figure must fit completely inside
   its cell with generous margin — NO cropped hair, hands, clothing, or boots.
2. Exact Character Identity & Palette across ALL <N> frames: Match the character
   reference identically in every frame (<SHORT_CHARACTER_VISUAL_SUMMARY>).
   Keep head size, body proportions, clothing length, and exact base colors
   100% consistent across all <N> poses. If turning a frontal/3/4 reference into
   a side profile, preserve every reference color and material identically.
3. Exact Body-Part Pose Fidelity from the guide grid (guide colors are
   POSE/DEPTH MARKERS ONLY — NEVER copy guide colors or tint limbs differently):
   - Yellow = head (facing <DIRECTION>)
   - Cyan = torso
   - Bright Green = NEAR arm (closer to camera)
   - Dark Blue = FAR arm (behind torso)
   - Bright Red = NEAR leg (closer to camera)
   - Dark Purple = FAR leg (behind near leg)
   - NEAR and FAR limbs MUST use the exact same base color and material from
     the character reference in EVERY frame (unless the reference itself is
     asymmetrical). Separate overlapping limbs ONLY with a crisp dark silhouette
     edge or subtle darker ambient shadow — NEVER paint the far arm or far leg
     in a lighter or different hue.
   - <CYCLE_SPECIFIC_ADDON>
4. Art Style (High-Contrast Cel-Shading — NOT pixel art):
   - Flat solid base colors with sharp, hard-edged shadows.
   - Crisp clean silhouettes, NO soft airbrush gradients, NO painterly smudge,
     NO film grain, NO motion blur, NO glow.
5. Background (CRITICAL for chroma key):
   - Completely uniform, flat, solid bright chroma-key green (#00FF00) across
     the entire canvas.
   - Do NOT draw grid lines, do NOT draw the red floor line, do NOT draw cast
     ground shadows, do NOT add text, labels, or numbers. ONLY the <N>
     character figures on flat solid #00FF00 green.
```

*(Note: if your character wears bright green clothes, swap the chroma background to flat solid bright magenta `#FF00FF`.)*

---

## Cycle-Specific Add-ons (`<CYCLE_SPECIFIC_ADDON>`)

- **Walk (`4x2`, aspect `16:10` or `16:9`):**
  > Let loose clothing/coat tails swing naturally with the stride without hiding leg separation. Keep foot ground baseline identical across all 8 poses.

- **Run / Sprint (`4x2`, aspect `2:1` or `16:9`):**
  > Preserve the forward-leaning sprint posture and airborne frames where both feet leave the ground. Let loose clothing/coat tails billow dynamically behind the torso due to speed without overlapping neighboring cells.

- **Jump (`4x2`, aspect `2:1` or `16:9`):**
  > Keep head size and body scale strictly identical across all 8 poses — do NOT enlarge compact mid-air tucked poses! Let loose clothing trail behind on takeoff/rise, fold cleanly during mid-air tuck, flutter upward/behind during the fall, and settle on landing.

- **Idle (`3x2` aspect `6:5`/`4:3` or `2x2` aspect `1:1`):**
  > ANTI-FLICKER LOCK: Because this is a calm standing idle loop, keep the head shape, hair/horns, facial profile, clothing folds, limb colors/shading, and planted boots virtually IDENTICAL across all frames — ONLY animate the subtle natural breathing chest rise/fall, slight posture sway, and gentle relaxed arm movement shown in the guide.
