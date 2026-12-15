# /// script
# requires-python = ">=3.10"
# dependencies = ["pillow>=10", "numpy>=1.26", "opencv-python-headless>=4.9"]
# ///
"""Gate 4: Chroma-key, anti-bleed downscale, shared palette lock, Godot horizontal strip export & executable QA."""
import argparse
import sys
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageDraw


def sample_bg_color(cell_rgb: np.ndarray) -> np.ndarray:
    h, w = cell_rgb.shape[:2]
    m = max(8, min(h, w) // 16)
    patches = [
        cell_rgb[m : m + 12, m : m + 12],
        cell_rgb[m : m + 12, w - m - 12 : w - m],
        cell_rgb[h - m - 12 : h - m, m : m + 12],
        cell_rgb[h - m - 12 : h - m, w - m - 12 : w - m],
    ]
    return np.median(np.concatenate([p.reshape(-1, 3) for p in patches], axis=0), axis=0)


def chroma_key_cell(cell_rgb: np.ndarray) -> np.ndarray:
    bg_rgb = sample_bg_color(cell_rgb)
    bg_hsv = cv2.cvtColor(bg_rgb.astype(np.uint8).reshape(1, 1, 3), cv2.COLOR_RGB2HSV)[0, 0]
    hsv = cv2.cvtColor(cell_rgb, cv2.COLOR_RGB2HSV).astype(np.float32)

    dh = np.abs(hsv[:, :, 0] - float(bg_hsv[0]))
    dh = np.minimum(dh, 180.0 - dh)
    rgb_dist = np.linalg.norm(cell_rgb.astype(np.float32) - bg_rgb.astype(np.float32), axis=2)

    is_bg = (rgb_dist < 75.0) | ((dh < 24.0) & (hsv[:, :, 1] > 55.0) & (hsv[:, :, 2] > 50.0))
    fg_mask = (~is_bg).astype(np.uint8) * 255
    n_lbl, labels, stats, _ = cv2.connectedComponentsWithStats(fg_mask, connectivity=8)
    if n_lbl > 1:
        max_area = int(stats[1:, cv2.CC_STAT_AREA].max())
        clean = np.zeros_like(fg_mask)
        for lbl in range(1, n_lbl):
            if stats[lbl, cv2.CC_STAT_AREA] >= max(25, int(max_area * 0.015)):
                clean[labels == lbl] = 255
        fg_mask = clean

    if cell_rgb.shape[0] >= 256:
        fg_mask = cv2.erode(fg_mask, np.ones((3, 3), np.uint8), iterations=1)

    rgb_out = cell_rgb.copy()
    if bg_rgb[1] > bg_rgb[0] + 30 and bg_rgb[1] > bg_rgb[2] + 30:
        rgb_out[:, :, 1] = np.minimum(rgb_out[:, :, 1], np.maximum(rgb_out[:, :, 0], rgb_out[:, :, 2]))

    # Inpaint transparent region with nearest foreground color so INTER_AREA never bleeds chroma into sprite edges
    rgb_clean = cv2.inpaint(rgb_out, (fg_mask == 0).astype(np.uint8), 3, cv2.INPAINT_TELEA)
    return np.dstack([rgb_clean, fg_mask])


def build_palette(frames_rgba: list[np.ndarray], n_colors: int) -> np.ndarray:
    """MAXCOVERAGE preserves small high-contrast highlights (e.g. pale face on dark clothes)."""
    all_fg = np.concatenate([f[f[:, :, 3] == 255][:, :3] for f in frames_rgba], axis=0)
    sample = all_fg[:: max(1, len(all_fg) // 65536)]
    side = int(np.ceil(np.sqrt(len(sample))))
    pad = side * side - len(sample)
    if pad > 0:
        sample = np.vstack([sample, np.repeat(sample[:1], pad, axis=0)])
    pal_img = Image.fromarray(sample.reshape(side, side, 3).astype(np.uint8), "RGB")
    pal_q = pal_img.quantize(colors=n_colors, method=Image.Quantize.MAXCOVERAGE, dither=Image.Dither.NONE)
    return np.array(pal_q.getpalette()[: n_colors * 3], dtype=np.float32).reshape(-1, 3)


def load_palette(strip_path: Path) -> np.ndarray:
    im = np.array(Image.open(strip_path).convert("RGBA"))
    return np.unique(im[im[:, :, 3] == 255][:, :3].reshape(-1, 3), axis=0).astype(np.float32)


def apply_palette(frames_rgba: list[np.ndarray], palette: np.ndarray) -> list[np.ndarray]:
    out = []
    for f in frames_rgba:
        res = f.copy()
        mask = res[:, :, 3] == 255
        pts = res[mask][:, :3].astype(np.float32)
        dists = np.linalg.norm(pts[:, None, :] - palette[None, :, :], axis=2)
        res[mask, :3] = palette[np.argmin(dists, axis=1)].astype(np.uint8)
        res[~mask] = 0
        out.append(res)
    return out


def frame_color_drifts(frames_rgba: list[np.ndarray], palette: np.ndarray) -> list[float]:
    # shortcut: catches frame-to-frame color flips (e.g. a limb changing shade mid-cycle), not a uniform color error present in every frame
    hists = []
    for f in frames_rgba:
        pts = f[f[:, :, 3] == 255][:, :3].astype(np.float32)
        idx = np.argmin(np.linalg.norm(pts[:, None, :] - palette[None, :, :], axis=2), axis=1)
        hists.append(np.bincount(idx, minlength=len(palette)) / max(1, len(idx)))
    med = np.median(hists, axis=0)
    return [float(np.abs(h - med).sum()) for h in hists]


def parse_csv_ints(val: str | None) -> list[int]:
    return [int(x.strip()) for x in val.split(",") if x.strip()] if val else []


def main() -> None:
    p = argparse.ArgumentParser(description="Gate 4: finalize cel-shaded grid into Godot horizontal strip + QA")
    p.add_argument("--input", required=True, type=Path, help="Generated cel-shaded grid image on solid chroma bg")
    p.add_argument("--out-dir", required=True, type=Path)
    p.add_argument("--name", default="anim", help="Output animation prefix, e.g. walk, run, jump, idle")
    p.add_argument("--style", choices=["pixel", "hd"], default="pixel", help="Output style: pixel (128px, binary alpha, palette lock) or hd (256px, smooth alpha, full cel colors)")
    p.add_argument("--cols", type=int, default=4)
    p.add_argument("--rows", type=int, default=2)
    p.add_argument("--cell-w", type=int, default=None)
    p.add_argument("--cell-h", type=int, default=None)
    p.add_argument("--target-h", type=int, default=None)
    p.add_argument("--floor-y", type=int, default=None)
    p.add_argument("--anchor", choices=["grounded", "preserve_flight", "physics_jump", "boot_locked"], default="grounded")
    p.add_argument("--grounded-slots", help="1-based slots touching floor in physics_jump mode, e.g. 1,7,8")
    p.add_argument("--upright-slot", type=int, help="1-based slot used as upright height reference")
    p.add_argument("--palette-ref", type=Path, help="Existing Godot strip PNG whose palette should be locked onto (pixel mode)")
    p.add_argument("--max-colors", type=int, default=14)
    p.add_argument("--fps", type=float, default=8.0)
    p.add_argument("--compare", nargs="*", type=Path, help="Optional existing strips to include in side-by-side comparison")
    args = p.parse_args()

    defaults = (128, 128, 114, 124) if args.style == "pixel" else (256, 256, 228, 248)
    args.cell_w = args.cell_w or defaults[0]
    args.cell_h = args.cell_h or defaults[1]
    args.target_h = args.target_h or defaults[2]
    args.floor_y = args.floor_y or defaults[3]

    args.out_dir.mkdir(parents=True, exist_ok=True)
    n_frames = args.cols * args.rows
    grounded_slots = set(parse_csv_ints(args.grounded_slots))

    sheet = np.array(Image.open(args.input).convert("RGB"))
    sh, sw = sheet.shape[:2]
    cw, ch = sw // args.cols, sh // args.rows
    trim = max(4, min(cw, ch) // 32)
    bg_sample = sample_bg_color(sheet[trim : ch - trim, trim : cw - trim])
    is_green_bg = bool(bg_sample[1] > bg_sample[0] + 30 and bg_sample[1] > bg_sample[2] + 30)

    raw_cells = []
    for r in range(args.rows):
        for c in range(args.cols):
            cell = sheet[r * ch + trim : (r + 1) * ch - trim, c * cw + trim : (c + 1) * cw - trim]
            raw_cells.append(chroma_key_cell(cell))

    bboxes = []
    for f in raw_cells:
        ys, xs = np.where(f[:, :, 3] > 128)
        assert len(ys) > 0, "Empty cell after chroma key"
        bboxes.append((int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())))

    heights = [b[3] - b[1] + 1 for b in bboxes]
    ref_h = float(heights[args.upright_slot - 1]) if args.upright_slot else float(np.median(heights))
    scale = args.target_h / ref_h
    global_floor = max(b[3] for b in bboxes)

    # Guard against accidental clipping on widest/tallest pose
    max_w_s = max((b[2] - b[0] + 1) * scale for b in bboxes)
    max_h_s = max((b[3] - b[1] + 1) * scale for b in bboxes)
    if max_w_s > args.cell_w - 6:
        scale *= (args.cell_w - 6) / max_w_s
    if max_h_s > args.floor_y - 4:
        scale *= (args.floor_y - 4) / max_h_s

    cell_w_in = raw_cells[0].shape[1]
    final_frames, metrics = [], []
    for slot, (f, (x0, y0, x1, y1)) in enumerate(zip(raw_cells, bboxes), 1):
        crop = f[y0 : y1 + 1, x0 : x1 + 1]
        nw = max(1, int(round(crop.shape[1] * scale)))
        nh = max(1, int(round(crop.shape[0] * scale)))
        rgb_s = cv2.resize(crop[:, :, :3], (nw, nh), interpolation=cv2.INTER_AREA)
        a_s = cv2.resize(crop[:, :, 3], (nw, nh), interpolation=cv2.INTER_AREA)
        if args.style == "pixel":
            a_out = np.where(a_s >= 128, 255, 0).astype(np.uint8)
        else:
            a_out = np.where(a_s < 8, 0, np.where(a_s > 247, 255, a_s)).astype(np.uint8)

        ys, xs = np.where(a_out >= 128)
        if args.anchor == "boot_locked":
            boot_band = max(8, nh // 14)
            bys, bxs = np.where((a_out >= 128) & (np.arange(nh)[:, None] >= nh - boot_band))
            anchor_x = float(bxs.mean()) if len(bxs) else float(xs.mean())
            paste_x = int(round(args.cell_w * 0.5 - anchor_x))
            paste_y = args.floor_y - nh
        elif args.anchor == "preserve_flight":
            paste_x = int(round(args.cell_w * 0.5 - (cell_w_in * 0.5 - x0) * scale))
            paste_y = args.floor_y - int(round((global_floor - y1) * scale)) - nh
        elif args.anchor == "physics_jump":
            paste_x = int(round(args.cell_w * 0.5 - float(xs.mean())))
            if slot in grounded_slots:
                paste_y = args.floor_y - nh
            else:
                paste_y = max(4, min(args.floor_y - nh, int(round(args.floor_y * 0.5 - nh * 0.5))))
        else:  # grounded
            paste_x = int(round(args.cell_w * 0.5 - float(xs.mean())))
            paste_y = args.floor_y - nh

        paste_x = max(2, min(args.cell_w - nw - 2, paste_x))
        canvas = np.zeros((args.cell_h, args.cell_w, 4), dtype=np.uint8)
        sx0, sy0 = max(0, -paste_x), max(0, -paste_y)
        dx0, dy0 = max(0, paste_x), max(0, paste_y)
        w_copy = min(nw - sx0, args.cell_w - dx0)
        h_copy = min(nh - sy0, args.cell_h - dy0)
        canvas[dy0 : dy0 + h_copy, dx0 : dx0 + w_copy, :3] = rgb_s[sy0 : sy0 + h_copy, sx0 : sx0 + w_copy]
        canvas[dy0 : dy0 + h_copy, dx0 : dx0 + w_copy, 3] = a_out[sy0 : sy0 + h_copy, sx0 : sx0 + w_copy]
        canvas[canvas[:, :, 3] == 0] = 0
        final_frames.append(canvas)

        fys, fxs = np.where(canvas[:, :, 3] >= 128)
        ey, ex = np.where(canvas[:, :, 3] > 0)
        clipped = bool(ey.min() == 0 or ex.min() == 0 or ex.max() == args.cell_w - 1 or ey.max() == args.cell_h - 1)
        metrics.append({
            "frame": slot,
            "w": int(fxs.max() - fxs.min() + 1),
            "h": int(fys.max() - fys.min() + 1),
            "foot_y": int(fys.max()),
            "flight_px": args.floor_y - 1 - int(fys.max()),
            "clipped": clipped,
        })

    if args.style == "pixel":
        palette = load_palette(args.palette_ref) if args.palette_ref else build_palette(final_frames, args.max_colors)
        final_frames = apply_palette(final_frames, palette)
        drifts = frame_color_drifts(final_frames, palette)
    else:
        # Quantize only internally to measure inter-frame color consistency without degrading HD cel-shading
        palette = build_palette(final_frames, max(args.max_colors, 16))
        drifts = frame_color_drifts(final_frames, palette)
    for m, d in zip(metrics, drifts):
        m["color_drift"] = round(d, 3)

    strip = np.concatenate(final_frames, axis=1)
    strip_path = args.out_dir / f"{args.name}_godot_strip.png"
    Image.fromarray(strip, "RGBA").save(strip_path)

    zoom = max(1, 512 // max(args.cell_w, args.cell_h))
    resample = Image.Resampling.NEAREST if args.style == "pixel" else Image.Resampling.LANCZOS

    # Animated preview GIF
    gif_frames = []
    for f in final_frames:
        bg = Image.new("RGB", (args.cell_w, args.cell_h), (48, 52, 54))
        ImageDraw.Draw(bg).rectangle([0, args.floor_y + 1, args.cell_w, args.cell_h], fill=(32, 35, 37))
        fg = Image.fromarray(f, "RGBA")
        bg.paste(fg, (0, 0), fg)
        gif_frames.append(bg.resize((args.cell_w * zoom, args.cell_h * zoom), resample))
    gif_frames[0].save(
        args.out_dir / "preview.gif",
        save_all=True,
        append_images=gif_frames[1:],
        duration=max(20, int(round(1000.0 / max(0.5, args.fps)))),
        loop=0,
    )

    # Onion-skin
    onion = np.full((args.cell_h, args.cell_w, 3), 235, dtype=np.float32)
    for f in final_frames:
        a = (f[:, :, 3:4] / 255.0) * 0.25
        onion = onion * (1 - a) + f[:, :, :3] * a
    onion_big = Image.fromarray(onion.clip(0, 255).astype(np.uint8), "RGB").resize((args.cell_w * zoom, args.cell_h * zoom), resample)
    ImageDraw.Draw(onion_big).line([(0, args.floor_y * zoom), (args.cell_w * zoom, args.floor_y * zoom)], fill=(220, 40, 40), width=2)
    onion_big.save(args.out_dir / "onion_skin.png")

    # Optional cross-animation comparison sheet
    if args.compare:
        panels = [Image.open(cp).convert("RGBA").crop((0, 0, args.cell_w, args.cell_h)) for cp in args.compare]
        panels.append(Image.fromarray(final_frames[0], "RGBA"))
        comp = Image.new("RGB", (args.cell_w * len(panels), args.cell_h), (48, 52, 54))
        ImageDraw.Draw(comp).rectangle([0, args.floor_y + 1, args.cell_w * len(panels), args.cell_h], fill=(32, 35, 37))
        for k, tile in enumerate(panels):
            comp.paste(tile, (k * args.cell_w, 0), tile)
        comp_zoom = max(1, 384 // max(args.cell_w, args.cell_h))
        comp.resize((args.cell_w * len(panels) * comp_zoom, args.cell_h * comp_zoom), resample).save(args.out_dir / "compare.png")

    # Executable Gate 4 checks
    all_alpha = np.unique(strip[:, :, 3])
    fg_colors = np.unique(strip[strip[:, :, 3] == 255][:, :3].reshape(-1, 3), axis=0)
    hs = [m["h"] for m in metrics]
    h_var = (max(hs) - min(hs)) / float(np.median(hs))

    max_drift = max(drifts)
    drift_limit = 0.25 if args.anchor == "boot_locked" else 0.35

    checks = {
        "exact_strip_dimensions": strip.shape[:2] == (args.cell_h, args.cell_w * n_frames),
        "no_edge_clipping": not any(m["clipped"] for m in metrics),
        "no_upscale": scale <= 1.0,
        "color_consistency": max_drift <= drift_limit,
    }
    if args.style == "pixel":
        checks["binary_alpha_only"] = set(all_alpha.tolist()).issubset({0, 255})
        checks["palette_within_limit"] = len(fg_colors) <= len(palette)
    elif is_green_bg:
        edge = strip[(strip[:, :, 3] > 0) & (strip[:, :, 3] < 255)][:, :3].astype(np.int16)
        max_spill = int((edge[:, 1] - np.maximum(edge[:, 0], edge[:, 2])).max()) if len(edge) else 0
        checks["no_chroma_edge_bleed"] = max_spill <= 15
    if args.anchor in {"grounded", "boot_locked"}:
        foot_drift = max(m["foot_y"] for m in metrics) - min(m["foot_y"] for m in metrics)
        checks["foot_drift_le_2px"] = foot_drift <= 2
        checks["height_var_le_12pct"] = h_var <= 0.12
    elif args.anchor == "preserve_flight":
        checks["grounded_frames_touch_floor"] = min(m["flight_px"] for m in metrics) <= 2
        checks["height_var_le_15pct"] = h_var <= 0.15
    elif args.anchor == "physics_jump" and grounded_slots:
        g_ys = [metrics[s - 1]["foot_y"] for s in grounded_slots]
        checks["grounded_poses_aligned"] = (max(g_ys) - min(g_ys)) <= 2

    color_str = f"{len(fg_colors)}/{len(palette)}" if args.style == "pixel" else f"{len(fg_colors)} (hd)"
    print("Gate 4 Frame Metrics:", metrics)
    print(f"Summary: style={args.style}, strip={strip.shape[1]}x{strip.shape[0]} (hframes={n_frames}), scale={scale:.2f}, colors={color_str}, height_var={h_var:.1%}, color_drift_max={max_drift:.3f}/{drift_limit:.2f}")
    print("Gate 4 Checks:", checks)
    if not all(checks.values()):
        print("GATE 4 FAILED:", [k for k, v in checks.items() if not v])
        sys.exit(1)
    print(f"PASS: Saved {strip_path} — all Gate 4 acceptance criteria met.")


if __name__ == "__main__":
    main()
