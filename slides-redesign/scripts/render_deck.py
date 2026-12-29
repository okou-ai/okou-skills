#!/usr/bin/env python3
"""Built-in Advanced Expression & Custom Tone rendering engine for slides-redesign.

Renders a content-first slide plan JSON with one or more custom Tone Spec JSONs
into PPTX-safe 1600x900 HTML decks ready for:
  - visual preview (`okou presentation screenshot`)
  - native editable PowerPoint export (`okou presentation convert --verify`)

Zero external dependencies (Python 3.10+ stdlib only).
"""

from __future__ import annotations

import argparse
import html
import json
import math
import os
import re
from pathlib import Path
from typing import Any


# ---------------------------------------------------------------------------
# Color & Contrast Utilities (WCAG 2.1)
# ---------------------------------------------------------------------------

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
    hi, lo = max(l1, l2), min(l1, l2)
    return round((hi + 0.05) / (lo + 0.05), 2)


def _rgba(hex_color: str, alpha: float) -> str:
    rgb = _hex_to_rgb(hex_color)
    if not rgb:
        return hex_color
    return f"rgba({rgb[0]}, {rgb[1]}, {rgb[2]}, {alpha:.3f})"


def _blend_hex(fg_hex: str, bg_hex: str, alpha: float) -> str:
    fg, bg = _hex_to_rgb(fg_hex), _hex_to_rgb(bg_hex)
    if not fg or not bg:
        return fg_hex
    r = round(fg[0] * alpha + bg[0] * (1.0 - alpha))
    g = round(fg[1] * alpha + bg[1] * (1.0 - alpha))
    b = round(fg[2] * alpha + bg[2] * (1.0 - alpha))
    return f"#{r:02X}{g:02X}{b:02X}"


def _resolve_opaque_tint(raw: str | None, accent: str, bg: str, alpha: float) -> str:
    if raw and _hex_to_rgb(raw):
        return raw
    return _blend_hex(accent, bg, alpha)


def _is_dark(hex_color: str) -> bool:
    rgb = _hex_to_rgb(hex_color)
    return _rel_luminance(rgb) < 0.25 if rgb else False


def validate_tone(tone: dict[str, Any]) -> list[str]:
    warnings: list[str] = []
    pal = tone.get("palette", {})
    bg = pal.get("bg", "#FFFFFF")
    surface = pal.get("surface", bg)
    ink = pal.get("ink", "#111111")
    muted = pal.get("muted", "#555555")
    accent = pal.get("accent", "#2563EB")
    contrast_txt = pal.get("contrastText", "#FFFFFF")

    checks = [
        ("ink vs bg", ink, bg, 4.5),
        ("ink vs surface", ink, surface, 4.5),
        ("muted vs bg", muted, bg, 3.5),
        ("contrastText vs accent", contrast_txt, accent, 3.5),
        ("accent vs bg", accent, bg, 2.5),
    ]
    for label, fg, b, minimum in checks:
        ratio = contrast_ratio(fg, b)
        if ratio is not None and ratio < minimum:
            warnings.append(f"Low contrast ({label}): {fg} on {b} = {ratio}:1 (recommended >= {minimum}:1)")
    return warnings


# ---------------------------------------------------------------------------
# HTML / Path Helpers
# ---------------------------------------------------------------------------

def esc(val: Any) -> str:
    return html.escape(str(val or ""), quote=True)


def esc_multiline(val: Any) -> str:
    return esc(val).replace("\n", "<br/>")


def resolve_img(path_str: str | None, base_dir: Path, out_html_dir: Path) -> str:
    if not path_str:
        return ""
    if path_str.startswith(("http://", "https://", "data:")):
        return path_str
    p = Path(path_str)
    if not p.is_absolute():
        p = (base_dir / p).resolve()
    try:
        return os.path.relpath(p, out_html_dir.resolve()).replace(os.sep, "/")
    except ValueError:
        return str(p)


def _font_stack(primary: str, kind: str) -> str:
    p = primary.strip().strip('"').strip("'")
    if kind == "serif":
        return f'"{p}", "Noto Serif Display", "Noto Serif", "Noto Serif CJK SC", "Songti SC", Georgia, serif'
    if kind == "mono":
        return f'"{p}", "Noto Sans Mono", "Noto Sans Mono CJK SC", "Liberation Mono", monospace'
    return f'"{p}", "Lato", "Noto Sans Display", "Noto Sans", "Noto Sans CJK SC", "PingFang SC", sans-serif'


def _infer_font_kind(font_name: str) -> str:
    low = font_name.lower()
    if any(k in low for k in ("serif", "garamond", "georgia", "playfair", "fraunces", "bodoni", "lora", "song", "ming")):
        return "serif"
    if any(k in low for k in ("mono", "code", "courier")):
        return "mono"
    return "sans"


# ---------------------------------------------------------------------------
# Tone CSS Generator
# ---------------------------------------------------------------------------

def build_tone_css(tone: dict[str, Any]) -> str:
    pal = tone.get("palette", {})
    typo = tone.get("typography", {})
    char = tone.get("character", {})

    bg = pal.get("bg", "#F7F4EE")
    bg_alt = pal.get("bgAlt", pal.get("ink", "#18181B"))
    bg_alt_ink = pal.get("bgAltInk", "#FFFFFF" if _is_dark(bg_alt) else "#18181B")
    surface = pal.get("surface", "#FFFFFF" if not _is_dark(bg) else "#1E2433")
    surface_alt = pal.get("surfaceAlt", _rgba(pal.get("accent", "#C84B31"), 0.08))
    ink = pal.get("ink", "#18181B")
    muted = pal.get("muted", "#5C5852")
    accent = pal.get("accent", "#C84B31")
    accent_soft = _resolve_opaque_tint(pal.get("accentSoft"), accent, bg, 0.13 if not _is_dark(bg) else 0.18)
    surface_alt = _resolve_opaque_tint(pal.get("surfaceAlt"), accent, bg, 0.08 if not _is_dark(bg) else 0.14)
    contrast_text = pal.get("contrastText", "#FFFFFF")
    rule = _resolve_opaque_tint(pal.get("rule"), ink, bg, 0.16 if not _is_dark(bg) else 0.18)
    dim_ink = _blend_hex(ink, bg, 0.48)
    subtle_surface = _blend_hex(surface, bg, 0.55)

    d_font = typo.get("displayFont", "Noto Serif Display")
    b_font = typo.get("bodyFont", "Lato")
    m_font = typo.get("monoFont", "Noto Sans Mono")
    d_weight = int(typo.get("displayWeight", 700))
    h_track = typo.get("headlineTracking", "-0.02em")
    eyebrow_style = typo.get("eyebrowStyle", "uppercase-tracked")

    surface_style = char.get("surfaceStyle", "editorial-rules")
    radius = char.get("radius", "8px")
    accent_bar = char.get("accentBar", "none")

    d_stack = _font_stack(d_font, _infer_font_kind(d_font))
    b_stack = _font_stack(b_font, _infer_font_kind(b_font))
    m_stack = _font_stack(m_font, "mono")

    # Surface style rules: genuinely differentiate carded vs editorial vs tonal vs dark-luminous
    if surface_style == "editorial-rules":
        panel_css = f"background: transparent; border: none; border-top: 2px solid var(--rule); border-radius: 0; padding: 20px 0 0 0;"
        panel_accent_css = f"background: var(--accent-soft); border: none; border-left: 4px solid var(--accent); border-radius: 0; padding: 24px 28px;"
    elif surface_style == "tonal-blocks":
        panel_css = f"background: var(--surface); border: none; border-radius: var(--radius); padding: 26px 28px;"
        panel_accent_css = f"background: var(--accent); color: var(--contrast-text); border: none; border-radius: var(--radius); padding: 26px 28px;"
    elif surface_style == "dark-luminous":
        panel_css = f"background: var(--surface); border: 1px solid var(--rule); border-radius: var(--radius); padding: 24px 28px;"
        panel_accent_css = f"background: var(--accent-soft); border: 1.5px solid var(--accent); border-radius: var(--radius); padding: 24px 28px;"
    else:  # elevated-cards
        panel_css = f"background: var(--surface); border: 1px solid var(--rule); border-radius: var(--radius); padding: 24px 28px;"
        panel_accent_css = f"background: var(--surface-alt); border: 2px solid var(--accent); border-radius: var(--radius); padding: 24px 28px;"

    eyebrow_extra = ""
    if eyebrow_style == "mono-tag":
        eyebrow_extra = "font-family: var(--font-mono); font-size: 15px; letter-spacing: 0.08em; text-transform: uppercase;"
    elif eyebrow_style == "rule-prefix":
        eyebrow_extra = "font-family: var(--font-body); font-size: 16px; font-weight: 700; letter-spacing: 0.12em; text-transform: uppercase; padding-left: 14px; border-left: 3px solid var(--accent);"
    else:
        eyebrow_extra = "font-family: var(--font-body); font-size: 15px; font-weight: 700; letter-spacing: 0.16em; text-transform: uppercase;"

    bar_css = ""
    if accent_bar == "top":
        bar_css = ".slide:not(.slide-ritual)::before { content: ''; position: absolute; left: 0; right: 0; top: 0; height: 6px; background: var(--accent); }"
    elif accent_bar == "left":
        bar_css = ".slide:not(.slide-ritual)::before { content: ''; position: absolute; left: 0; top: 0; bottom: 0; width: 10px; background: var(--accent); }"

    return f"""
:root {{
  --bg: {bg};
  --bg-alt: {bg_alt};
  --bg-alt-ink: {bg_alt_ink};
  --surface: {surface};
  --surface-alt: {surface_alt};
  --ink: {ink};
  --muted: {muted};
  --accent: {accent};
  --accent-soft: {accent_soft};
  --contrast-text: {contrast_text};
  --rule: {rule};
  --dim-ink: {dim_ink};
  --subtle-surface: {subtle_surface};
  --font-display: {d_stack};
  --font-body: {b_stack};
  --font-mono: {m_stack};
  --fw-display: {d_weight};
  --track-display: {h_track};
  --radius: {radius};
}}

* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{
  background: #0F1115;
  color: var(--ink);
  font-family: var(--font-body);
  -webkit-font-smoothing: antialiased;
}}
.deck {{
  display: flex;
  flex-direction: column;
  align-items: center;
}}
.slide {{
  width: 1600px;
  height: 900px;
  position: relative;
  overflow: hidden;
  background: var(--bg);
  color: var(--ink);
  padding: 58px 72px 54px 72px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  font-variant-numeric: tabular-nums;
}}
{bar_css}
.slide-header {{
  display: flex;
  flex-direction: column;
  gap: 10px;
  flex: 0 0 auto;
}}
.eyebrow {{
  color: var(--accent);
  line-height: 1.2;
  {eyebrow_extra}
}}
.headline {{
  font-family: var(--font-display);
  font-weight: var(--fw-display);
  letter-spacing: var(--track-display);
  font-size: 46px;
  line-height: 1.12;
  color: var(--ink);
  max-width: 1360px;
}}
.subhead {{
  font-size: 21px;
  line-height: 1.42;
  color: var(--muted);
  max-width: 1180px;
}}
.slide-body {{
  flex: 1 1 auto;
  min-height: 0;
  display: flex;
  flex-direction: column;
  justify-content: center;
  margin-top: 26px;
  margin-bottom: 18px;
}}
.panel {{
  {panel_css}
}}
.panel-accent {{
  {panel_accent_css}
}}
.panel-accent .muted {{
  color: inherit;
  opacity: 0.85;
}}
.muted {{ color: var(--muted); }}
.accent {{ color: var(--accent); }}
.mono {{ font-family: var(--font-mono); }}
.kicker {{
  font-family: var(--font-mono);
  font-size: 14px;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--accent);
  font-weight: 700;
}}
.body-text {{
  font-size: 20px;
  line-height: 1.5;
  color: var(--ink);
}}
.small-text {{
  font-size: 16px;
  line-height: 1.45;
  color: var(--muted);
}}
.chrome-footer {{
  flex: 0 0 auto;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-top: 14px;
  border-top: 1px solid var(--rule);
  font-size: 14px;
  color: var(--muted);
}}
.chrome-footer.no-rule {{ border-top: none; padding-top: 0; }}
.page-num {{
  font-family: var(--font-mono);
  font-size: 14px;
  letter-spacing: 0.06em;
  color: var(--muted);
}}
.badge {{
  display: inline-flex;
  align-items: center;
  padding: 6px 14px;
  border-radius: 999px;
  background: var(--accent-soft);
  color: var(--accent);
  font-family: var(--font-mono);
  font-size: 15px;
  font-weight: 700;
  letter-spacing: 0.04em;
}}
.badge-solid {{
  display: inline-flex;
  align-items: center;
  padding: 6px 14px;
  border-radius: 999px;
  background: var(--accent);
  color: var(--contrast-text);
  font-family: var(--font-mono);
  font-size: 15px;
  font-weight: 700;
}}
table.clean-table {{
  width: 100%;
  border-collapse: collapse;
  font-size: 19px;
}}
table.clean-table th {{
  text-align: left;
  padding: 14px 18px;
  font-family: var(--font-mono);
  font-size: 14px;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--muted);
  border-bottom: 2px solid var(--ink);
}}
table.clean-table td {{
  padding: 15px 18px;
  border-bottom: 1px solid var(--rule);
  vertical-align: top;
  line-height: 1.4;
}}
table.clean-table tr.row-highlight td {{
  background: var(--accent-soft);
  font-weight: 700;
}}
table.clean-table tr.row-highlight td:first-child {{
  border-left: 4px solid var(--accent);
}}
"""


# ---------------------------------------------------------------------------
# Chrome & Header Helpers
# ---------------------------------------------------------------------------

def _render_header(slide: dict[str, Any]) -> str:
    parts: list[str] = []
    if slide.get("eyebrow"):
        parts.append(f'<div class="eyebrow">{esc(slide["eyebrow"])}</div>')
    if slide.get("headline"):
        parts.append(f'<h1 class="headline">{esc_multiline(slide["headline"])}</h1>')
    if slide.get("subhead"):
        parts.append(f'<p class="subhead">{esc_multiline(slide["subhead"])}</p>')
    return f'<div class="slide-header">{"".join(parts)}</div>' if parts else ""


def _render_footer(
    slide: dict[str, Any],
    deck_meta: dict[str, Any],
    tone: dict[str, Any],
    page_index: int,
    total_pages: int,
) -> str:
    chrome = tone.get("character", {}).get("chromeStyle", "editorial")
    left_text = slide.get("source") or slide.get("footnote") or deck_meta.get("footer") or deck_meta.get("title") or ""
    page_str = f"{page_index:02d} / {total_pages:02d}" if chrome == "index" else f"{page_index:02d}"
    no_rule = " no-rule" if chrome == "minimal" else ""
    return (
        f'<div class="chrome-footer{no_rule}">'
        f'<span>{esc(left_text)}</span>'
        f'<span class="page-num">{esc(page_str)}</span>'
        f'</div>'
    )


# ---------------------------------------------------------------------------
# Expression 1: Cover / Section / Close (Ritual Framing)
# ---------------------------------------------------------------------------

def render_cover(slide: dict[str, Any], deck_meta: dict[str, Any], tone: dict[str, Any], base_dir: Path, out_dir: Path) -> str:
    variant = slide.get("variant", "cover")
    cover_style = tone.get("character", {}).get("coverStyle", "editorial")
    eyebrow = slide.get("eyebrow") or (variant.upper() if variant != "cover" else "")
    headline = slide.get("headline", "")
    subhead = slide.get("subhead", "")
    meta_items = slide.get("meta", [])
    hero_img = resolve_img(slide.get("image"), base_dir, out_dir)

    meta_html = ""
    if meta_items:
        cells = "".join(
            f'<div style="display:flex;flex-direction:column;gap:4px;">'
            f'<span class="mono" style="font-size:13px;letter-spacing:0.1em;text-transform:uppercase;color:var(--muted);">{esc(m.get("label", ""))}</span>'
            f'<span style="font-size:18px;font-weight:600;">{esc(m.get("value", ""))}</span>'
            f'</div>'
            for m in meta_items[:4]
        )
        meta_html = f'<div style="display:flex;gap:56px;flex-wrap:wrap;padding-top:28px;border-top:1px solid var(--rule);">{cells}</div>'

    if cover_style == "asymmetric":
        left_w = "62%" if not hero_img else "54%"
        sub_html = f'<p class="subhead" style="font-size:24px;">{esc_multiline(subhead)}</p>' if (subhead and hero_img) else ""
        bottom_html = meta_html or '<div style="height:4px;width:96px;background:var(--accent);"></div>'
        right_block = (
            f'<div style="flex:1;position:relative;overflow:hidden;border-radius:var(--radius);border:1px solid var(--rule);">'
            f'<img src="{esc(hero_img)}" style="width:100%;height:100%;object-fit:cover;display:block;" alt="" />'
            f'</div>'
            if hero_img
            else (
                f'<div style="flex:1;background:var(--bg-alt);color:var(--bg-alt-ink);border-radius:var(--radius);padding:48px;display:flex;flex-direction:column;justify-content:space-between;">'
                f'<div style="width:56px;height:6px;background:var(--accent);"></div>'
                f'<div style="font-family:var(--font-display);font-size:112px;font-weight:var(--fw-display);line-height:0.9;opacity:0.18;">{esc(slide.get("monogram") or ("01" if variant == "cover" else "§"))}</div>'
                f'<div style="font-size:19px;line-height:1.5;opacity:0.86;">{esc_multiline(slide.get("aside") or subhead)}</div>'
                f'</div>'
            )
        )
        return (
            f'<section class="slide slide-ritual" style="padding:64px 72px;flex-direction:row;gap:52px;align-items:stretch;">'
            f'<div style="width:{left_w};display:flex;flex-direction:column;justify-content:space-between;">'
            f'<div class="eyebrow">{esc(eyebrow)}</div>'
            f'<div style="display:flex;flex-direction:column;gap:22px;">'
            f'<h1 style="font-family:var(--font-display);font-weight:var(--fw-display);letter-spacing:var(--track-display);font-size:66px;line-height:1.06;">{esc_multiline(headline)}</h1>'
            f'{sub_html}'
            f'</div>'
            f'{bottom_html}'
            f'</div>'
            f'{right_block}'
            f'</section>'
        )

    if cover_style == "band":
        sub_html = f'<p style="font-size:24px;line-height:1.45;opacity:0.82;max-width:980px;">{esc_multiline(subhead)}</p>' if subhead else ""
        img_html = (
            f'<div style="width:440px;height:360px;border-radius:var(--radius);overflow:hidden;border:2px solid var(--accent);flex:none;">'
            f'<img src="{esc(hero_img)}" style="width:100%;height:100%;object-fit:cover;display:block;" alt="" /></div>'
            if hero_img
            else ""
        )
        fallback_footer = esc(deck_meta.get("footer") or deck_meta.get("title") or "")
        bottom_html = meta_html or f'<div style="font-size:18px;color:var(--muted);">{fallback_footer}</div>'
        return (
            f'<section class="slide slide-ritual" style="padding:0;background:var(--bg-alt);color:var(--bg-alt-ink);justify-content:space-between;">'
            f'<div style="padding:56px 76px 0 76px;display:flex;justify-content:space-between;align-items:center;">'
            f'<span class="mono" style="font-size:15px;letter-spacing:0.16em;text-transform:uppercase;color:var(--accent);font-weight:700;">{esc(eyebrow)}</span>'
            f'<span style="width:72px;height:4px;background:var(--accent);"></span>'
            f'</div>'
            f'<div style="padding:0 76px;display:flex;gap:48px;align-items:center;">'
            f'<div style="flex:1;display:flex;flex-direction:column;gap:24px;">'
            f'<h1 style="font-family:var(--font-display);font-weight:var(--fw-display);letter-spacing:var(--track-display);font-size:70px;line-height:1.05;color:var(--bg-alt-ink);">{esc_multiline(headline)}</h1>'
            f'{sub_html}'
            f'</div>'
            f'{img_html}'
            f'</div>'
            f'<div style="padding:28px 76px 52px 76px;background:var(--bg);color:var(--ink);">'
            f'{bottom_html}'
            f'</div>'
            f'</section>'
        )

    # Default: editorial
    sub_html = f'<p class="subhead" style="font-size:25px;max-width:960px;">{esc_multiline(subhead)}</p>' if subhead else ""
    img_html = (
        f'<div style="width:460px;height:420px;border-radius:var(--radius);overflow:hidden;border:1px solid var(--rule);flex:none;">'
        f'<img src="{esc(hero_img)}" style="width:100%;height:100%;object-fit:cover;display:block;" alt="" /></div>'
        if hero_img
        else ""
    )
    bottom_html = meta_html or '<div style="height:2px;background:var(--rule);"></div>'
    return (
        f'<section class="slide slide-ritual" style="padding:68px 80px;justify-content:space-between;">'
        f'<div style="display:flex;justify-content:space-between;align-items:center;padding-bottom:20px;border-bottom:1.5px solid var(--ink);">'
        f'<span class="eyebrow">{esc(eyebrow)}</span>'
        f'<span class="mono" style="font-size:14px;color:var(--muted);">{esc(deck_meta.get("date") or "")}</span>'
        f'</div>'
        f'<div style="display:flex;gap:56px;align-items:center;flex:1;padding:36px 0;">'
        f'<div style="flex:1;display:flex;flex-direction:column;gap:24px;">'
        f'<h1 style="font-family:var(--font-display);font-weight:var(--fw-display);letter-spacing:var(--track-display);font-size:72px;line-height:1.04;">{esc_multiline(headline)}</h1>'
        f'{sub_html}'
        f'</div>'
        f'{img_html}'
        f'</div>'
        f'{bottom_html}'
        f'</section>'
    )


# ---------------------------------------------------------------------------
# Expression 2: Hero Metric + Adaptive Breakdown (0..4 items or proportional bars)
# ---------------------------------------------------------------------------

def render_hero_metric(slide: dict[str, Any]) -> str:
    metric = slide.get("metric", {})
    val = str(metric.get("value", ""))
    unit = str(metric.get("unit", ""))
    delta = str(metric.get("delta", ""))
    context = str(metric.get("context", ""))
    caveat = str(metric.get("caveat", ""))
    breakdown = slide.get("breakdown", [])

    # Adaptive font size by value length so long figures never overflow
    val_len = len(val) + len(unit)
    num_size = 152 if val_len <= 5 else (126 if val_len <= 8 else (104 if val_len <= 12 else 84))

    unit_html = (
        f'<span style="font-family:var(--font-display);font-weight:var(--fw-display);font-size:{int(num_size*0.36)}px;color:var(--ink);">{esc(unit)}</span>'
        if unit
        else ""
    )
    delta_html = f'<div><span class="badge">{esc(delta)}</span></div>' if delta else ""
    ctx_html = f'<p style="font-size:26px;line-height:1.38;font-weight:500;color:var(--ink);">{esc_multiline(context)}</p>' if context else ""
    cav_html = f'<p class="small-text">{esc_multiline(caveat)}</p>' if caveat else ""

    hero_row = (
        f'<div style="display:flex;align-items:flex-end;gap:48px;padding-bottom:32px;border-bottom:1.5px solid var(--rule);">'
        f'<div style="flex:0 0 auto;display:flex;flex-direction:column;gap:12px;">'
        f'<div style="display:flex;align-items:baseline;gap:12px;line-height:0.88;">'
        f'<span style="font-family:var(--font-display);font-weight:var(--fw-display);font-size:{num_size}px;letter-spacing:-0.03em;color:var(--accent);">{esc(val)}</span>'
        f'{unit_html}'
        f'</div>'
        f'{delta_html}'
        f'</div>'
        f'<div style="flex:1;min-width:0;display:flex;flex-direction:column;gap:12px;padding-bottom:8px;">'
        f'{ctx_html}'
        f'{cav_html}'
        f'</div>'
        f'</div>'
    )

    if not breakdown:
        return f'<div style="display:flex;flex-direction:column;justify-content:center;gap:24px;height:100%;">{hero_row}</div>'

    # Render adaptive 1..4 breakdown columns
    items = breakdown[:4]
    cols_html = []
    for item in items:
        share = item.get("share")  # optional 0..100 numeric for proportional bar
        bar_html = ""
        if isinstance(share, (int, float)):
            pct = max(4, min(100, float(share)))
            bar_html = (
                f'<div style="height:8px;width:100%;background:var(--rule);border-radius:4px;overflow:hidden;margin:10px 0 4px 0;">'
                f'<div style="height:100%;width:{pct:.1f}%;background:var(--accent);border-radius:4px;"></div>'
                f'</div>'
            )
        cls = "panel-accent" if item.get("highlight") else "panel"
        val_html = (
            f'<div style="font-family:var(--font-display);font-weight:var(--fw-display);font-size:38px;line-height:1.05;">{esc(item.get("value", ""))}</div>'
            if item.get("value")
            else ""
        )
        det_html = (
            f'<p class="body-text" style="font-size:18px;color:inherit;opacity:0.88;">{esc_multiline(item.get("detail", ""))}</p>'
            if item.get("detail")
            else ""
        )
        cols_html.append(
            f'<div class="{cls}" style="flex:1;min-width:0;display:flex;flex-direction:column;gap:8px;">'
            f'<div class="kicker" style="color:inherit;opacity:0.85;">{esc(item.get("label", ""))}</div>'
            f'{val_html}'
            f'{bar_html}'
            f'{det_html}'
            f'</div>'
        )

    grid_html = f'<div style="display:flex;gap:28px;margin-top:28px;align-items:stretch;">{"".join(cols_html)}</div>'
    return f'<div style="display:flex;flex-direction:column;justify-content:center;height:100%;">{hero_row}{grid_html}</div>'


# ---------------------------------------------------------------------------
# Expression 3: Visual Contrast (split / image-pair / table)
# ---------------------------------------------------------------------------

def render_visual_contrast(slide: dict[str, Any], base_dir: Path, out_dir: Path) -> str:
    mode = slide.get("mode", "split")
    takeaway = slide.get("takeaway", "")
    takeaway_html = (
        f'<div style="margin-top:20px;padding:14px 20px;background:var(--accent-soft);border-left:4px solid var(--accent);font-size:18px;font-weight:600;color:var(--ink);">'
        f'{esc_multiline(takeaway)}</div>'
        if takeaway
        else ""
    )

    if mode == "table":
        tbl = slide.get("table", {})
        headers = tbl.get("headers", [])
        rows = tbl.get("rows", [])
        hi_row = tbl.get("highlightRow")
        th_html = "".join(f"<th>{esc(h)}</th>" for h in headers)
        tr_list = []
        for idx, row in enumerate(rows):
            r_cls = ' class="row-highlight"' if hi_row is not None and idx == hi_row else ""
            tds = "".join(f"<td>{esc_multiline(c)}</td>" for c in row)
            tr_list.append(f"<tr{r_cls}>{tds}</tr>")
        return (
            f'<div style="display:flex;flex-direction:column;justify-content:center;height:100%;">'
            f'<table class="clean-table"><thead><tr>{th_html}</tr></thead><tbody>{"".join(tr_list)}</tbody></table>'
            f'{takeaway_html}</div>'
        )

    if mode == "image-pair":
        sides = [slide.get("left", {}), slide.get("right", {})]
        hi_side = slide.get("highlightSide", "right")
        cols = []
        for name, side in zip(("left", "right"), sides):
            img_src = resolve_img(side.get("image"), base_dir, out_dir)
            is_hi = name == hi_side
            border = "3px solid var(--accent)" if is_hi else "1px solid var(--rule)"
            badge_cls = "badge-solid" if is_hi else "badge"
            m_html = f'<span class="mono" style="font-size:16px;font-weight:700;color:var(--accent);">{esc(side.get("metric", ""))}</span>' if side.get("metric") else ""
            im_html = f'<img src="{esc(img_src)}" style="width:100%;height:100%;object-fit:contain;display:block;" alt="" />' if img_src else '<span class="muted">No image</span>'
            cap_html = f'<p class="body-text" style="font-size:18px;">{esc_multiline(side.get("caption", ""))}</p>' if side.get("caption") else ""
            cols.append(
                f'<div style="flex:1;min-width:0;display:flex;flex-direction:column;gap:14px;">'
                f'<div style="display:flex;justify-content:space-between;align-items:center;">'
                f'<span class="{badge_cls}">{esc(side.get("label", name.upper()))}</span>'
                f'{m_html}'
                f'</div>'
                f'<div style="flex:1;min-height:320px;max-height:430px;border:{border};border-radius:var(--radius);overflow:hidden;background:var(--surface);display:flex;align-items:center;justify-content:center;">'
                f'{im_html}'
                f'</div>'
                f'{cap_html}'
                f'</div>'
            )
        return f'<div style="display:flex;flex-direction:column;height:100%;"><div style="display:flex;gap:36px;flex:1;min-height:0;">{"".join(cols)}</div>{takeaway_html}</div>'

    # Default: split comparison with aligned criteria rows
    left = slide.get("left", {})
    right = slide.get("right", {})
    hi_side = slide.get("highlightSide", "right")

    def build_col(side: dict[str, Any], is_hi: bool) -> str:
        cls = "panel-accent" if is_hi else "panel"
        points = side.get("points", [])
        pts_html = []
        for pt in points:
            if isinstance(pt, dict):
                pts_html.append(
                    f'<div style="padding:12px 0;border-top:1px solid var(--rule);display:flex;flex-direction:column;gap:4px;">'
                    f'<span class="mono" style="font-size:13px;letter-spacing:0.06em;text-transform:uppercase;opacity:0.75;">{esc(pt.get("criterion", ""))}</span>'
                    f'<span style="font-size:20px;line-height:1.4;font-weight:500;">{esc_multiline(pt.get("value", ""))}</span>'
                    f'</div>'
                )
            else:
                pts_html.append(
                    f'<div style="padding:11px 0;border-top:1px solid var(--rule);font-size:20px;line-height:1.42;">{esc_multiline(pt)}</div>'
                )
        s_metric = f'<span class="mono" style="font-size:22px;font-weight:700;flex:none;">{esc(side.get("metric", ""))}</span>' if side.get("metric") else ""
        s_summary = f'<p style="font-size:18px;opacity:0.84;line-height:1.4;">{esc_multiline(side.get("summary", ""))}</p>' if side.get("summary") else ""
        return (
            f'<div class="{cls}" style="flex:1;min-width:0;display:flex;flex-direction:column;gap:14px;">'
            f'<div style="display:flex;justify-content:space-between;align-items:baseline;gap:16px;">'
            f'<div style="font-family:var(--font-display);font-weight:var(--fw-display);font-size:30px;line-height:1.15;">{esc(side.get("title", ""))}</div>'
            f'{s_metric}'
            f'</div>'
            f'{s_summary}'
            f'<div style="display:flex;flex-direction:column;margin-top:4px;">{"".join(pts_html)}</div>'
            f'</div>'
        )

    return (
        f'<div style="display:flex;flex-direction:column;justify-content:center;height:100%;">'
        f'<div style="display:flex;gap:32px;align-items:stretch;">'
        f'{build_col(left, hi_side == "left")}'
        f'{build_col(right, hi_side == "right")}'
        f'</div>'
        f'{takeaway_html}</div>'
    )


# ---------------------------------------------------------------------------
# Expression 4: Spotlight Zoom (Overview + Exact Pixel-Aligned Locator + Detail Crop)
# ---------------------------------------------------------------------------

def render_spotlight_zoom(slide: dict[str, Any], base_dir: Path, out_dir: Path) -> str:
    src_img = resolve_img(slide.get("sourceImage"), base_dir, out_dir)
    crop_img = resolve_img(slide.get("cropImage"), base_dir, out_dir)
    region = slide.get("region", {"x": 0.25, "y": 0.25, "w": 0.4, "h": 0.4})
    src_aspect = float(slide.get("sourceAspect", 16 / 9))
    callouts = slide.get("callouts", [])
    overview_caption = slide.get("overviewCaption", "Original context · highlighted area magnified on the right")

    rx = max(0.0, min(1.0, float(region.get("x", 0.2)))) * 100.0
    ry = max(0.0, min(1.0, float(region.get("y", 0.2)))) * 100.0
    rw = max(1.0, min(100.0 - rx, float(region.get("w", 0.4)) * 100.0))
    rh = max(1.0, min(100.0 - ry, float(region.get("h", 0.4)) * 100.0))

    # Compute exact container pixel size preserving sourceAspect so % locator matches pixel-for-pixel
    max_ov_w, max_ov_h = 520.0, 340.0
    if max_ov_w / max_ov_h > src_aspect:
        ov_h = max_ov_h
        ov_w = ov_h * src_aspect
    else:
        ov_w = max_ov_w
        ov_h = ov_w / src_aspect

    callout_rows = []
    for idx, c in enumerate(callouts[:3], 1):
        c_det = f'<div class="small-text" style="font-size:16px;">{esc_multiline(c.get("detail", ""))}</div>' if c.get("detail") else ""
        callout_rows.append(
            f'<div style="display:flex;gap:14px;align-items:flex-start;padding-top:12px;border-top:1px solid var(--rule);">'
            f'<span class="badge-solid" style="padding:3px 10px;font-size:13px;flex:none;">{idx:02d}</span>'
            f'<div style="display:flex;flex-direction:column;gap:3px;">'
            f'<div style="font-size:18px;font-weight:700;color:var(--ink);">{esc(c.get("label", ""))}</div>'
            f'{c_det}'
            f'</div>'
            f'</div>'
        )

    zoom_badge = f'<span class="badge">{esc(slide.get("zoomBadge", ""))}</span>' if slide.get("zoomBadge") else ""
    det_cap = f'<p class="body-text" style="font-size:18px;">{esc_multiline(slide.get("detailCaption", ""))}</p>' if slide.get("detailCaption") else ""

    return (
        f'<div style="display:flex;gap:42px;align-items:stretch;height:100%;">'
        # Left: exact-aspect overview + locator box + callouts
        f'<div style="width:540px;flex:none;display:flex;flex-direction:column;justify-content:space-between;gap:16px;">'
        f'<div style="display:flex;flex-direction:column;gap:10px;">'
        f'<div class="kicker">Context &amp; Locator</div>'
        f'<div style="position:relative;width:{ov_w:.0f}px;height:{ov_h:.0f}px;border:1.5px solid var(--rule);border-radius:var(--radius);overflow:hidden;background:var(--surface);">'
        f'<img src="{esc(src_img)}" style="width:100%;height:100%;object-fit:fill;display:block;" alt="overview" />'
        f'<div style="position:absolute;left:{rx:.2f}%;top:{ry:.2f}%;width:{rw:.2f}%;height:{rh:.2f}%;border:3.5px solid var(--accent);background:var(--accent-soft);border-radius:4px;"></div>'
        f'</div>'
        f'<div class="small-text">{esc(overview_caption)}</div>'
        f'</div>'
        f'<div style="display:flex;flex-direction:column;gap:10px;">{"".join(callout_rows)}</div>'
        f'</div>'
        # Right: Hero magnified detail crop (tight border around actual crop, zero awkward letterbox bars)
        f'<div style="flex:1;min-width:0;display:flex;flex-direction:column;justify-content:center;gap:14px;">'
        f'<div style="display:flex;justify-content:space-between;align-items:center;">'
        f'<span class="kicker">{esc(slide.get("zoomLabel") or "Magnified Detail")}</span>'
        f'{zoom_badge}'
        f'</div>'
        f'<div style="flex:1;min-height:0;display:flex;align-items:center;justify-content:center;padding:18px;border:1px solid var(--rule);border-radius:var(--radius);background:var(--surface);">'
        f'<img src="{esc(crop_img or src_img)}" style="max-width:100%;max-height:100%;width:auto;height:auto;border:3px solid var(--accent);border-radius:6px;display:block;" alt="detail" />'
        f'</div>'
        f'{det_cap}'
        f'</div>'
        f'</div>'
    )


# ---------------------------------------------------------------------------
# Expression 5: Progressive Reveal (Anchored Continuity Sequence)
# ---------------------------------------------------------------------------

def render_progressive_reveal(slide: dict[str, Any], base_dir: Path, out_dir: Path) -> str:
    steps = slide.get("steps", [])
    active = slide.get("activeStep", "all")
    is_single_focus = isinstance(active, int) and 0 <= active < len(steps)

    # Top anchor rail stays at IDENTICAL pixel coordinates across consecutive slides
    rail_cards = []
    for idx, st in enumerate(steps[:6]):
        if is_single_focus:
            is_cur = idx == active
            is_past = idx < active
            border = "3px solid var(--accent)" if is_cur else "1px solid var(--rule)"
            bg = "var(--accent-soft)" if is_cur else "var(--subtle-surface)"
            title_col = "var(--ink)" if is_cur else ("var(--muted)" if is_past else "var(--dim-ink)")
            num_bg = "var(--accent)" if is_cur else "var(--rule)"
            num_fg = "var(--contrast-text)" if is_cur else "var(--muted)"
        else:
            border = "1.5px solid var(--rule)"
            bg = "var(--surface)"
            title_col = "var(--ink)"
            num_bg = "var(--accent)"
            num_fg = "var(--contrast-text)"

        st_metric = f'<span class="mono" style="font-size:14px;font-weight:700;color:{"var(--accent)" if (not is_single_focus or idx == active) else "var(--muted)"};">{esc(st.get("metric", ""))}</span>' if st.get("metric") else ""
        st_sum = "" if is_single_focus else f'<p class="small-text" style="font-size:16px;">{esc_multiline(st.get("summary", ""))}</p>'
        rail_cards.append(
            f'<div style="flex:1;min-width:0;background:{bg};border:{border};border-radius:var(--radius);padding:18px 20px;display:flex;flex-direction:column;gap:8px;">'
            f'<div style="display:flex;align-items:center;justify-content:space-between;">'
            f'<span class="mono" style="display:inline-block;padding:3px 9px;border-radius:4px;background:{num_bg};color:{num_fg};font-size:13px;font-weight:700;">{idx+1:02d}</span>'
            f'{st_metric}'
            f'</div>'
            f'<div style="font-family:var(--font-display);font-weight:var(--fw-display);font-size:21px;line-height:1.2;color:{title_col};">{esc(st.get("title", ""))}</div>'
            f'{st_sum}'
            f'</div>'
        )

    rail_html = f'<div style="display:flex;gap:18px;align-items:stretch;">{"".join(rail_cards)}</div>'

    if not is_single_focus:
        note = slide.get("takeaway", "")
        note_html = (
            f'<div style="margin-top:26px;padding:18px 24px;border-left:4px solid var(--accent);background:var(--accent-soft);font-size:20px;line-height:1.45;">{esc_multiline(note)}</div>'
            if note
            else ""
        )
        return f'<div style="display:flex;flex-direction:column;justify-content:center;height:100%;">{rail_html}{note_html}</div>'

    cur_step = steps[active]
    focus_headline = slide.get("focusHeadline") or cur_step.get("title", "")
    focus_summary = slide.get("focusSummary") or cur_step.get("summary", "")
    focus_points = slide.get("focusPoints") or cur_step.get("points", [])
    focus_img = resolve_img(slide.get("focusImage"), base_dir, out_dir)
    focus_metric = slide.get("focusMetric") or cur_step.get("metric", "")

    pts_html = "".join(
        f'<div style="display:flex;gap:14px;align-items:flex-start;padding:10px 0;border-top:1px solid var(--rule);">'
        f'<span style="color:var(--accent);font-weight:700;font-size:20px;">→</span>'
        f'<span class="body-text" style="font-size:20px;">{esc_multiline(p)}</span>'
        f'</div>'
        for p in focus_points[:5]
    )

    right_focus = ""
    if focus_img:
        right_focus = (
            f'<div style="width:460px;flex:none;border:1.5px solid var(--rule);border-radius:var(--radius);overflow:hidden;background:var(--surface);">'
            f'<img src="{esc(focus_img)}" style="width:100%;height:100%;object-fit:contain;display:block;" alt="" />'
            f'</div>'
        )
    elif focus_metric:
        fm_size = 52 if len(str(focus_metric)) >= 6 else 64
        fm_note = f'<p style="font-size:17px;color:var(--muted);">{esc(slide.get("focusMetricNote", ""))}</p>' if slide.get("focusMetricNote") else ""
        right_focus = (
            f'<div class="panel-accent" style="width:360px;flex:none;display:flex;flex-direction:column;justify-content:center;gap:10px;">'
            f'<div class="kicker">Stage {active+1:02d} Impact</div>'
            f'<div style="font-family:var(--font-display);font-weight:var(--fw-display);font-size:{fm_size}px;line-height:1.0;color:var(--accent);">{esc(focus_metric)}</div>'
            f'{fm_note}'
            f'</div>'
        )

    f_sum_html = f'<p class="body-text muted" style="font-size:20px;">{esc_multiline(focus_summary)}</p>' if focus_summary else ""
    focus_html = (
        f'<div class="panel" style="flex:1;margin-top:26px;display:flex;gap:40px;align-items:stretch;">'
        f'<div style="flex:1;min-width:0;display:flex;flex-direction:column;justify-content:center;gap:14px;">'
        f'<div class="kicker">Focus · Step {active+1:02d} of {len(steps):02d}</div>'
        f'<div style="font-family:var(--font-display);font-weight:var(--fw-display);font-size:34px;line-height:1.18;">{esc_multiline(focus_headline)}</div>'
        f'{f_sum_html}'
        f'<div style="margin-top:6px;">{pts_html}</div>'
        f'</div>'
        f'{right_focus}'
        f'</div>'
    )
    return f'<div style="display:flex;flex-direction:column;height:100%;">{rail_html}{focus_html}</div>'


# ---------------------------------------------------------------------------
# Expression 6: Editorial Spread (Longform / Quotes / Non-negotiable Dense Copy)
# ---------------------------------------------------------------------------

def render_editorial_spread(slide: dict[str, Any], base_dir: Path, out_dir: Path) -> str:
    pull_quote = slide.get("pullQuote", "")
    attribution = slide.get("attribution", "")
    paragraphs = slide.get("paragraphs", [])
    margin_notes = slide.get("marginNotes", [])
    img_src = resolve_img(slide.get("image"), base_dir, out_dir)

    attr_html = f'<div class="small-text mono" style="color:var(--accent);">{esc(attribution)}</div>' if attribution else ""
    ed_img_html = (
        f'<div style="height:220px;border-radius:var(--radius);overflow:hidden;border:1px solid var(--rule);">'
        f'<img src="{esc(img_src)}" style="width:100%;height:100%;object-fit:cover;display:block;" alt="" /></div>'
        if img_src
        else ""
    )
    left_col = (
        f'<div style="width:43%;flex:none;display:flex;flex-direction:column;justify-content:space-between;gap:24px;padding-right:36px;border-right:1.5px solid var(--rule);">'
        f'<div style="display:flex;flex-direction:column;gap:18px;">'
        f'<div style="width:52px;height:4px;background:var(--accent);"></div>'
        f'<blockquote style="font-family:var(--font-display);font-weight:var(--fw-display);font-size:34px;line-height:1.28;letter-spacing:var(--track-display);color:var(--ink);">'
        f'{esc_multiline(pull_quote)}</blockquote>'
        f'{attr_html}'
        f'</div>'
        f'{ed_img_html}'
        f'</div>'
    )

    paras_html = "".join(
        f'<p class="body-text" style="font-size:20px;line-height:1.62;margin-bottom:16px;">{esc_multiline(p)}</p>'
        for p in paragraphs
    )

    notes_html = ""
    if margin_notes:
        items = "".join(
            f'<div style="flex:1;min-width:0;padding-top:12px;border-top:2px solid var(--accent);">'
            f'<div class="kicker" style="margin-bottom:4px;">{esc(n.get("label", ""))}</div>'
            f'<div class="small-text" style="color:var(--ink);font-size:16px;">{esc_multiline(n.get("value", ""))}</div>'
            f'</div>'
            for n in margin_notes[:3]
        )
        notes_html = f'<div style="display:flex;gap:24px;margin-top:auto;padding-top:18px;">{items}</div>'

    right_col = (
        f'<div style="flex:1;min-width:0;display:flex;flex-direction:column;padding-left:36px;">'
        f'<div>{paras_html}</div>'
        f'{notes_html}'
        f'</div>'
    )
    return f'<div style="display:flex;align-items:stretch;height:100%;">{left_col}{right_col}</div>'


# ---------------------------------------------------------------------------
# Expression 7: Data Story (PPTX-safe Vector Bars / Grouped / Bridge + Insights)
# ---------------------------------------------------------------------------

def render_data_story(slide: dict[str, Any]) -> str:
    chart_type = slide.get("chartType", "hbar")
    unit = slide.get("unit", "")
    insights = slide.get("insights", [])
    series = slide.get("series", [])
    items = slide.get("items", [])

    chart_html = ""
    if chart_type == "grouped" and series:
        cats = slide.get("categories", [])
        all_vals = [float(v) for s in series for v in s.get("values", []) if isinstance(v, (int, float))]
        max_v = max(all_vals) if all_vals else 1.0
        max_v = max(max_v, 1e-6)
        bar_colors = ["var(--muted)", "var(--accent)", "var(--ink)"]
        legend = "".join(
            f'<span style="display:inline-flex;align-items:center;gap:8px;font-size:15px;color:var(--muted);">'
            f'<span style="width:14px;height:14px;border-radius:3px;background:{bar_colors[i % len(bar_colors)]};display:inline-block;"></span>'
            f'{esc(s.get("name", f"Series {i+1}"))}</span>'
            for i, s in enumerate(series)
        )
        rows = []
        for ci, cat in enumerate(cats):
            bars = []
            for si, s in enumerate(series):
                v = float(s.get("values", [0])[ci]) if ci < len(s.get("values", [])) else 0.0
                pct = max(2.0, (v / max_v) * 100.0)
                col = bar_colors[si % len(bar_colors)]
                val_txt = f"{v:g}{unit}"
                bars.append(
                    f'<div style="display:flex;align-items:center;gap:12px;">'
                    f'<div style="flex:1;height:18px;background:var(--rule);border-radius:4px;overflow:hidden;">'
                    f'<div style="height:100%;width:{pct:.1f}%;background:{col};border-radius:4px;"></div>'
                    f'</div>'
                    f'<span class="mono" style="width:74px;text-align:right;font-size:15px;font-weight:700;">{esc(val_txt)}</span>'
                    f'</div>'
                )
            rows.append(
                f'<div style="display:flex;flex-direction:column;gap:6px;">'
                f'<div style="font-size:18px;font-weight:600;color:var(--ink);">{esc(cat)}</div>'
                f'{"".join(bars)}'
                f'</div>'
            )
        chart_html = (
            f'<div style="display:flex;flex-direction:column;gap:20px;height:100%;justify-content:center;">'
            f'<div style="display:flex;gap:24px;">{legend}</div>'
            f'<div style="display:flex;flex-direction:column;gap:20px;">{"".join(rows)}</div>'
            f'</div>'
        )

    elif chart_type == "bridge" and items:
        # Waterfall / bridge step bars
        vals = [float(it.get("value", 0)) for it in items]
        running = 0.0
        bounds: list[tuple[float, float]] = []
        for it in items:
            v = float(it.get("value", 0))
            if it.get("isTotal"):
                bounds.append((0.0, v))
                running = v
            else:
                start = running
                running += v
                bounds.append((min(start, running), max(start, running)))
        max_v = max((b[1] for b in bounds), default=1.0)
        min_v = min(0.0, min((b[0] for b in bounds), default=0.0))
        span = max(max_v - min_v, 1e-6)
        cols = []
        for it, (lo, hi) in zip(items, bounds):
            v = float(it.get("value", 0))
            is_tot = bool(it.get("isTotal"))
            bar_h = max(8.0, ((hi - lo) / span) * 280.0)
            bottom_px = ((lo - min_v) / span) * 280.0
            bg = "var(--ink)" if is_tot else ("var(--accent)" if v >= 0 else "var(--muted)")
            sign = "+" if (not is_tot and v > 0) else ""
            cols.append(
                f'<div style="flex:1;display:flex;flex-direction:column;align-items:center;gap:10px;">'
                f'<div style="position:relative;width:100%;height:310px;border-bottom:1.5px solid var(--ink);">'
                f'<div style="position:absolute;left:14%;right:14%;bottom:{bottom_px:.1f}px;height:{bar_h:.1f}px;background:{bg};border-radius:4px;"></div>'
                f'<div class="mono" style="position:absolute;left:0;right:0;bottom:{bottom_px + bar_h + 6:.1f}px;text-align:center;font-size:15px;font-weight:700;">{sign}{v:g}{esc(unit)}</div>'
                f'</div>'
                f'<div style="font-size:15px;text-align:center;line-height:1.3;color:var(--ink);font-weight:600;">{esc(it.get("label", ""))}</div>'
                f'</div>'
            )
        chart_html = f'<div style="display:flex;gap:16px;align-items:flex-end;height:100%;padding-top:24px;">{"".join(cols)}</div>'

    else:
        # Horizontal ranked bars (hbar)
        hi_idx = slide.get("highlightIndex")
        max_v = max((float(it.get("value", 0)) for it in items), default=1.0)
        max_v = max(max_v, 1e-6)
        rows = []
        for idx, it in enumerate(items):
            v = float(it.get("value", 0))
            pct = max(3.0, (v / max_v) * 100.0)
            is_hi = (hi_idx is not None and idx == hi_idx) or bool(it.get("highlight"))
            col = "var(--accent)" if is_hi else "var(--ink)"
            op = "1" if is_hi else "0.55"
            lbl_val = it.get("displayValue") or f"{v:g}{unit}"
            note_html = f'<div class="small-text" style="font-size:14px;">{esc(it.get("note", ""))}</div>' if it.get("note") else ""
            rows.append(
                f'<div style="display:flex;flex-direction:column;gap:6px;">'
                f'<div style="display:flex;justify-content:space-between;align-items:baseline;">'
                f'<span style="font-size:19px;font-weight:{"700" if is_hi else "500"};color:var(--ink);">{esc(it.get("label", ""))}</span>'
                f'<span class="mono" style="font-size:19px;font-weight:700;color:{col};">{esc(lbl_val)}</span>'
                f'</div>'
                f'<div style="height:22px;width:100%;background:var(--rule);border-radius:4px;overflow:hidden;">'
                f'<div style="height:100%;width:{pct:.1f}%;background:{col};opacity:{op};border-radius:4px;"></div>'
                f'</div>'
                f'{note_html}'
                f'</div>'
            )
        chart_html = f'<div style="display:flex;flex-direction:column;gap:18px;justify-content:center;height:100%;">{"".join(rows)}</div>'

    if not insights:
        return chart_html

    ins_cards = "".join(
        f'<div class="{"panel-accent" if i == 0 else "panel"}" style="display:flex;flex-direction:column;gap:6px;">'
        f'<div class="kicker" style="color:inherit;opacity:0.82;">{esc(ins.get("label", f"Key Takeaway {i+1}"))}</div>'
        f'<div style="font-size:20px;line-height:1.42;font-weight:600;">{esc_multiline(ins.get("text", ""))}</div>'
        f'</div>'
        for i, ins in enumerate(insights[:3])
    )
    return (
        f'<div style="display:flex;gap:44px;align-items:stretch;height:100%;">'
        f'<div style="flex:1;min-width:0;">{chart_html}</div>'
        f'<div style="width:420px;flex:none;display:flex;flex-direction:column;justify-content:center;gap:18px;">{ins_cards}</div>'
        f'</div>'
    )


# ---------------------------------------------------------------------------
# Expression 8: Visual Metaphor / Structural Diagram
# ---------------------------------------------------------------------------

def render_visual_metaphor(slide: dict[str, Any], base_dir: Path, out_dir: Path) -> str:
    diagram = slide.get("diagram", "layers")
    nodes = slide.get("nodes", [])
    takeaways = slide.get("takeaways", [])

    visual_html = ""
    if diagram == "funnel":
        count = max(1, len(nodes))
        rows = []
        for idx, n in enumerate(nodes):
            width_pct = 100 - (idx * (50 / max(1, count - 1))) if count > 1 else 90
            is_hi = bool(n.get("highlight"))
            bg = "var(--accent)" if is_hi else "var(--surface)"
            fg = "var(--contrast-text)" if is_hi else "var(--ink)"
            border = "none" if is_hi else "1.5px solid var(--rule)"
            f_det = f'<div style="font-size:15px;opacity:0.8;">{esc(n.get("detail", ""))}</div>' if n.get("detail") else ""
            rows.append(
                f'<div style="display:flex;justify-content:center;">'
                f'<div style="width:{width_pct:.0f}%;background:{bg};color:{fg};border:{border};border-radius:var(--radius);padding:16px 26px;display:flex;justify-content:space-between;align-items:center;gap:16px;">'
                f'<div><div style="font-size:20px;font-weight:700;">{esc(n.get("title", ""))}</div>'
                f'{f_det}</div>'
                f'<div class="mono" style="font-size:24px;font-weight:700;flex:none;">{esc(n.get("metric", ""))}</div>'
                f'</div></div>'
            )
        visual_html = f'<div style="display:flex;flex-direction:column;gap:14px;justify-content:center;height:100%;">{"".join(rows)}</div>'

    elif diagram == "iceberg":
        above = [n for n in nodes if n.get("zone") == "above"] or nodes[:2]
        below = [n for n in nodes if n.get("zone") == "below"] or nodes[2:]
        above_html = "".join(
            f'<div class="panel" style="flex:1;padding:18px 22px;"><div style="font-size:20px;font-weight:700;">{esc(n.get("title", ""))}</div>'
            f'<div class="small-text" style="margin-top:4px;">{esc_multiline(n.get("detail", ""))}</div></div>'
            for n in above
        )
        below_html = "".join(
            f'<div class="panel-accent" style="flex:1;padding:20px 22px;"><div style="font-size:20px;font-weight:700;">{esc(n.get("title", ""))}</div>'
            f'<div style="font-size:16px;opacity:0.88;margin-top:6px;">{esc_multiline(n.get("detail", ""))}</div></div>'
            for n in below
        )
        visual_html = (
            f'<div style="display:flex;flex-direction:column;justify-content:center;gap:18px;height:100%;">'
            f'<div class="kicker">{esc(slide.get("aboveLabel") or "Visible Surface")}</div>'
            f'<div style="display:flex;gap:20px;">{above_html}</div>'
            f'<div style="height:4px;background:var(--accent);border-radius:2px;margin:6px 0;"></div>'
            f'<div class="kicker">{esc(slide.get("belowLabel") or "Underlying Drivers")}</div>'
            f'<div style="display:flex;gap:20px;">{below_html}</div>'
            f'</div>'
        )

    elif diagram == "matrix":
        x_label = slide.get("xAxis", "Execution Speed →")
        y_label = slide.get("yAxis", "Strategic Impact ↑")
        quads = (nodes + [{}, {}, {}, {}])[:4]
        cells = []
        for idx, q in enumerate(quads):
            cls = "panel-accent" if q.get("highlight") else "panel"
            cells.append(
                f'<div class="{cls}" style="display:flex;flex-direction:column;justify-content:space-between;gap:8px;">'
                f'<div class="kicker" style="color:inherit;opacity:0.8;">{esc(q.get("tag", f"Q{idx+1}"))}</div>'
                f'<div style="font-family:var(--font-display);font-weight:var(--fw-display);font-size:24px;">{esc(q.get("title", ""))}</div>'
                f'<div style="font-size:17px;line-height:1.4;opacity:0.88;">{esc_multiline(q.get("detail", ""))}</div>'
                f'</div>'
            )
        visual_html = (
            f'<div style="display:flex;flex-direction:column;gap:12px;height:100%;">'
            f'<div class="mono" style="font-size:14px;color:var(--muted);">{esc(y_label)}</div>'
            f'<div style="flex:1;display:grid;grid-template-columns:1fr 1fr;grid-template-rows:1fr 1fr;gap:18px;">{"".join(cells)}</div>'
            f'<div class="mono" style="font-size:14px;color:var(--muted);text-align:right;">{esc(x_label)}</div>'
            f'</div>'
        )

    elif diagram == "flywheel":
        # Clean SVG ring + evenly spaced cards around the loop
        n_count = max(3, min(5, len(nodes)))
        use_nodes = nodes[:n_count]
        cx, cy, r = 340, 240, 145
        svg_arcs = (
            f'<svg width="680" height="480" viewBox="0 0 680 480" style="position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);">'
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="var(--accent)" stroke-width="5" stroke-dasharray="14 10" />'
            f'<circle cx="{cx}" cy="{cy}" r="54" fill="var(--accent-soft)" stroke="var(--accent)" stroke-width="2" />'
            f'</svg>'
        )
        positioned = []
        for idx, nd in enumerate(use_nodes):
            angle = -math.pi / 2 + (2 * math.pi * idx / n_count)
            px = 50 + 35 * math.cos(angle)
            py = 50 + 36 * math.sin(angle)
            nd_det = f'<div class="small-text" style="font-size:14px;margin-top:3px;">{esc(nd.get("detail", ""))}</div>' if nd.get("detail") else ""
            positioned.append(
                f'<div class="panel" style="position:absolute;left:{px:.1f}%;top:{py:.1f}%;transform:translate(-50%,-50%);width:240px;background:var(--surface);border:1.5px solid var(--rule);border-radius:var(--radius);padding:14px 16px;">'
                f'<div class="kicker">{idx+1:02d}</div>'
                f'<div style="font-size:18px;font-weight:700;margin-top:2px;">{esc(nd.get("title", ""))}</div>'
                f'{nd_det}'
                f'</div>'
            )
        center_lbl = (
            f'<div style="position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);text-align:center;font-family:var(--font-display);font-weight:var(--fw-display);font-size:20px;width:110px;color:var(--accent);">'
            f'{esc(slide.get("centerLabel") or "Flywheel")}</div>'
        )
        visual_html = f'<div style="position:relative;width:100%;height:100%;min-height:460px;">{svg_arcs}{center_lbl}{"".join(positioned)}</div>'

    elif diagram == "custom-image":
        img_src = resolve_img(slide.get("image"), base_dir, out_dir)
        ci_html = f'<img src="{esc(img_src)}" style="width:100%;height:100%;object-fit:cover;display:block;" alt="" />' if img_src else '<span class="muted">Visual metaphor image</span>'
        visual_html = (
            f'<div style="height:100%;border:1.5px solid var(--rule);border-radius:var(--radius);overflow:hidden;background:var(--surface);display:flex;align-items:center;justify-content:center;">'
            f'{ci_html}'
            f'</div>'
        )

    else:  # layers (architectural stack)
        rows = []
        for idx, n in enumerate(nodes):
            is_hi = bool(n.get("highlight"))
            cls = "panel-accent" if is_hi else "panel"
            rows.append(
                f'<div class="{cls}" style="display:flex;align-items:center;justify-content:space-between;gap:24px;padding:20px 28px;">'
                f'<div style="display:flex;align-items:center;gap:18px;">'
                f'<span class="mono" style="font-size:15px;font-weight:700;opacity:0.7;">L{len(nodes)-idx}</span>'
                f'<span style="font-family:var(--font-display);font-weight:var(--fw-display);font-size:24px;">{esc(n.get("title", ""))}</span>'
                f'</div>'
                f'<div style="font-size:18px;opacity:0.86;max-width:58%;text-align:right;">{esc_multiline(n.get("detail", ""))}</div>'
                f'</div>'
            )
        visual_html = f'<div style="display:flex;flex-direction:column;gap:14px;justify-content:center;height:100%;">{"".join(rows)}</div>'

    if not takeaways:
        return visual_html

    side_cards = "".join(
        f'<div class="panel" style="display:flex;flex-direction:column;gap:6px;">'
        f'<div class="kicker">{esc(t.get("label", ""))}</div>'
        f'<div class="body-text" style="font-size:18px;">{esc_multiline(t.get("text", ""))}</div>'
        f'</div>'
        for t in takeaways[:3]
    )
    return (
        f'<div style="display:flex;gap:40px;align-items:stretch;height:100%;">'
        f'<div style="flex:1;min-width:0;">{visual_html}</div>'
        f'<div style="width:400px;flex:none;display:flex;flex-direction:column;justify-content:center;gap:16px;">{side_cards}</div>'
        f'</div>'
    )


# ---------------------------------------------------------------------------
# Slide & Deck Dispatcher
# ---------------------------------------------------------------------------

EXPRESSIONS = {
    "cover",
    "section",
    "close",
    "hero-metric",
    "visual-contrast",
    "spotlight-zoom",
    "progressive-reveal",
    "editorial-spread",
    "data-story",
    "visual-metaphor",
}


def render_slide(
    slide: dict[str, Any],
    deck_meta: dict[str, Any],
    tone: dict[str, Any],
    page_index: int,
    total_pages: int,
    base_dir: Path,
    out_dir: Path,
) -> str:
    expr = slide.get("expression", "editorial-spread")
    if expr not in EXPRESSIONS:
        raise ValueError(f"Slide {page_index}: unsupported expression '{expr}'. Supported: {sorted(EXPRESSIONS)}")

    if expr in ("cover", "section", "close"):
        copy = dict(slide)
        copy.setdefault("variant", expr)
        return render_cover(copy, deck_meta, tone, base_dir, out_dir)

    if expr == "hero-metric":
        body = render_hero_metric(slide)
    elif expr == "visual-contrast":
        body = render_visual_contrast(slide, base_dir, out_dir)
    elif expr == "spotlight-zoom":
        body = render_spotlight_zoom(slide, base_dir, out_dir)
    elif expr == "progressive-reveal":
        body = render_progressive_reveal(slide, base_dir, out_dir)
    elif expr == "editorial-spread":
        body = render_editorial_spread(slide, base_dir, out_dir)
    elif expr == "data-story":
        body = render_data_story(slide)
    else:
        body = render_visual_metaphor(slide, base_dir, out_dir)

    return (
        f'<section class="slide" data-expression="{esc(expr)}">'
        f'{_render_header(slide)}'
        f'<div class="slide-body">{body}</div>'
        f'{_render_footer(slide, deck_meta, tone, page_index, total_pages)}'
        f'</section>'
    )


def render_html_deck(
    plan: dict[str, Any],
    tone: dict[str, Any],
    base_dir: Path,
    out_dir: Path,
) -> str:
    deck_meta = plan.get("deck", {})
    slides = plan.get("slides", [])
    if not slides:
        raise ValueError("Plan contains no slides")

    lang = deck_meta.get("lang", "en")
    title = deck_meta.get("title", "Redesigned Presentation")
    total = len(slides)
    css = build_tone_css(tone)
    rendered = "\n".join(
        render_slide(s, deck_meta, tone, idx, total, base_dir, out_dir)
        for idx, s in enumerate(slides, 1)
    )
    return (
        f'<!doctype html>\n<html lang="{esc(lang)}">\n<head>\n'
        f'<meta charset="utf-8" />\n'
        f'<meta name="viewport" content="width=device-width, initial-scale=1.0" />\n'
        f'<title>{esc(title)} — {esc(tone.get("name", "Custom Tone"))}</title>\n'
        f'<style>{css}</style>\n'
        f'</head>\n<body>\n<div class="deck">\n{rendered}\n</div>\n</body>\n</html>\n'
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Render a slide plan with one or more custom Tone Specs into PPTX-safe HTML.")
    parser.add_argument("--plan", required=True, help="Path to slide plan JSON")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--tone", help="Path to a single custom Tone Spec JSON")
    group.add_argument("--tones", help="Path to a JSON array (or {tones:[...]}) of custom Tone Specs for style exploration")
    parser.add_argument("--out", help="Output HTML file path (for --tone)")
    parser.add_argument("--out-dir", help="Output directory (for --tones; writes <tone-id>.html per tone)")
    args = parser.parse_args()

    plan_path = Path(args.plan).resolve()
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    base_dir = plan_path.parent

    if args.tone:
        if not args.out:
            raise SystemExit("--out is required with --tone")
        tone = json.loads(Path(args.tone).read_text(encoding="utf-8"))
        out_path = Path(args.out).resolve()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        warnings = validate_tone(tone)
        html_doc = render_html_deck(plan, tone, base_dir, out_path.parent)
        out_path.write_text(html_doc, encoding="utf-8")
        print(json.dumps({
            "output": str(out_path),
            "toneId": tone.get("id", "custom"),
            "slides": len(plan.get("slides", [])),
            "contrastWarnings": warnings,
        }, ensure_ascii=False, indent=2))
        return 0

    if not args.out_dir:
        raise SystemExit("--out-dir is required with --tones")
    raw_tones = json.loads(Path(args.tones).read_text(encoding="utf-8"))
    tones = raw_tones["tones"] if isinstance(raw_tones, dict) else raw_tones
    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    results = []
    for idx, tone in enumerate(tones, 1):
        tid = re.sub(r"[^a-zA-Z0-9_-]+", "-", str(tone.get("id") or f"direction-{idx}")).strip("-")
        out_file = out_dir / f"{tid}.html"
        warnings = validate_tone(tone)
        html_doc = render_html_deck(plan, tone, base_dir, out_dir)
        out_file.write_text(html_doc, encoding="utf-8")
        results.append({
            "toneId": tid,
            "name": tone.get("name", tid),
            "output": str(out_file),
            "slides": len(plan.get("slides", [])),
            "contrastWarnings": warnings,
        })
    print(json.dumps({"rendered": results}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
