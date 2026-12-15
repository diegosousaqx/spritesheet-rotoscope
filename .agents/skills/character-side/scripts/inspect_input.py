# /// script
# requires-python = ">=3.10"
# dependencies = ["pillow>=10", "numpy>=1.26", "opencv-python-headless>=4.9"]
# ///
"""Gate 0: Inspect a GIF, MP4/video, or static multi-pose sheet and generate a numbered contact sheet."""
import argparse
import json
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageDraw

VIDEO_EXTS = {".mp4", ".mov", ".avi", ".mkv", ".webm"}
STATIC_EXTS = {".png", ".jpg", ".jpeg", ".webp"}


def detect_bg_type(rgb: np.ndarray) -> str:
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
    if med.min() > 230:
        return "white"
    return "complex"


def make_contact_sheet(frames: list[tuple[str, np.ndarray]], out_path: Path, max_cols: int = 8) -> None:
    n = len(frames)
    cols = min(max_cols, max(1, n))
    rows = (n + cols - 1) // cols
    tw, th = 180, 135
    grid = Image.new("RGB", (tw * cols, th * rows), (24, 24, 24))
    draw = ImageDraw.Draw(grid)
    for i, (label, rgb) in enumerate(frames):
        im = Image.fromarray(rgb)
        im.thumbnail((tw, th), Image.Resampling.LANCZOS)
        r, c = divmod(i, cols)
        ox = c * tw + (tw - im.width) // 2
        oy = r * th + (th - im.height) // 2
        grid.paste(im, (ox, oy))
        draw.rectangle([c * tw, r * th, c * tw + 58, r * th + 18], fill=(0, 0, 0))
        draw.text((c * tw + 4, r * th + 3), label, fill=(255, 230, 0))
    grid.save(out_path)


def inspect_gif(path: Path, out_dir: Path) -> dict:
    im = Image.open(path)
    n = getattr(im, "n_frames", 1)
    durations, frames = [], []
    for i in range(n):
        im.seek(i)
        durations.append(im.info.get("duration", 100))
        frames.append((f"#{i + 1:02d}", np.array(im.convert("RGB"))))
    fps = round(1000.0 / max(1.0, float(np.median(durations))), 2)
    bg = detect_bg_type(frames[0][1])
    sheet_path = out_dir / "gate0_contact_sheet.png"
    make_contact_sheet(frames, sheet_path)
    return {
        "kind": "gif",
        "size": list(im.size),
        "frames": n,
        "fps": fps,
        "bg_hint": bg,
        "contact_sheet": str(sheet_path),
    }


def inspect_video(path: Path, out_dir: Path, sample_fps: float) -> dict:
    cap = cv2.VideoCapture(str(path))
    assert cap.isOpened(), f"Failed to open video: {path}"
    fps = cap.get(cv2.CAP_PROP_FPS) or 24.0
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    duration = round(total / max(1.0, fps), 2)

    step = max(1, int(round(fps / sample_fps)))
    samples, motion = [], []
    idx = 0
    while len(samples) < 40:
        cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ok, bgr = cap.read()
        if not ok:
            break
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        t = idx / fps
        samples.append((f"{t:.2f}s", rgb))
        motion.append({"t": round(t, 2), "frame": idx + 1})
        idx += step
    cap.release()
    assert samples, "No readable frames in video"

    bg = detect_bg_type(samples[0][1])
    # Measure simple top_y wave for stationary/idle loop detection when bg is white or green
    if bg in {"white", "green"}:
        for (label, rgb), m in zip(samples, motion):
            if bg == "green":
                hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
                fg = ~((hsv[:, :, 0] >= 35) & (hsv[:, :, 0] <= 88) & (hsv[:, :, 1] > 50) & (hsv[:, :, 2] > 35))
            else:
                fg = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY) < 238
            ys, xs = np.where(fg)
            if len(ys):
                m["top_y"] = int(ys.min())
                m["mid_x"] = round(float(xs.mean()), 1)

    sheet_path = out_dir / "gate0_contact_sheet.png"
    make_contact_sheet(samples, sheet_path)
    return {
        "kind": "video",
        "size": [w, h],
        "frames": total,
        "fps": round(fps, 2),
        "duration_s": duration,
        "bg_hint": bg,
        "contact_sheet": str(sheet_path),
        "samples": motion,
    }


def inspect_static_sheet(path: Path, out_dir: Path) -> dict:
    rgb = np.array(Image.open(path).convert("RGB"))
    bg = detect_bg_type(rgb)
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    fg = (gray < 242).astype(np.uint8) * 255
    n, _, stats, _ = cv2.connectedComponentsWithStats(fg, connectivity=8)
    comps = []
    for lbl in range(1, n):
        if stats[lbl, cv2.CC_STAT_AREA] > 500:
            x, y, w, h = (
                int(stats[lbl, cv2.CC_STAT_LEFT]),
                int(stats[lbl, cv2.CC_STAT_TOP]),
                int(stats[lbl, cv2.CC_STAT_WIDTH]),
                int(stats[lbl, cv2.CC_STAT_HEIGHT]),
            )
            comps.append({"x": x, "y": y, "w": w, "h": h, "area": int(stats[lbl, cv2.CC_STAT_AREA])})
    comps.sort(key=lambda c: c["x"])

    vis = Image.fromarray(rgb.copy())
    draw = ImageDraw.Draw(vis)
    for i, c in enumerate(comps, 1):
        draw.rectangle([c["x"], c["y"], c["x"] + c["w"], c["y"] + c["h"]], outline=(220, 40, 40), width=3)
        draw.rectangle([c["x"], max(0, c["y"] - 24), c["x"] + 40, c["y"]], fill=(220, 40, 40))
        draw.text((c["x"] + 4, max(0, c["y"] - 20)), f"#{i}", fill=(255, 255, 255))
    sheet_path = out_dir / "gate0_poses_detected.png"
    vis.thumbnail((2000, 1200), Image.Resampling.LANCZOS)
    vis.save(sheet_path)
    return {
        "kind": "static_sheet",
        "size": [rgb.shape[1], rgb.shape[0]],
        "poses_detected": len(comps),
        "bg_hint": bg,
        "poses": comps,
        "contact_sheet": str(sheet_path),
    }


def main() -> None:
    p = argparse.ArgumentParser(description="Gate 0: inspect rotoscope source input")
    p.add_argument("--input", required=True, type=Path)
    p.add_argument("--out-dir", required=True, type=Path)
    p.add_argument("--sample-fps", type=float, default=4.0, help="Preview sampling rate for videos")
    args = p.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    ext = args.input.suffix.lower()
    if ext == ".gif":
        report = inspect_gif(args.input, args.out_dir)
    elif ext in VIDEO_EXTS:
        report = inspect_video(args.input, args.out_dir, args.sample_fps)
    elif ext in STATIC_EXTS:
        report = inspect_static_sheet(args.input, args.out_dir)
    else:
        raise SystemExit(f"Unsupported input format: {ext}")

    print(json.dumps(report, indent=2))
    if report["bg_hint"] == "complex":
        print("WARNING: Complex non-studio background detected; manual keying or segmentation review required.")


if __name__ == "__main__":
    main()
