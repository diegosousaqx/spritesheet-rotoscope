# Stage 3 Prompt Templates (Cel-Shading Paint-Over)

Use the base template below when calling your client's image generation/editing tool (such as Antigravity `image-generator` / Nano Banana). Always attach:
1. **Single-pose character reference** (clean isolated pose on white background).
2. **`guide_bodyparts_<C>x<R>.png`** from Gate 2.

---

## Base Template (`4x2`, `3x2`, or `2x2`)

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
2. Exact Character Identity across ALL <N> frames: Match the character
   reference identically in every frame (<SHORT_CHARACTER_VISUAL_SUMMARY>).
   Keep head size, body proportions, and clothing length 100% consistent across
   all <N> poses.
3. Exact Body-Part Pose Fidelity from the guide grid:
   - Yellow = head (facing <DIRECTION>)
   - Cyan = torso
   - Bright Green = NEAR arm (closer to camera — primary darker shade)
   - Dark Blue = FAR arm (behind torso — slightly lighter/distinct shade so it
     separates cleanly from the torso)
   - Bright Red = NEAR leg (closer to camera — primary darker shade)
   - Dark Purple = FAR leg (behind near leg — slightly lighter/distinct shade
     so front and back legs stay clearly separated)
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
  > ANTI-FLICKER LOCK: Because this is a calm standing idle loop, keep the head shape, hair spikes, facial profile, clothing folds, and planted boots virtually IDENTICAL across all frames — ONLY animate the subtle natural breathing chest rise/fall, slight posture sway, and gentle relaxed arm movement shown in the guide.
