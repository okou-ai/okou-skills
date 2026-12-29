#!/usr/bin/env python3
"""Crop a high-resolution detail region from a source slide or image for spotlight-zoom.

Uses ffprobe/ffmpeg (available in standard sandboxes) with zero Python package
dependencies. Outputs exact source dimensions and clamped normalized coordinates
so the overview locator box aligns to the pixel with the zoomed crop.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path


def probe_dimensions(image_path: Path) -> tuple[int, int]:
    proc = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height",
            "-of",
            "json",
            str(image_path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    data = json.loads(proc.stdout)
    stream = data["streams"][0]
    return int(stream["width"]), int(stream["height"])


def parse_quad(raw: str) -> tuple[float, float, float, float]:
    parts = [float(p.strip()) for p in raw.split(",")]
    if len(parts) != 4:
        raise ValueError("Expected 4 comma-separated numbers: x,y,w,h")
    return parts[0], parts[1], parts[2], parts[3]


def crop_image(
    src: Path,
    out: Path,
    region: tuple[float, float, float, float] | None = None,
    px: tuple[float, float, float, float] | None = None,
) -> dict:
    if (region is None) == (px is None):
        raise ValueError("Provide exactly one of region (normalized) or px (pixels)")

    src_w, src_h = probe_dimensions(src)
    if src_w <= 0 or src_h <= 0:
        raise ValueError(f"Invalid image dimensions for {src}")

    if region is not None:
        rx, ry, rw, rh = region
        x = max(0, min(src_w - 2, int(round(rx * src_w))))
        y = max(0, min(src_h - 2, int(round(ry * src_h))))
        w = max(2, min(src_w - x, int(round(rw * src_w))))
        h = max(2, min(src_h - y, int(round(rh * src_h))))
    else:
        px_x, px_y, px_w, px_h = px  # type: ignore[misc]
        x = max(0, min(src_w - 2, int(round(px_x))))
        y = max(0, min(src_h - 2, int(round(px_y))))
        w = max(2, min(src_w - x, int(round(px_w))))
        h = max(2, min(src_h - y, int(round(px_h))))

    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            str(src),
            "-vf",
            f"crop={w}:{h}:{x}:{y}",
            "-frames:v",
            "1",
            str(out),
        ],
        check=True,
    )

    return {
        "sourceImage": str(src),
        "cropImage": str(out),
        "sourceWidth": src_w,
        "sourceHeight": src_h,
        "sourceAspect": round(src_w / src_h, 4),
        "cropWidth": w,
        "cropHeight": h,
        "cropAspect": round(w / h, 4),
        "region": {
            "x": round(x / src_w, 4),
            "y": round(y / src_h, 4),
            "w": round(w / src_w, 4),
            "h": round(h / src_h, 4),
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Crop a detail region from an image for spotlight-zoom slides.")
    parser.add_argument("input", help="Path to source image (PNG/JPEG/WebP)")
    parser.add_argument("--out", required=True, help="Output cropped image path")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--region", help="Normalized x,y,w,h in 0..1 (e.g. 0.52,0.18,0.40,0.45)")
    group.add_argument("--px", help="Pixel x,y,w,h (e.g. 820,160,640,400)")
    args = parser.parse_args()

    src = Path(args.input)
    if not src.exists():
        raise SystemExit(f"Source image not found: {src}")

    meta = crop_image(
        src=src,
        out=Path(args.out),
        region=parse_quad(args.region) if args.region else None,
        px=parse_quad(args.px) if args.px else None,
    )
    print(json.dumps(meta, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
