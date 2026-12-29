#!/usr/bin/env python3
"""Build crisp visual comparison boards (HTML -> PNG via okou presentation screenshot).

Modes:
  - contact:  Single-deck thumbnail grid (e.g. original uploaded slides)
  - explore:  Original representative slides vs. 3 custom visual tones side-by-side
  - compare:  Full-deck Before vs. After paired grid for QA and final delivery
"""

from __future__ import annotations

import argparse
import html
import json
import math
import os
from pathlib import Path


def esc(val: object) -> str:
    return html.escape(str(val or ""), quote=True)


def rel_src(path: Path, out_dir: Path) -> str:
    try:
        return os.path.relpath(path.resolve(), out_dir.resolve()).replace(os.sep, "/")
    except ValueError:
        return str(path.resolve())


def list_page_pngs(folder: Path) -> list[Path]:
    return sorted(
        [p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")]
    )


def build_contact_html(pages: list[Path], out_dir: Path, title: str, cols: int) -> tuple[str, int, int]:
    rows = max(1, math.ceil(len(pages) / cols))
    card_w = 460
    card_h = 285
    gap = 24
    pad = 48
    header_h = 88
    width = pad * 2 + cols * card_w + (cols - 1) * gap
    height = pad * 2 + header_h + rows * card_h + (rows - 1) * gap

    cards = []
    for idx, img in enumerate(pages, 1):
        cards.append(
            f'<div class="card">'
            f'<div class="frame"><img src="{esc(rel_src(img, out_dir))}" alt="Slide {idx}" /></div>'
            f'<div class="label">Slide {idx:02d}</div>'
            f'</div>'
        )

    doc = f"""<!doctype html>
<html><head><meta charset="utf-8" /><style>
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{ width: {width}px; height: {height}px; overflow: hidden; background: #121418; color: #F2F4F8; font-family: "Lato", "Noto Sans", "Noto Sans CJK SC", sans-serif; padding: {pad}px; }}
.hdr {{ height: {header_h - 16}px; display: flex; justify-content: space-between; align-items: flex-end; padding-bottom: 18px; border-bottom: 1px solid #2A2F3A; margin-bottom: 24px; }}
h1 {{ font-size: 32px; font-weight: 700; letter-spacing: -0.02em; }}
.meta {{ font-family: "Noto Sans Mono", monospace; font-size: 16px; color: #9AA3B5; }}
.grid {{ display: grid; grid-template-columns: repeat({cols}, {card_w}px); gap: {gap}px; }}
.card {{ display: flex; flex-direction: column; gap: 8px; }}
.frame {{ width: {card_w}px; height: {int(card_w * 9 / 16)}px; border-radius: 8px; overflow: hidden; border: 1px solid #2C3240; background: #1B1F27; }}
.frame img {{ width: 100%; height: 100%; object-fit: cover; display: block; }}
.label {{ font-family: "Noto Sans Mono", monospace; font-size: 14px; color: #A6B0C3; }}
</style></head>
<body>
  <div class="hdr"><h1>{esc(title)}</h1><div class="meta">{len(pages)} slides</div></div>
  <div class="grid">{"".join(cards)}</div>
</body></html>"""
    return doc, width, height


def build_explore_html(
    manifest: dict,
    manifest_dir: Path,
    out_dir: Path,
) -> tuple[str, int, int]:
    """manifest format:
    {
      "title": "...",
      "originals": [{"label": "Slide 1", "image": "..."}, ...],
      "directions": [
        {"id": "...", "name": "...", "tagline": "...", "swatches": ["#..", ...], "images": ["...", ...]}
      ]
    }
    """
    originals = manifest.get("originals", [])
    directions = manifest.get("directions", [])
    n_slides = max(1, len(originals), *(len(d.get("images", [])) for d in directions))
    n_rows = 1 + len(directions)

    label_col_w = 360
    thumb_w = 500
    thumb_h = int(thumb_w * 9 / 16)
    gap = 24
    pad = 48
    header_h = 96
    row_h = max(thumb_h + 24, 300)

    width = pad * 2 + label_col_w + gap + n_slides * thumb_w + (n_slides - 1) * gap
    height = pad * 2 + header_h + n_rows * row_h + (n_rows - 1) * gap

    def resolve_p(p_str: str) -> str:
        p = Path(p_str)
        if not p.is_absolute():
            p = (manifest_dir / p).resolve()
        return rel_src(p, out_dir)

    rows_html = []
    # Row 0: Originals
    orig_thumbs = []
    for i in range(n_slides):
        if i < len(originals):
            item = originals[i]
            orig_thumbs.append(
                f'<div class="thumb-wrap"><div class="frame orig"><img src="{esc(resolve_p(item["image"]))}" alt="" /></div>'
                f'<div class="sub">{esc(item.get("label", f"Slide {i+1}"))}</div></div>'
            )
        else:
            orig_thumbs.append('<div class="thumb-wrap"></div>')

    rows_html.append(
        f'<div class="row orig-row">'
        f'<div class="row-meta"><span class="pill orig-pill">BEFORE · ORIGINAL</span>'
        f'<div class="dir-name">Uploaded Slides</div>'
        f'<div class="dir-desc">Selected representative pages kept as content truth.</div></div>'
        f'<div class="thumbs">{"".join(orig_thumbs)}</div>'
        f'</div>'
    )

    # Direction rows
    for idx, d in enumerate(directions, 1):
        swatches = "".join(
            f'<span class="swatch" style="background:{esc(c)};"></span>'
            for c in d.get("swatches", [])[:5]
        )
        imgs = d.get("images", [])
        thumbs = []
        for i in range(n_slides):
            if i < len(imgs):
                thumbs.append(
                    f'<div class="thumb-wrap"><div class="frame"><img src="{esc(resolve_p(imgs[i]))}" alt="" /></div></div>'
                )
            else:
                thumbs.append('<div class="thumb-wrap"></div>')
        rows_html.append(
            f'<div class="row">'
            f'<div class="row-meta">'
            f'<span class="pill">DIRECTION {idx}</span>'
            f'<div class="dir-name">{esc(d.get("name", f"Direction {idx}"))}</div>'
            f'<div class="dir-desc">{esc(d.get("tagline") or d.get("rationale") or "")}</div>'
            f'<div class="swatches">{swatches}</div>'
            f'</div>'
            f'<div class="thumbs">{"".join(thumbs)}</div>'
            f'</div>'
        )

    doc = f"""<!doctype html>
<html><head><meta charset="utf-8" /><style>
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{ width: {width}px; height: {height}px; overflow: hidden; background: #0E1014; color: #F4F5F7; font-family: "Lato", "Noto Sans", "Noto Sans CJK SC", sans-serif; padding: {pad}px; }}
.hdr {{ height: {header_h - 18}px; display: flex; justify-content: space-between; align-items: flex-end; padding-bottom: 18px; border-bottom: 1px solid #262B36; margin-bottom: 24px; }}
h1 {{ font-size: 34px; font-weight: 700; letter-spacing: -0.02em; }}
.subtitle {{ font-size: 18px; color: #9BA3B5; }}
.rows {{ display: flex; flex-direction: column; gap: {gap}px; }}
.row {{ display: flex; gap: {gap}px; align-items: center; height: {row_h}px; padding: 14px 18px; border-radius: 14px; background: #161A22; border: 1px solid #252B38; }}
.orig-row {{ background: #13161C; border-style: dashed; border-color: #343B4A; }}
.row-meta {{ width: {label_col_w - 36}px; flex: none; display: flex; flex-direction: column; gap: 10px; }}
.pill {{ display: inline-block; align-self: flex-start; padding: 4px 10px; border-radius: 999px; font-family: "Noto Sans Mono", monospace; font-size: 13px; font-weight: 700; letter-spacing: 0.08em; background: #263147; color: #8AB4FF; }}
.orig-pill {{ background: #2A2D34; color: #B4BBC8; }}
.dir-name {{ font-size: 24px; font-weight: 700; line-height: 1.2; }}
.dir-desc {{ font-size: 16px; line-height: 1.45; color: #A6B0C3; }}
.swatches {{ display: flex; gap: 8px; margin-top: 6px; }}
.swatch {{ width: 26px; height: 26px; border-radius: 6px; border: 1px solid rgba(255,255,255,0.22); }}
.thumbs {{ display: flex; gap: {gap}px; flex: 1; }}
.thumb-wrap {{ width: {thumb_w}px; display: flex; flex-direction: column; gap: 6px; }}
.frame {{ width: {thumb_w}px; height: {thumb_h}px; border-radius: 8px; overflow: hidden; border: 1px solid #303746; background: #0B0D11; }}
.frame.orig {{ opacity: 0.92; }}
.frame img {{ width: 100%; height: 100%; object-fit: cover; display: block; }}
.sub {{ font-family: "Noto Sans Mono", monospace; font-size: 13px; color: #8E97AA; }}
</style></head>
<body>
  <div class="hdr">
    <h1>{esc(manifest.get("title", "Style Direction Comparison"))}</h1>
    <div class="subtitle">Same source content &amp; advanced expressions · 3 custom visual tones</div>
  </div>
  <div class="rows">{"".join(rows_html)}</div>
</body></html>"""
    return doc, width, height


def build_compare_html(
    before_pages: list[Path],
    after_pages: list[Path],
    out_dir: Path,
    title: str,
) -> tuple[str, int, int]:
    n = max(len(before_pages), len(after_pages))
    pair_cols = 2 if n >= 4 else 1
    rows = max(1, math.ceil(n / pair_cols))
    thumb_w = 430
    thumb_h = int(thumb_w * 9 / 16)
    pair_w = thumb_w * 2 + 16 + 28
    pair_h = thumb_h + 56
    gap = 24
    pad = 44
    header_h = 84

    width = pad * 2 + pair_cols * pair_w + (pair_cols - 1) * gap
    height = pad * 2 + header_h + rows * pair_h + (rows - 1) * gap

    pairs = []
    for i in range(n):
        b_img = f'<img src="{esc(rel_src(before_pages[i], out_dir))}" alt="" />' if i < len(before_pages) else '<span class="empty">—</span>'
        a_img = f'<img src="{esc(rel_src(after_pages[i], out_dir))}" alt="" />' if i < len(after_pages) else '<span class="empty">—</span>'
        pairs.append(
            f'<div class="pair">'
            f'<div class="pair-hdr"><span>Slide {i+1:02d}</span><span class="ba">BEFORE → AFTER</span></div>'
            f'<div class="pair-body">'
            f'<div class="frame">{b_img}</div>'
            f'<div class="frame after">{a_img}</div>'
            f'</div></div>'
        )

    doc = f"""<!doctype html>
<html><head><meta charset="utf-8" /><style>
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{ width: {width}px; height: {height}px; overflow: hidden; background: #101216; color: #F3F5F8; font-family: "Lato", "Noto Sans", "Noto Sans CJK SC", sans-serif; padding: {pad}px; }}
.hdr {{ height: {header_h - 16}px; display: flex; justify-content: space-between; align-items: flex-end; padding-bottom: 16px; border-bottom: 1px solid #282E3A; margin-bottom: 22px; }}
h1 {{ font-size: 30px; font-weight: 700; }}
.meta {{ font-family: "Noto Sans Mono", monospace; font-size: 15px; color: #9BA3B5; }}
.grid {{ display: grid; grid-template-columns: repeat({pair_cols}, {pair_w}px); gap: {gap}px; }}
.pair {{ background: #171B23; border: 1px solid #262C39; border-radius: 12px; padding: 12px 14px; display: flex; flex-direction: column; gap: 10px; }}
.pair-hdr {{ display: flex; justify-content: space-between; font-family: "Noto Sans Mono", monospace; font-size: 13px; color: #9BA3B5; }}
.ba {{ color: #8AB4FF; }}
.pair-body {{ display: flex; gap: 16px; }}
.frame {{ width: {thumb_w}px; height: {thumb_h}px; border-radius: 6px; overflow: hidden; border: 1px solid #2E3545; background: #0C0E12; display: flex; align-items: center; justify-content: center; }}
.frame.after {{ border-color: #4A6699; }}
.frame img {{ width: 100%; height: 100%; object-fit: cover; display: block; }}
.empty {{ color: #666; font-size: 20px; }}
</style></head>
<body>
  <div class="hdr"><h1>{esc(title)}</h1><div class="meta">Before ({len(before_pages)}) → After ({len(after_pages)})</div></div>
  <div class="grid">{"".join(pairs)}</div>
</body></html>"""
    return doc, width, height


def main() -> int:
    parser = argparse.ArgumentParser(description="Compose a visual board HTML ready for okou presentation screenshot.")
    sub = parser.add_subparsers(dest="mode", required=True)

    p_contact = sub.add_parser("contact", help="Build a single-deck thumbnail contact sheet")
    p_contact.add_argument("--dir", required=True, help="Directory of ordered page PNGs")
    p_contact.add_argument("--out", required=True, help="Output HTML path")
    p_contact.add_argument("--title", default="Uploaded Presentation Overview")
    p_contact.add_argument("--cols", type=int, default=4)

    p_explore = sub.add_parser("explore", help="Build Original vs. 3 Custom Tones comparison board")
    p_explore.add_argument("--manifest", required=True, help="Path to explore manifest JSON")
    p_explore.add_argument("--out", required=True, help="Output HTML path")

    p_compare = sub.add_parser("compare", help="Build full-deck Before vs. After paired grid")
    p_compare.add_argument("--before", required=True, help="Directory of original page PNGs")
    p_compare.add_argument("--after", required=True, help="Directory of redesigned page PNGs")
    p_compare.add_argument("--out", required=True, help="Output HTML path")
    p_compare.add_argument("--title", default="Before → After Redesign Comparison")

    args = parser.parse_args()
    out_path = Path(args.out).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    if args.mode == "contact":
        pages = list_page_pngs(Path(args.dir))
        doc, w, h = build_contact_html(pages, out_path.parent, args.title, max(1, args.cols))
    elif args.mode == "explore":
        m_path = Path(args.manifest).resolve()
        manifest = json.loads(m_path.read_text(encoding="utf-8"))
        doc, w, h = build_explore_html(manifest, m_path.parent, out_path.parent)
    else:
        b_pages = list_page_pngs(Path(args.before))
        a_pages = list_page_pngs(Path(args.after))
        doc, w, h = build_compare_html(b_pages, a_pages, out_path.parent, args.title)

    out_path.write_text(doc, encoding="utf-8")
    print(json.dumps({"html": str(out_path), "width": w, "height": h}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
