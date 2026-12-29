#!/usr/bin/env python3
"""Inspect an uploaded presentation (.pptx, .pdf, .ppt, or slide images).

Pure Python standard library. For .pptx files, extracts ordered slide text,
tables, cached chart series, speaker notes, and embedded raster media while
skipping hidden slides, hidden shapes, and external relationships.
"""

from __future__ import annotations

import argparse
import json
import os
import posixpath
import struct
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

MAX_XML_BYTES = 32 * 1024 * 1024
MAX_MEDIA_BYTES = 64 * 1024 * 1024
RASTER_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tif", ".tiff"}


def _read_xml(archive: zipfile.ZipFile, member: str) -> ET.Element:
    info = archive.getinfo(member)
    if info.file_size > MAX_XML_BYTES:
        raise ValueError(f"Oversized XML member: {member} ({info.file_size} bytes)")
    raw = archive.read(member)
    if b"<!DOCTYPE" in raw.upper().replace(b"\x00", b""):
        raise ValueError(f"Rejected XML with DOCTYPE declaration: {member}")
    return ET.fromstring(raw)


def _safe_norm(base_dir: str, target: str) -> str | None:
    if not target or target.startswith("/") or "://" in target:
        return None
    joined = posixpath.normpath(posixpath.join(base_dir, target))
    if joined.startswith("../") or joined == "..":
        return None
    return joined.lstrip("/")


def _relationships(archive: zipfile.ZipFile, members: set[str], part: str) -> dict[str, str]:
    folder, name = posixpath.split(part)
    rels_path = posixpath.join(folder, "_rels", f"{name}.rels") if folder else posixpath.join("_rels", f"{name}.rels")
    if rels_path not in members:
        return {}
    root = _read_xml(archive, rels_path)
    out: dict[str, str] = {}
    for rel in root:
        if rel.get("TargetMode", "Internal") != "Internal":
            continue
        rid = rel.get("Id")
        resolved = _safe_norm(folder, rel.get("Target", ""))
        if rid and resolved and resolved in members:
            out[rid] = resolved
    return out


def _attr_by_suffix(elem: ET.Element, suffix: str) -> str | None:
    for key, val in elem.attrib.items():
        if key.endswith("}" + suffix):
            return val
    return elem.attrib.get(suffix)


def _is_hidden_shape(elem: ET.Element) -> bool:
    for tag in ("nvSpPr", "nvPicPr", "nvGraphicFramePr", "nvGrpSpPr", "nvCxnSpPr"):
        nv = elem.find(f"./{{*}}{tag}")
        if nv is not None:
            c_nv = nv.find("./{*}cNvPr")
            if c_nv is not None and c_nv.get("hidden") in ("1", "true", "True"):
                return True
    return False


def _placeholder_type(shape: ET.Element) -> str | None:
    nv = shape.find("./{*}nvSpPr")
    if nv is None:
        return None
    ph = nv.find("./{*}nvPr/{*}ph")
    return ph.get("type") if ph is not None else None


def _extract_paragraphs(tx_body: ET.Element) -> list[str]:
    lines: list[str] = []
    for p in tx_body.findall("./{*}p"):
        parts: list[str] = []
        for node in p.iter():
            if node.tag.endswith("}t") and node.text:
                parts.append(node.text)
            elif node.tag.endswith("}br"):
                parts.append("\n")
        line = "".join(parts).strip()
        if line:
            lines.append(line)
    return lines


def _extract_table(tbl: ET.Element) -> list[list[str]]:
    rows: list[list[str]] = []
    for tr in tbl.findall("./{*}tr"):
        row: list[str] = []
        for tc in tr.findall("./{*}tc"):
            tx = tc.find("./{*}txBody")
            cell_text = "\n".join(_extract_paragraphs(tx)) if tx is not None else ""
            row.append(cell_text)
        if any(c.strip() for c in row):
            rows.append(row)
    return rows


def _extract_cache_values(cache_elem: ET.Element | None) -> list[str]:
    if cache_elem is None:
        return []
    pts: list[tuple[int, str]] = []
    for pt in cache_elem.findall("./{*}pt"):
        idx = int(pt.get("idx", "0"))
        v = pt.find("./{*}v")
        pts.append((idx, (v.text or "").strip() if v is not None else ""))
    pts.sort(key=lambda item: item[0])
    return [val for _, val in pts]


def _extract_chart(archive: zipfile.ZipFile, chart_part: str) -> dict:
    root = _read_xml(archive, chart_part)
    title_parts = [t.text.strip() for t in root.findall(".//{*}title//{*}t") if t.text and t.text.strip()]
    chart_title = " ".join(title_parts)

    plot_area = root.find(".//{*}plotArea")
    chart_type = "unknown"
    categories: list[str] = []
    series_list: list[dict] = []

    if plot_area is not None:
        for child in plot_area:
            local = child.tag.split("}")[-1]
            if local.endswith("Chart"):
                chart_type = local
                for ser in child.findall("./{*}ser"):
                    name_v = ser.find(".//{*}tx//{*}v")
                    ser_name = (name_v.text or "").strip() if name_v is not None else ""
                    if not categories:
                        cat_cache = ser.find("./{*}cat/{*}strRef/{*}strCache")
                        if cat_cache is None:
                            cat_cache = ser.find("./{*}cat/{*}numRef/{*}numCache")
                        categories = _extract_cache_values(cat_cache)
                    val_cache = ser.find("./{*}val/{*}numRef/{*}numCache")
                    if val_cache is None:
                        val_cache = ser.find("./{*}yVal/{*}numRef/{*}numCache")
                    raw_vals = _extract_cache_values(val_cache)
                    parsed_vals: list[float | str] = []
                    for rv in raw_vals:
                        try:
                            num = float(rv)
                            parsed_vals.append(int(num) if num.is_integer() else num)
                        except ValueError:
                            parsed_vals.append(rv)
                    series_list.append({"name": ser_name, "values": parsed_vals})
                break

    return {
        "title": chart_title,
        "type": chart_type,
        "categories": categories,
        "series": series_list,
    }


def _probe_image_size(data: bytes) -> tuple[int, int] | None:
    if data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) >= 24:
        w, h = struct.unpack(">II", data[16:24])
        return (w, h)
    if data[:2] == b"\xff\xd8":
        i = 2
        while i + 9 < len(data):
            if data[i] != 0xFF:
                break
            marker = data[i + 1]
            i += 2
            if marker in (0xD8, 0xD9, 0x01) or (0xD0 <= marker <= 0xD7):
                continue
            if i + 2 > len(data):
                break
            seg_len = struct.unpack(">H", data[i : i + 2])[0]
            if marker in (0xC0, 0xC1, 0xC2, 0xC3) and i + 7 <= len(data):
                h, w = struct.unpack(">HH", data[i + 3 : i + 7])
                return (w, h)
            i += seg_len
    return None


def _extract_src_rect(pic: ET.Element) -> dict | None:
    src_rect = pic.find("./{*}blipFill/{*}srcRect")
    if src_rect is None:
        return None
    rect = {}
    for side in ("l", "t", "r", "b"):
        raw = src_rect.get(side)
        if raw is not None:
            try:
                rect[side] = round(int(raw) / 100000.0, 4)
            except ValueError:
                pass
    return rect or None


def inspect_pptx(pptx_path: Path, out_dir: Path) -> dict:
    media_dir = out_dir / "media"
    media_dir.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(pptx_path, "r") as archive:
        members = set(archive.namelist())
        if "ppt/presentation.xml" not in members:
            raise ValueError("Invalid PPTX: missing ppt/presentation.xml")

        pres_xml = _read_xml(archive, "ppt/presentation.xml")
        pres_rels = _relationships(archive, members, "ppt/presentation.xml")

        sld_sz = pres_xml.find("./{*}sldSz")
        slide_size = None
        if sld_sz is not None:
            try:
                cx = int(sld_sz.get("cx", "0"))
                cy = int(sld_sz.get("cy", "0"))
                if cx > 0 and cy > 0:
                    slide_size = {
                        "widthInches": round(cx / 914400.0, 3),
                        "heightInches": round(cy / 914400.0, 3),
                        "aspectRatio": round(cx / cy, 4),
                    }
            except ValueError:
                pass

        slides_out: list[dict] = []
        hidden_count = 0
        slide_num = 0

        for sld_id in pres_xml.findall(".//{*}sldIdLst/{*}sldId"):
            rid = _attr_by_suffix(sld_id, "id")
            if not rid or rid not in pres_rels:
                continue
            slide_part = pres_rels[rid]
            slide_xml = _read_xml(archive, slide_part)
            if slide_xml.get("show") in ("0", "false", "False"):
                hidden_count += 1
                continue

            slide_num += 1
            slide_rels = _relationships(archive, members, slide_part)

            title = ""
            text_blocks: list[dict] = []
            tables: list[list[list[str]]] = []
            charts: list[dict] = []
            images: list[dict] = []
            img_idx = 0

            def walk_tree(parent: ET.Element) -> None:
                nonlocal title, img_idx
                for child in parent:
                    local = child.tag.split("}")[-1]
                    if _is_hidden_shape(child):
                        continue
                    if local == "grpSp":
                        walk_tree(child)
                    elif local == "sp":
                        tx = child.find("./{*}txBody")
                        if tx is not None:
                            lines = _extract_paragraphs(tx)
                            if lines:
                                ph = _placeholder_type(child)
                                if not title and ph in ("title", "ctrTitle"):
                                    title = " ".join(lines)
                                text_blocks.append({"role": ph or "body", "lines": lines})
                    elif local == "pic":
                        blip = child.find(".//{*}blip")
                        if blip is not None:
                            embed = _attr_by_suffix(blip, "embed")
                            if embed and embed in slide_rels:
                                media_member = slide_rels[embed]
                                ext = posixpath.splitext(media_member)[1].lower()
                                info = archive.getinfo(media_member)
                                if ext in RASTER_EXTS and info.file_size <= MAX_MEDIA_BYTES:
                                    raw = archive.read(media_member)
                                    img_idx += 1
                                    out_name = f"slide-{slide_num:02d}-img-{img_idx:02d}{ext}"
                                    out_file = media_dir / out_name
                                    out_file.write_bytes(raw)
                                    dims = _probe_image_size(raw)
                                    entry = {
                                        "path": str(Path("media") / out_name),
                                        "bytes": len(raw),
                                        "crop": _extract_src_rect(child),
                                    }
                                    if dims:
                                        entry["width"], entry["height"] = dims
                                        entry["aspectRatio"] = round(dims[0] / dims[1], 4)
                                    images.append(entry)
                    elif local == "graphicFrame":
                        tbl = child.find(".//{*}tbl")
                        if tbl is not None:
                            rows = _extract_table(tbl)
                            if rows:
                                tables.append(rows)
                        chart_el = child.find(".//{*}chart")
                        if chart_el is not None:
                            c_rid = _attr_by_suffix(chart_el, "id")
                            if c_rid and c_rid in slide_rels:
                                charts.append(_extract_chart(archive, slide_rels[c_rid]))

            sp_tree = slide_xml.find("./{*}cSld/{*}spTree")
            if sp_tree is not None:
                walk_tree(sp_tree)

            if not title and text_blocks:
                title = text_blocks[0]["lines"][0]

            speaker_notes: list[str] = []
            for target in slide_rels.values():
                if "/notesSlides/" in target or target.startswith("ppt/notesSlides/"):
                    try:
                        n_xml = _read_xml(archive, target)
                        for sp in n_xml.findall(".//{*}sp"):
                            if _placeholder_type(sp) == "body":
                                tx = sp.find("./{*}txBody")
                                if tx is not None:
                                    speaker_notes.extend(_extract_paragraphs(tx))
                    except Exception:
                        pass

            word_count = sum(len(line.split()) for blk in text_blocks for line in blk["lines"])
            char_count = sum(len(line) for blk in text_blocks for line in blk["lines"])

            slides_out.append({
                "index": slide_num,
                "sourcePart": slide_part,
                "title": title,
                "textBlocks": text_blocks,
                "tables": tables,
                "charts": charts,
                "images": images,
                "speakerNotes": speaker_notes,
                "stats": {
                    "blocks": len(text_blocks),
                    "words": word_count,
                    "chars": char_count,
                    "tables": len(tables),
                    "charts": len(charts),
                    "images": len(images),
                },
            })

    return {
        "sourceFile": str(pptx_path.resolve()),
        "sourceType": "pptx",
        "slideSize": slide_size,
        "slideCount": len(slides_out),
        "skippedHiddenSlides": hidden_count,
        "slides": slides_out,
    }


def inspect_generic(input_path: Path) -> dict:
    ext = input_path.suffix.lower().lstrip(".") if input_path.is_file() else "images"
    pages = []
    if input_path.is_dir():
        for idx, p in enumerate(sorted(input_path.iterdir()), 1):
            if p.suffix.lower() in RASTER_EXTS:
                pages.append({"index": idx, "image": str(p.resolve())})
    return {
        "sourceFile": str(input_path.resolve()),
        "sourceType": ext,
        "slideCount": len(pages) if pages else None,
        "note": "Render ordered page PNGs with `okou presentation screenshot --input <source> --out <work-dir>/originals` and inspect both visual slides and extracted text.",
        "pages": pages,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Inspect an uploaded presentation and extract structured content + media.")
    parser.add_argument("input", help="Path to uploaded .pptx, .pdf, .ppt, or directory of slide images")
    parser.add_argument("--out", required=True, help="Working directory where source.json and media/ are written")
    args = parser.parse_args()

    in_path = Path(args.input)
    if not in_path.exists():
        raise SystemExit(f"Input not found: {in_path}")

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    if in_path.is_file() and in_path.suffix.lower() == ".pptx":
        result = inspect_pptx(in_path, out_dir)
    else:
        result = inspect_generic(in_path)

    out_json = out_dir / "source.json"
    out_json.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    summary = {
        "sourceJson": str(out_json),
        "sourceType": result["sourceType"],
        "slideCount": result.get("slideCount"),
        "skippedHiddenSlides": result.get("skippedHiddenSlides", 0),
        "extractedImages": sum(len(s.get("images", [])) for s in result.get("slides", [])),
    }
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
