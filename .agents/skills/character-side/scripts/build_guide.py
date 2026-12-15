# /// script
# requires-python = ">=3.10"
# dependencies = ["pillow>=10", "numpy>=1.26", "opencv-python-headless>=4.9", "mediapipe>=0.10.14"]
# ///
"""Gates 1 & 2: Extract keyframes, align by animation mode, and build a color-coded MediaPipe body-part guide grid."""
import argparse
import urllib.request
from pathlib import Path
import cv2
import mediapipe as mp
import numpy as np
from PIL import Image, ImageDraw

MODEL_URL = "https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_heavy/float16/latest/pose_landmarker_heavy.task"
VIDEO_EXTS = {".mp4", ".mov", ".avi", ".mkv", ".webm"}
STATIC_EXTS = {".png", ".jpg", ".jpeg", ".webp"}


def ensure_model(model_arg: Path | None) -> Path:
    if model_arg and model_arg.exists():
        return model_arg
    for candidate in [
        Path("models/pose_landmarker_heavy.task"),
        Path.home() / ".cache/sprite-machine/pose_landmarker_heavy.task",
        Path.home() / ".cache/spritesheet-rotoscope/pose_landmarker_heavy.task",
    ]:
        if candidate.exists():
            return candidate
    target = model_arg or (Path.home() / ".cache/sprite-machine/pose_landmarker_heavy.task")
    target.parent.mkdir(parents=True, exist_ok=True)
    print(f"Downloading MediaPipe heavy pose model to {target} ...")
    urllib.request.urlretrieve(MODEL_URL, target)
    return target


def detect_bg(rgb: np.ndarray) -> str:
    h, w = rgb.shape[:2]
    m = max(4, min(h, w) // 20)
    corners = np.concatenate([
        rgb[:m, :m].reshape(-1, 3),
        rgb[:m, w - m :].reshape(-1, 3),
        rgb[h - m :, :m].reshape(-1, 3),
        rgb[h - m :, w - m :].reshape(-1, 3),
    ])
    med = np.median(corners, axis=0)
    if med[1] > med[0] + 35 and med[1] > med[2] + 35:
        return "green"
    return "white"


def remove_bg(rgba: np.ndarray, bg_mode: str, white_tol: int = 20) -> np.ndarray:
    rgb = rgba[:, :, :3].copy()
    mode = detect_bg(rgb) if bg_mode == "auto" else bg_mode
    if mode == "green":
        hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
        r, g, b = rgb[:, :, 0].astype(np.int16), rgb[:, :, 1].astype(np.int16), rgb[:, :, 2].astype(np.int16)
        is_bg = ((hsv[:, :, 0] >= 35) & (hsv[:, :, 0] <= 88) & (hsv[:, :, 1] > 50) & (hsv[:, :, 2] > 35)) | (
            (g > r + 25) & (g > b + 25)
        )
        fg = (~is_bg).astype(np.uint8) * 255
    else:
        # Fixed-range flood-fill from corners so light clothing/shoes inside silhouette stay intact
        h, w = rgb.shape[:2]
        mask = np.zeros((h + 2, w + 2), np.uint8)
        flags = 4 | cv2.FLOODFILL_MASK_ONLY | cv2.FLOODFILL_FIXED_RANGE | (255 << 8)
        for sx, sy in [(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)]:
            if mask[sy + 1, sx + 1] == 0:
                cv2.floodFill(rgb, mask, (sx, sy), (0, 0, 0), (white_tol,) * 3, (white_tol,) * 3, flags)
        fg = (mask[1:-1, 1:-1] == 0).astype(np.uint8) * 255

    # Keep only significant components (>= 2% of largest) to drop watermarks and corner specks
    n, labels, stats, _ = cv2.connectedComponentsWithStats(fg, connectivity=8)
    assert n > 1, "Empty foreground after background removal"
    max_area = int(stats[1:, cv2.CC_STAT_AREA].max())
    clean = np.zeros_like(fg)
    for lbl in range(1, n):
        if stats[lbl, cv2.CC_STAT_AREA] >= max(50, int(max_area * 0.02)):
            clean[labels == lbl] = 255
    clean = cv2.morphologyEx(clean, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    return np.dstack([rgb, clean])


def load_static_poses(path: Path, selected_1based: list[int]) -> list[np.ndarray]:
    rgb = np.array(Image.open(path).convert("RGB"))
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    fg = (gray < 242).astype(np.uint8) * 255
    n, labels, stats, _ = cv2.connectedComponentsWithStats(fg, connectivity=8)
    comps = []
    for lbl in range(1, n):
        if stats[lbl, cv2.CC_STAT_AREA] > 500:
            comps.append((
                int(stats[lbl, cv2.CC_STAT_LEFT]),
                int(stats[lbl, cv2.CC_STAT_TOP]),
                int(stats[lbl, cv2.CC_STAT_WIDTH]),
                int(stats[lbl, cv2.CC_STAT_HEIGHT]),
                lbl,
            ))
    comps.sort(key=lambda c: c[0])
    out = []
    for idx in selected_1based:
        x, y, w, h, lbl = comps[idx - 1]
        crop_rgb = rgb[y : y + h, x : x + w].copy()
        cmask = (labels[y : y + h, x : x + w] == lbl).astype(np.uint8) * 255
        contours, _ = cv2.findContours(cmask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        filled = np.zeros_like(cmask)
        cv2.drawContours(filled, contours, -1, 255, thickness=cv2.FILLED)
        other = (labels[y : y + h, x : x + w] != 0) & (labels[y : y + h, x : x + w] != lbl)
        filled[other] = 0
        out.append(np.dstack([crop_rgb, filled]))
    return out


def load_sequence(path: Path, bg_mode: str, frames_1based: list[int] | None, times_s: list[float] | None) -> tuple[list[np.ndarray], list[int], float]:
    ext = path.suffix.lower()
    all_rgba = []
    fps = 12.0
    if ext == ".gif":
        im = Image.open(path)
        n = getattr(im, "n_frames", 1)
        durs = []
        for i in range(n):
            im.seek(i)
            durs.append(im.info.get("duration", 100))
            all_rgba.append(remove_bg(np.array(im.convert("RGBA")), bg_mode))
        fps = 1000.0 / max(1.0, float(np.median(durs)))
        sel = [i - 1 for i in frames_1based] if frames_1based else list(range(n))
        return all_rgba, sel, fps

    cap = cv2.VideoCapture(str(path))
    assert cap.isOpened(), f"Could not open video: {path}"
    fps = cap.get(cv2.CAP_PROP_FPS) or 24.0
    if times_s:
        indices = [int(round(t * fps)) for t in times_s]
        for fidx in indices:
            cap.set(cv2.CAP_PROP_POS_FRAMES, fidx)
            ok, bgr = cap.read()
            assert ok, f"Failed reading frame {fidx}"
            rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
            all_rgba.append(remove_bg(np.dstack([rgb, np.full(rgb.shape[:2], 255, np.uint8)]), bg_mode))
        cap.release()
        return all_rgba, list(range(len(all_rgba))), fps

    while True:
        ok, bgr = cap.read()
        if not ok:
            break
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        all_rgba.append(remove_bg(np.dstack([rgb, np.full(rgb.shape[:2], 255, np.uint8)]), bg_mode))
    cap.release()
    sel = [i - 1 for i in frames_1based] if frames_1based else list(range(len(all_rgba)))
    return all_rgba, sel, fps


def detect_poses_video(clean_all: list[np.ndarray], fps: float, model_path: Path) -> list[tuple[list | None, float]]:
    """2-pass VIDEO tracking across the sequence (pass 1 warms up tracker for motion-blurred frames)."""
    opts = mp.tasks.vision.PoseLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(model_path)),
        running_mode=mp.tasks.vision.RunningMode.VIDEO,
        num_poses=1,
        min_pose_detection_confidence=0.25,
        min_pose_presence_confidence=0.25,
        min_tracking_confidence=0.25,
    )
    landmarker = mp.tasks.vision.PoseLandmarker.create_from_options(opts)
    step_ms = max(1, int(round(1000.0 / max(1.0, fps))))
    out = [None] * len(clean_all)
    ts = 0
    for loop in range(2):
        for i, f in enumerate(clean_all):
            rgb = (f[:, :, :3] * (f[:, :, 3:4] / 255.0) + 255.0 * (1 - f[:, :, 3:4] / 255.0)).astype(np.uint8)
            res = landmarker.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), ts)
            ts += step_ms
            if loop == 1:
                lm = res.pose_landmarks[0] if res.pose_landmarks else None
                out[i] = (lm, round(float(np.mean([p.visibility for p in lm])), 3) if lm else 0.0)
    landmarker.close()
    return out


def detect_poses_image(frames: list[np.ndarray], model_path: Path) -> list[tuple[list | None, float, int]]:
    opts = mp.tasks.vision.PoseLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(model_path)),
        running_mode=mp.tasks.vision.RunningMode.IMAGE,
        num_poses=1,
        min_pose_detection_confidence=0.2,
        min_pose_presence_confidence=0.2,
    )
    landmarker = mp.tasks.vision.PoseLandmarker.create_from_options(opts)
    out = []
    for f in frames:
        h, w = f.shape[:2]
        # Normalize probe to ~260px max dim with INTER_AREA so thin line-art stays crisp for MediaPipe's 256px detector
        s = min(1.0, 260.0 / float(max(h, w)))
        rw, rh = max(1, int(round(w * s))), max(1, int(round(h * s)))
        small = cv2.resize(f, (rw, rh), interpolation=cv2.INTER_AREA) if s < 1.0 else f
        pad_s = 60
        probe = np.full((rh + pad_s * 2, rw + pad_s * 2, 3), 255, dtype=np.uint8)
        a = small[:, :, 3:4] / 255.0
        probe[pad_s : pad_s + rh, pad_s : pad_s + rw] = (small[:, :, :3] * a + 255.0 * (1 - a)).astype(np.uint8)
        res = landmarker.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=probe))
        lm = res.pose_landmarks[0] if res.pose_landmarks else None
        score = round(float(np.mean([p.visibility for p in lm])), 3) if lm else 0.0
        # Equivalent padding in original frame pixels
        out.append((lm, score, pad_s / s))
    landmarker.close()
    return out


def render_skeleton(guide: np.ndarray, pt_fn, facing: str) -> list[tuple[int, int]]:
    right_near = facing == "right"
    near_arm = [(12, 14), (14, 16)] if right_near else [(11, 13), (13, 15)]
    far_arm = [(11, 13), (13, 15)] if right_near else [(12, 14), (14, 16)]
    near_leg = [(24, 26), (26, 28), (28, 32)] if right_near else [(23, 25), (25, 27), (27, 31)]
    far_leg = [(23, 25), (25, 27), (27, 31)] if right_near else [(24, 26), (26, 28), (28, 32)]

    def limb(pairs, color, thick):
        for u, v in pairs:
            cv2.line(guide, pt_fn(u), pt_fn(v), color, thick, cv2.LINE_AA)

    limb(far_leg, (110, 40, 150), 15)   # dark purple = far leg
    limb(far_arm, (30, 64, 175), 11)    # dark navy = far arm
    torso = np.array([pt_fn(11), pt_fn(12), pt_fn(24), pt_fn(23)], dtype=np.int32)
    cv2.fillConvexPoly(guide, torso, (6, 182, 212))  # cyan = torso
    cv2.line(guide, pt_fn(12 if right_near else 11), pt_fn(24 if right_near else 23), (6, 182, 212), 20, cv2.LINE_AA)
    ear = pt_fn(8 if right_near else 7)
    nose = pt_fn(0)
    cv2.circle(guide, ((nose[0] + ear[0]) // 2, (nose[1] + ear[1]) // 2), 16, (234, 179, 8), -1, cv2.LINE_AA)  # yellow = head
    limb(near_leg, (239, 68, 68), 15)   # bright red = near leg
    limb(near_arm, (34, 197, 94), 12)   # bright green = near arm
    return [pt_fn(i) for i in [0, 11, 12, 13, 14, 15, 16, 23, 24, 25, 26, 27, 28, 31, 32]]


def pack_grid(cells: list[np.ndarray], cols: int, rows: int, cell_w: int, cell_h: int, floor_y: int) -> Image.Image:
    grid = Image.new("RGB", (cell_w * cols, cell_h * rows), (255, 255, 255))
    for i, cell in enumerate(cells[: cols * rows]):
        r, c = divmod(i, cols)
        if cell.shape[2] == 4:
            bg = Image.new("RGB", (cell_w, cell_h), (255, 255, 255))
            fg = Image.fromarray(cell, "RGBA")
            bg.paste(fg, (0, 0), fg)
            tile = bg
        else:
            tile = Image.fromarray(cell, "RGB")
        grid.paste(tile, (c * cell_w, r * cell_h))
    draw = ImageDraw.Draw(grid)
    for c in range(1, cols):
        draw.line([(c * cell_w, 0), (c * cell_w, cell_h * rows)], fill=(210, 210, 210), width=2)
    for r in range(1, rows):
        draw.line([(0, r * cell_h), (cell_w * cols, r * cell_h)], fill=(210, 210, 210), width=2)
    for r in range(rows):
        y = r * cell_h + floor_y
        draw.line([(0, y), (cell_w * cols, y)], fill=(235, 200, 200), width=1)
    return grid


def parse_csv_ints(val: str | None) -> list[int] | None:
    return [int(x.strip()) for x in val.split(",") if x.strip()] if val else None


def parse_csv_floats(val: str | None) -> list[float] | None:
    return [float(x.strip()) for x in val.split(",") if x.strip()] if val else None


def main() -> None:
    p = argparse.ArgumentParser(description="Gates 1 & 2: build aligned body-part rotoscope guide grid")
    p.add_argument("--input", required=True, type=Path)
    p.add_argument("--out-dir", required=True, type=Path)
    p.add_argument("--cols", type=int, default=4)
    p.add_argument("--rows", type=int, default=2)
    p.add_argument("--cell-w", type=int, default=320)
    p.add_argument("--cell-h", type=int, default=320)
    p.add_argument("--target-h", type=int, default=256)
    p.add_argument("--floor-y", type=int, default=296)
    p.add_argument("--frames", help="1-based comma-separated frame or pose indices, e.g. 1,3,5,7,9,11,13,15")
    p.add_argument("--times", help="Comma-separated timestamps in seconds for video inputs, e.g. 2.0,2.67,3.33")
    p.add_argument("--bg", choices=["auto", "white", "green"], default="auto")
    p.add_argument("--anchor", choices=["grounded", "preserve_flight", "physics_jump", "boot_locked"], default="grounded")
    p.add_argument("--grounded-slots", help="1-based output slot indices anchored to floor in physics_jump mode, e.g. 1,7,8")
    p.add_argument("--upright-slot", type=int, help="1-based output slot used as upright height reference")
    p.add_argument("--facing", choices=["right", "left"], default="right")
    p.add_argument("--model", type=Path, help="Path to pose_landmarker_heavy.task (auto-downloaded if absent)")
    args = p.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    model_path = ensure_model(args.model)
    n_expected = args.cols * args.rows
    ext = args.input.suffix.lower()
    frames_idx = parse_csv_ints(args.frames)
    times_s = parse_csv_floats(args.times)
    grounded_slots = set(parse_csv_ints(args.grounded_slots) or [])

    if ext in STATIC_EXTS:
        assert frames_idx, "--frames is required for static multi-pose sheets"
        sel_frames = load_static_poses(args.input, frames_idx)
        img_poses = detect_poses_image(sel_frames, model_path)
        poses = [(lm, sc) for lm, sc, _ in img_poses]
        pads = [pd for _, _, pd in img_poses]
    else:
        all_rgba, sel_idx, fps = load_sequence(args.input, args.bg, frames_idx, times_s)
        if len(all_rgba) > len(sel_idx) and not times_s:
            # Continuous sequence -> 2-pass VIDEO tracking across full clip
            all_poses = detect_poses_video(all_rgba, fps, model_path)
            sel_frames = [all_rgba[i] for i in sel_idx]
            poses = [all_poses[i] for i in sel_idx]
            pads = [0] * len(sel_frames)
        else:
            sel_frames = [all_rgba[i] for i in sel_idx]
            img_poses = detect_poses_image(sel_frames, model_path)
            poses = [(lm, sc) for lm, sc, _ in img_poses]
            pads = [pd for _, _, pd in img_poses]

    assert len(sel_frames) == n_expected, f"Expected {n_expected} frames for {args.cols}x{args.rows}, got {len(sel_frames)}"

    bboxes = []
    for f in sel_frames:
        ys, xs = np.where(f[:, :, 3] > 128)
        assert len(ys) > 0, "Empty frame after background removal"
        bboxes.append((int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())))

    heights = [b[3] - b[1] + 1 for b in bboxes]
    ref_h = float(heights[args.upright_slot - 1]) if args.upright_slot else float(np.median(heights))
    scale = args.target_h / ref_h
    global_floor_raw = max(b[3] for b in bboxes)

    # Precompute anchor helpers
    hip_xs_raw, hip_ys_raw, foot_xs_raw = [], [], []
    for f, (lm, _), pad, (x0, y0, x1, y1) in zip(sel_frames, poses, pads, bboxes):
        h_raw, w_raw = f.shape[:2]
        pw, ph = w_raw + pad * 2, h_raw + pad * 2
        if lm is not None:
            hip_xs_raw.append((lm[23].x + lm[24].x) * 0.5 * pw - pad)
            hip_ys_raw.append((lm[23].y + lm[24].y) * 0.5 * ph - pad)
        else:
            hip_xs_raw.append((x0 + x1) * 0.5)
            hip_ys_raw.append((y0 + y1) * 0.5)
        ys, xs = np.where((f[:, :, 3] > 128) & (np.arange(h_raw)[:, None] >= y1 - 15))
        foot_xs_raw.append(float(xs.mean()) if len(xs) else (x0 + x1) * 0.5)

    global_foot_x_raw = float(np.median(foot_xs_raw))
    left_exts = [(hx - b[0]) * scale for hx, b in zip(hip_xs_raw, bboxes)]
    right_exts = [(b[2] - hx) * scale for hx, b in zip(hip_xs_raw, bboxes)]
    balanced_hip_x = (args.cell_w - (max(left_exts) + max(right_exts))) * 0.5 + max(left_exts)

    aligned, guides, metrics, scores, covs = [], [], [], [], []
    for slot, (f, (lm, sc), pad, (x0, y0, x1, y1), hx, hy) in enumerate(zip(sel_frames, poses, pads, bboxes, hip_xs_raw, hip_ys_raw), 1):
        h_raw, w_raw = f.shape[:2]
        pw, ph = w_raw + pad * 2, h_raw + pad * 2
        crop = f[y0 : y1 + 1, x0 : x1 + 1]
        nw = max(1, int(round(crop.shape[1] * scale)))
        nh = max(1, int(round(crop.shape[0] * scale)))
        resized = cv2.resize(crop, (nw, nh), interpolation=cv2.INTER_AREA)

        if args.anchor == "boot_locked":
            paste_x = int(round(args.cell_w * 0.5 - (global_foot_x_raw - x0) * scale))
            paste_y = int(round(args.floor_y - (global_floor_raw - y1) * scale - nh))
        elif args.anchor == "preserve_flight":
            paste_x = int(round(balanced_hip_x - (hx - x0) * scale))
            paste_y = int(round(args.floor_y - (global_floor_raw - y1) * scale - nh))
        elif args.anchor == "physics_jump":
            paste_x = max(8, min(args.cell_w - nw - 8, int(round(args.cell_w * 0.5 - (hx - x0) * scale))))
            if slot in grounded_slots:
                paste_y = args.floor_y - nh
            else:
                paste_y = max(10, min(args.floor_y - nh, int(round(args.cell_h * 0.51 - (hy - y0) * scale))))
        else:  # grounded
            paste_x = int(round(balanced_hip_x - (hx - x0) * scale))
            paste_y = args.floor_y - nh

        canvas = np.zeros((args.cell_h, args.cell_w, 4), dtype=np.uint8)
        sx0, sy0 = max(0, -paste_x), max(0, -paste_y)
        dx0, dy0 = max(0, paste_x), max(0, paste_y)
        cw = min(nw - sx0, args.cell_w - dx0)
        ch = min(nh - sy0, args.cell_h - dy0)
        canvas[dy0 : dy0 + ch, dx0 : dx0 + cw] = resized[sy0 : sy0 + ch, sx0 : sx0 + cw]
        aligned.append(canvas)

        guide = np.full((args.cell_h, args.cell_w, 3), 255, dtype=np.uint8)
        guide[canvas[:, :, 3] > 128] = (205, 205, 205)
        scores.append(sc)

        fys, fxs = np.where(canvas[:, :, 3] > 128)
        sil_w = int(fxs.max() - fxs.min() + 1)
        sil_h = int(fys.max() - fys.min() + 1)

        if lm is not None:
            def pt_fn(i: int) -> tuple[int, int]:
                px = (lm[i].x * pw - pad - x0) * scale + paste_x
                py = (lm[i].y * ph - pad - y0) * scale + paste_y
                return (int(round(px)), int(round(py)))

            pts = render_skeleton(guide, pt_fn, args.facing)
            skel_w = max(q[0] for q in pts) - min(q[0] for q in pts)
            skel_h = max(q[1] for q in pts) - min(q[1] for q in pts)
            covs.append(round(max(skel_w / max(1, sil_w), skel_h / max(1, sil_h)), 2))
        else:
            covs.append(0.0)

        guides.append(guide)
        clipped = bool(fys.min() == 0 or fxs.min() == 0 or fxs.max() == args.cell_w - 1 or fys.max() == args.cell_h - 1)
        metrics.append({"slot": slot, "w": sil_w, "h": sil_h, "foot_y": int(fys.max()), "clipped": clipped})

    tag = f"{args.cols}x{args.rows}"
    pack_grid(aligned, args.cols, args.rows, args.cell_w, args.cell_h, args.floor_y).save(args.out_dir / f"guide_raw_{tag}.png")
    guide_path = args.out_dir / f"guide_bodyparts_{tag}.png"
    pack_grid(guides, args.cols, args.rows, args.cell_w, args.cell_h, args.floor_y).save(guide_path)

    print("Gate 1 Metrics:", metrics)
    print("Gate 2 Pose Scores:", scores)
    print("Gate 2 Skeleton Coverage:", covs)
    print("Saved guide:", guide_path)
    assert not any(m["clipped"] for m in metrics), "GATE 1 FAILED: edge clipping detected — reduce --target-h or widen --cell-w."
    assert min(scores) >= 0.5, f"GATE 2 FAILED: low pose confidence {scores}"
    assert min(covs) >= 0.72, f"GATE 2 FAILED: skeleton missed limbs (coverage {covs})"
    print("PASS: Gate 1 & Gate 2 checks passed.")


if __name__ == "__main__":
    main()
