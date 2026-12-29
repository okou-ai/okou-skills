#!/usr/bin/env python3
"""Pre-conversion PPTX-safety and design guardrail linter for authored HTML decks.

Checks an HTML presentation before `okou presentation convert`:
  - Detects `.slide` elements and verifies 1600x900 canvas rule
  - Verifies every local <img src="..."> exists on disk
  - Flags CSS features that degrade or fail in PowerPoint conversion
    (backdrop-filter, conic-gradient, mix-blend-mode, filter: blur, container opacity)
  - Checks WCAG contrast on declared :root color variables (--bg, --ink, --muted, --accent, --anchor-bg, --anchor-ink)

Pure Python standard library (3.10+).
"""

from __future__ import annotations

import argparse
import json
import re
from html.parser import HTMLParser
from pathlib import Path


def _hex_to_rgb(color: str) -> tuple[int, int, int] | None:
    s = color.strip().lstrip("#")
    if len(s) == 3 and re.fullmatch(r"[0-9a-fA-F]{3}", s):
        s = "".join(c * 2 for c in s)
    if len(s) == 6 and re.fullmatch(r"[0-9a-fA-F]{6}", s):
        return int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)
    return None


def _rel_luminance(rgb: tuple[int, int, int]) -> float:
    def chan(v: int) -> float:
        x = v / 255.0
        return x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4

    r, g, b = rgb
    return 0.2126 * chan(r) + 0.7152 * chan(g) + 0.0722 * chan(b)


def contrast_ratio(c1: str, c2: str) -> float | None:
    rgb1, rgb2 = _hex_to_rgb(c1), _hex_to_rgb(c2)
    if not rgb1 or not rgb2:
        return None
    l1, l2 = _rel_luminance(rgb1), _rel_luminance(rgb2)
    return round((max(l1, l2) + 0.05) / (min(l1, l2) + 0.05), 2)


class _DeckParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.slides = 0
        self.images: list[str] = []
        self.styles: list[str] = []
        self.inline_styles: list[tuple[str, str]] = []
        self.text_chunks: list[str] = []
        self._in_style = False
        self._in_script = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = dict(attrs)
        cls = (attr_map.get("class") or "").split()
        if "slide" in cls:
            self.slides += 1
        if tag == "img" and attr_map.get("src"):
            self.images.append(attr_map["src"] or "")
        if tag == "style":
            self._in_style = True
        if tag == "script":
            self._in_script = True
        if attr_map.get("style"):
            self.inline_styles.append((tag, attr_map["style"] or ""))

    def handle_endtag(self, tag: str) -> None:
        if tag == "style":
            self._in_style = False
        if tag == "script":
            self._in_script = False

    def handle_data(self, data: str) -> None:
        if self._in_style:
            self.styles.append(data)
        elif not self._in_script:
            self.text_chunks.append(data)


UNSAFE_CSS_PATTERNS = [
    ("backdrop-filter", re.compile(r"backdrop-filter\s*:", re.I), "backdrop-filter is unsupported in native PPTX; use opaque tinted surfaces instead."),
    ("conic-gradient", re.compile(r"conic-gradient\s*\(", re.I), "conic-gradient is unsupported in native PPTX; use SVG arcs or linear-gradient."),
    ("mix-blend-mode", re.compile(r"mix-blend-mode\s*:", re.I), "mix-blend-mode does not translate reliably to PowerPoint."),
    ("filter-blur", re.compile(r"filter\s*:\s*[^;]*blur\(", re.I), "CSS filter: blur() may rasterize or fail in PPTX; bake soft lighting into an image or linear-gradient."),
    ("background-clip-text", re.compile(r"(?:-webkit-)?background-clip\s*:\s*text\b", re.I), "Gradient text (background-clip: text) fails in native PPTX and reads as AI-slop; use solid tonal ink."),
]

DECORATIVE_EMOJI_RE = re.compile(
    r"[\U0001F300-\U0001FAFF\u2728\u26A1\u2705\u274C]"
)


def lint_html_deck(html_path: Path) -> dict:
    raw = html_path.read_text(encoding="utf-8")
    parser = _DeckParser()
    parser.feed(raw)

    errors: list[str] = []
    warnings: list[str] = []

    if parser.slides == 0:
        errors.append("No elements with class 'slide' found.")

    css_blob = "\n".join(parser.styles)
    if "1600px" not in css_blob or "900px" not in css_blob:
        warnings.append("Expected explicit 1600px x 900px .slide stage dimensions for 16:9 PowerPoint fidelity.")

    # Check local image paths
    base_dir = html_path.parent
    missing_images: list[str] = []
    for src in parser.images:
        if src.startswith(("http://", "https://", "data:")):
            continue
        resolved = (base_dir / src).resolve() if not Path(src).is_absolute() else Path(src)
        if not resolved.exists():
            missing_images.append(src)
    if missing_images:
        errors.append(f"Missing local image files: {', '.join(missing_images)}")

    # Check unsafe CSS in <style> and inline styles
    all_css = css_blob + "\n" + "\n".join(st for _, st in parser.inline_styles)
    for name, pat, msg in UNSAFE_CSS_PATTERNS:
        if pat.search(all_css):
            warnings.append(f"PPTX-unsafe CSS ({name}): {msg}")

    # Flag container opacity (frequent cause of dom-to-pptx group-opacity warning)
    container_tags = {"div", "section", "article", "aside", "header", "footer", "ul", "ol"}
    opacity_hits = 0
    for tag, st in parser.inline_styles:
        if tag in container_tags and re.search(r"(?<![a-z-])opacity\s*:\s*0?\.\d+", st, re.I):
            opacity_hits += 1
    if opacity_hits:
        warnings.append(
            f"Found {opacity_hits} container element(s) with fractional inline opacity; use opaque blended hex colors to avoid PPTX group-opacity warnings."
        )

    # Check RGBA on table cells (can shift in PowerPoint)
    if re.search(r"td[^{]*\{[^}]*rgba\(", css_blob, re.I):
        warnings.append("Found rgba() inside <td> CSS rule; use an opaque blended hex tint so PowerPoint table cell fills match Chromium.")

    # Check SVG <text> or stroke-dasharray (causes dom-to-pptx to retain SVG as non-editable vector picture)
    if re.search(r"<svg\b[^>]*>[\s\S]*?<text\b", raw, re.I):
        warnings.append(
            "Found <text> inside <svg>; render chart/diagram labels as HTML elements over geometry so 100% of text stays native editable in PowerPoint."
        )
    if re.search(r"stroke-dasharray\s*=", raw, re.I):
        warnings.append(
            "Found SVG stroke-dasharray; use CSS dashed borders (`border-left: 2px dashed ...`) instead so shapes stay native PowerPoint vectors."
        )

    # Check anti-slop hard rejections
    if re.search(r"border-left\s*:\s*(?:[3-9]|\d{2,})px\s+solid\b", all_css, re.I):
        warnings.append(
            "Found thick solid border-left accent bar (>=3px); avoid colored left-border strips on cards or lists—use whitespace or 1px tonal hairlines."
        )

    tiny_fonts = [
        m.group(1)
        for m in re.finditer(r"font-size\s*:\s*([0-9]+(?:\.[0-9]+)?)px\b", all_css, re.I)
        if float(m.group(1)) <= 10.0
    ]
    if tiny_fonts:
        warnings.append(
            f"Found unreadable tiny font-size ({', '.join(sorted(set(tiny_fonts)))}px) on a 1600x900 slide stage; keep slide text >= 12px (body >= 14px)."
        )

    fractional_fonts = [
        m.group(1)
        for m in re.finditer(r"font-size\s*:\s*([0-9]+\.[0-9]+)px\b", all_css, re.I)
    ]
    if fractional_fonts:
        warnings.append(
            f"Found fractional pixel font-size ({', '.join(sorted(set(fractional_fonts)))}px); snap typography to clean integer pixel steps."
        )

    visible_text = "".join(parser.text_chunks)
    emoji_hits = sorted(set(DECORATIVE_EMOJI_RE.findall(visible_text)))
    if emoji_hits:
        warnings.append(
            f"Found decorative emoji/symbol(s) in slide text ({''.join(emoji_hits[:8])}); avoid using emoji as UI/bullet icons unless required by source copy."
        )

    # Extract :root CSS variables and validate key contrast pairs if hex
    vars_map: dict[str, str] = {}
    for m in re.finditer(r"(--[a-zA-Z0-9_-]+)\s*:\s*(#[0-9a-fA-F]{3,6})\b", css_blob):
        vars_map[m.group(1)] = m.group(2)

    pairs = [
        ("--ink vs --bg", "--ink", "--bg", 4.5),
        ("--muted vs --bg", "--muted", "--bg", 4.5),
        ("--anchor-ink vs --anchor-bg", "--anchor-ink", "--anchor-bg", 4.5),
        ("--contrast-text vs --accent", "--contrast-text", "--accent", 3.5),
    ]
    for label, fg_k, bg_k, minimum in pairs:
        if fg_k in vars_map and bg_k in vars_map:
            ratio = contrast_ratio(vars_map[fg_k], vars_map[bg_k])
            if ratio is not None and ratio < minimum:
                warnings.append(f"Low contrast ({label}): {vars_map[fg_k]} on {vars_map[bg_k]} = {ratio}:1 (recommended >= {minimum}:1)")

    return {
        "file": str(html_path),
        "slides": parser.slides,
        "images": len(parser.images),
        "ok": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Lint an authored HTML deck for PPTX safety and visual guardrails.")
    parser.add_argument("html", help="Path to authored HTML presentation")
    args = parser.parse_args()

    p = Path(args.html)
    if not p.exists():
        raise SystemExit(f"File not found: {p}")

    report = lint_html_deck(p)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
