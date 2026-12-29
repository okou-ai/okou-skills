"""Unit tests for slides-redesign bundled scripts."""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = REPO_ROOT / "slides-redesign" / "scripts"


def _load_module(name: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS_DIR / f"{name}.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


inspect_source = _load_module("inspect_source")
crop_detail = _load_module("crop_detail")
render_deck = _load_module("render_deck")
compose_board = _load_module("compose_board")


def _make_sample_pptx(path: Path) -> None:
    """Create a minimal valid PPTX with 2 visible slides, 1 hidden slide,
    a hidden shape, a table, a cached chart, speaker notes, and a tiny PNG."""
    tiny_png = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x04\x00\x00\x00\x02"
        b"\x08\x02\x00\x00\x00\xfd\xd4\x9a\x73\x00\x00\x00\x12IDATx\x9cc`f`"
        b"\x60\x60\x00\x00\x00\x18\x00\x01\x9e\x2e\xb3\x0e\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    pres_xml = """<?xml version="1.0" encoding="UTF-8"?>
<p:presentation xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"
                xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
  <p:sldIdLst>
    <p:sldId id="256" r:id="rId1"/>
    <p:sldId id="257" r:id="rId2"/>
    <p:sldId id="258" r:id="rId3"/>
  </p:sldIdLst>
  <p:sldSz cx="12192000" cy="6858000"/>
</p:presentation>"""
    pres_rels = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide1.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide2.xml"/>
  <Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide3.xml"/>
</Relationships>"""
    slide1 = """<?xml version="1.0" encoding="UTF-8"?>
<p:sld xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"
       xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
       xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
  <p:cSld><p:spTree>
    <p:sp>
      <p:nvSpPr><p:cNvPr id="2" name="Title"/><p:nvPr><p:ph type="title"/></p:nvPr></p:nvSpPr>
      <p:txBody><a:p><a:r><a:t>Q4 Conversion Review</a:t></a:r></a:p></p:txBody>
    </p:sp>
    <p:sp>
      <p:nvSpPr><p:cNvPr id="3" name="Secret" hidden="1"/><p:nvPr/></p:nvSpPr>
      <p:txBody><a:p><a:r><a:t>DO NOT LEAK HIDDEN SHAPE</a:t></a:r></a:p></p:txBody>
    </p:sp>
    <p:pic>
      <p:nvPicPr><p:cNvPr id="4" name="Screenshot"/><p:nvPr/></p:nvPicPr>
      <p:blipFill><a:blip r:embed="rIdImg"/><a:srcRect l="10000" t="0" r="0" b="0"/></p:blipFill>
    </p:pic>
  </p:spTree></p:cSld>
</p:sld>"""
    slide1_rels = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rIdImg" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/image1.png"/>
  <Relationship Id="rIdExt" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink" Target="https://example.com" TargetMode="External"/>
</Relationships>"""
    slide2_hidden = """<?xml version="1.0" encoding="UTF-8"?>
<p:sld show="0" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"
       xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">
  <p:cSld><p:spTree>
    <p:sp><p:nvSpPr><p:cNvPr id="2" name="T"/><p:nvPr/></p:nvSpPr>
      <p:txBody><a:p><a:r><a:t>HIDDEN SLIDE SECRET</a:t></a:r></a:p></p:txBody>
    </p:sp>
  </p:spTree></p:cSld>
</p:sld>"""
    slide3 = """<?xml version="1.0" encoding="UTF-8"?>
<p:sld xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"
       xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
       xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart"
       xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
  <p:cSld><p:spTree>
    <p:graphicFrame>
      <p:nvGraphicFramePr><p:cNvPr id="5" name="Tbl"/><p:nvPr/></p:nvGraphicFramePr>
      <a:graphic><a:graphicData><a:tbl>
        <a:tr><a:tc><a:txBody><a:p><a:r><a:t>Tier</a:t></a:r></a:p></a:txBody></a:tc>
              <a:tc><a:txBody><a:p><a:r><a:t>Lift</a:t></a:r></a:p></a:txBody></a:tc></a:tr>
        <a:tr><a:tc><a:txBody><a:p><a:r><a:t>SMB</a:t></a:r></a:p></a:txBody></a:tc>
              <a:tc><a:txBody><a:p><a:r><a:t>+21%</a:t></a:r></a:p></a:txBody></a:tc></a:tr>
      </a:tbl></a:graphicData></a:graphic>
    </p:graphicFrame>
    <p:graphicFrame>
      <p:nvGraphicFramePr><p:cNvPr id="6" name="Ch"/><p:nvPr/></p:nvGraphicFramePr>
      <a:graphic><a:graphicData><c:chart r:id="rIdChart"/></a:graphicData></a:graphic>
    </p:graphicFrame>
  </p:spTree></p:cSld>
</p:sld>"""
    slide3_rels = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rIdChart" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/chart" Target="../charts/chart1.xml"/>
</Relationships>"""
    chart1 = """<?xml version="1.0" encoding="UTF-8"?>
<c:chartSpace xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart"
              xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">
  <c:chart>
    <c:title><c:tx><c:rich><a:p><a:r><a:t>Weekly Signups</a:t></a:r></a:p></c:rich></c:tx></c:title>
    <c:plotArea>
      <c:barChart>
        <c:ser>
          <c:tx><c:strRef><c:strCache><c:pt idx="0"><c:v>Q4</c:v></c:pt></c:strCache></c:strRef></c:tx>
          <c:cat><c:strRef><c:strCache>
            <c:pt idx="0"><c:v>W1</c:v></c:pt>
            <c:pt idx="1"><c:v>W2</c:v></c:pt>
          </c:strCache></c:strRef></c:cat>
          <c:val><c:numRef><c:numCache>
            <c:pt idx="0"><c:v>120</c:v></c:pt>
            <c:pt idx="1"><c:v>185</c:v></c:pt>
          </c:numCache></c:numRef></c:val>
        </c:ser>
      </c:barChart>
    </c:plotArea>
  </c:chart>
</c:chartSpace>"""

    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("ppt/presentation.xml", pres_xml)
        zf.writestr("ppt/_rels/presentation.xml.rels", pres_rels)
        zf.writestr("ppt/slides/slide1.xml", slide1)
        zf.writestr("ppt/slides/_rels/slide1.xml.rels", slide1_rels)
        zf.writestr("ppt/slides/slide2.xml", slide2_hidden)
        zf.writestr("ppt/slides/slide3.xml", slide3)
        zf.writestr("ppt/slides/_rels/slide3.xml.rels", slide3_rels)
        zf.writestr("ppt/charts/chart1.xml", chart1)
        zf.writestr("ppt/media/image1.png", tiny_png)


SAMPLE_TONE_A = {
    "id": "warm-editorial",
    "name": "Warm Editorial",
    "tagline": "Serif authority on warm paper",
    "palette": {
        "bg": "#F6F2EA",
        "bgAlt": "#1D242B",
        "bgAltInk": "#F6F2EA",
        "surface": "#EFE9DC",
        "surfaceAlt": "#FAF7F1",
        "ink": "#1C1B19",
        "muted": "#5C574F",
        "accent": "#B84227",
        "accentSoft": "rgba(184, 66, 39, 0.11)",
        "contrastText": "#FFFFFF",
        "rule": "rgba(28, 27, 25, 0.16)",
    },
    "typography": {
        "displayFont": "Noto Serif Display",
        "bodyFont": "Lato",
        "monoFont": "Noto Sans Mono",
        "displayWeight": 700,
        "eyebrowStyle": "rule-prefix",
    },
    "character": {
        "surfaceStyle": "editorial-rules",
        "coverStyle": "editorial",
        "radius": "0px",
        "accentBar": "none",
        "chromeStyle": "editorial",
    },
}

SAMPLE_TONE_B = {
    "id": "obsidian-signal",
    "name": "Obsidian Signal",
    "tagline": "High-contrast dark keynote with amber focus",
    "palette": {
        "bg": "#11151E",
        "bgAlt": "#182030",
        "bgAltInk": "#F3F6FA",
        "surface": "#19202E",
        "surfaceAlt": "#202A3D",
        "ink": "#F3F6FA",
        "muted": "#9AA6BC",
        "accent": "#F59E0B",
        "accentSoft": "rgba(245, 158, 11, 0.15)",
        "contrastText": "#11151E",
        "rule": "rgba(243, 246, 250, 0.14)",
    },
    "typography": {
        "displayFont": "Lato",
        "bodyFont": "Noto Sans",
        "monoFont": "Noto Sans Mono",
        "displayWeight": 900,
        "eyebrowStyle": "mono-tag",
    },
    "character": {
        "surfaceStyle": "dark-luminous",
        "coverStyle": "asymmetric",
        "radius": "12px",
        "accentBar": "top",
        "chromeStyle": "index",
    },
}


class InspectSourceTests(unittest.TestCase):
    def test_inspect_pptx_skips_hidden_and_extracts_all_parts(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            pptx_file = tmp_path / "ugly.pptx"
            _make_sample_pptx(pptx_file)
            out_dir = tmp_path / "work"

            data = inspect_source.inspect_pptx(pptx_file, out_dir)
            self.assertEqual(data["slideCount"], 2)
            self.assertEqual(data["skippedHiddenSlides"], 1)

            s1 = data["slides"][0]
            self.assertEqual(s1["title"], "Q4 Conversion Review")
            all_text = json.dumps(data)
            self.assertNotIn("DO NOT LEAK HIDDEN SHAPE", all_text)
            self.assertNotIn("HIDDEN SLIDE SECRET", all_text)
            self.assertEqual(len(s1["images"]), 1)
            self.assertEqual(s1["images"][0]["width"], 4)
            self.assertEqual(s1["images"][0]["height"], 2)
            self.assertEqual(s1["images"][0]["crop"], {"l": 0.1, "t": 0.0, "r": 0.0, "b": 0.0})
            self.assertTrue((out_dir / s1["images"][0]["path"]).exists())

            s2 = data["slides"][1]
            self.assertEqual(s2["tables"][0], [["Tier", "Lift"], ["SMB", "+21%"]])
            self.assertEqual(s2["charts"][0]["title"], "Weekly Signups")
            self.assertEqual(s2["charts"][0]["categories"], ["W1", "W2"])
            self.assertEqual(s2["charts"][0]["series"][0]["values"], [120, 185])

    def test_rejects_doctype_xml(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad_pptx = Path(tmp) / "xxe.pptx"
            with zipfile.ZipFile(bad_pptx, "w") as zf:
                zf.writestr("ppt/presentation.xml", '<!DOCTYPE foo [<!ENTITY x "y">]><p/>')
            with self.assertRaises(ValueError):
                inspect_source.inspect_pptx(bad_pptx, Path(tmp) / "out")


class RenderDeckTests(unittest.TestCase):
    def test_contrast_validation(self):
        self.assertEqual(render_deck.validate_tone(SAMPLE_TONE_A), [])
        self.assertEqual(render_deck.validate_tone(SAMPLE_TONE_B), [])
        bad_tone = {"palette": {"bg": "#FFFFFF", "ink": "#CCCCCC", "muted": "#DDDDDD", "accent": "#EEEEEE", "contrastText": "#FFFFFF"}}
        warnings = render_deck.validate_tone(bad_tone)
        self.assertTrue(len(warnings) >= 3)

    def test_all_eight_expressions_and_multi_tone_rendering(self):
        plan = {
            "deck": {"title": "Test Redesign", "footer": "Confidential", "date": "2026"},
            "slides": [
                {"expression": "cover", "eyebrow": "REVIEW", "headline": "Main Title", "subhead": "Subtitle", "meta": [{"label": "Team", "value": "Product"}]},
                {
                    "expression": "hero-metric",
                    "headline": "Activation surged",
                    "metric": {"value": "84.2", "unit": "%", "delta": "+21 pp", "context": "Within 48h", "caveat": "n=18,420"},
                    "breakdown": [
                        {"label": "SMB", "value": "88%", "share": 88, "detail": "Top gain", "highlight": True},
                        {"label": "Mid", "value": "79%", "share": 79, "detail": "Steady"},
                    ],
                },
                {
                    "expression": "visual-contrast",
                    "mode": "split",
                    "headline": "Old vs New",
                    "left": {"title": "Old", "points": [{"criterion": "Lag", "value": "6h"}]},
                    "right": {"title": "New", "points": [{"criterion": "Lag", "value": "40ms"}]},
                    "takeaway": "Zero reconciliation tickets",
                },
                {
                    "expression": "visual-contrast",
                    "mode": "table",
                    "headline": "Pricing Matrix",
                    "table": {"headers": ["Plan", "Cost"], "rows": [["Starter", "$10"], ["Pro", "$40"]], "highlightRow": 1},
                },
                {
                    "expression": "spotlight-zoom",
                    "headline": "Checkout CTA missed",
                    "sourceImage": "orig.png",
                    "cropImage": "crop.png",
                    "sourceAspect": 1.7778,
                    "region": {"x": 0.5, "y": 0.5, "w": 0.4, "h": 0.35},
                    "callouts": [{"label": "CTA", "detail": "Below fold"}],
                },
                {
                    "expression": "progressive-reveal",
                    "headline": "Step 2 Shadow Read",
                    "steps": [{"title": "Dual Write"}, {"title": "Shadow Read", "metric": "99.9%"}, {"title": "Cutover"}],
                    "activeStep": 1,
                    "focusPoints": ["Zero latency penalty"],
                },
                {
                    "expression": "editorial-spread",
                    "headline": "Why teams keep spreadsheets",
                    "pullQuote": "We need lineage, not magic.",
                    "attribution": "VP Finance",
                    "paragraphs": ["Paragraph one.", "Paragraph two."],
                    "marginNotes": [{"label": "Sample", "value": "19 controllers"}],
                },
                {
                    "expression": "data-story",
                    "chartType": "hbar",
                    "headline": "Ticket Drivers",
                    "unit": "%",
                    "highlightIndex": 0,
                    "items": [{"label": "SSO", "value": 44}, {"label": "CSV", "value": 27}],
                    "insights": [{"label": "Lever", "text": "30-day alerts"}],
                },
                {
                    "expression": "visual-metaphor",
                    "diagram": "funnel",
                    "headline": "Activation Funnel",
                    "nodes": [{"title": "Visit", "metric": "10k"}, {"title": "Active", "metric": "2.4k", "highlight": True}],
                },
                {
                    "expression": "visual-metaphor",
                    "diagram": "flywheel",
                    "headline": "Growth Loop",
                    "centerLabel": "Loop",
                    "nodes": [{"title": "A"}, {"title": "B"}, {"title": "C"}],
                },
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            html_a = render_deck.render_html_deck(plan, SAMPLE_TONE_A, tmp_path, tmp_path)
            html_b = render_deck.render_html_deck(plan, SAMPLE_TONE_B, tmp_path, tmp_path)

            self.assertIn("84.2", html_a)
            self.assertIn("n=18,420", html_a)
            self.assertIn("<table class=\"clean-table\">", html_a)
            self.assertIn("left:50.00%;top:50.00%;width:40.00%;height:35.00%", html_a)
            self.assertIn("Warm Editorial", html_a)
            self.assertIn("Obsidian Signal", html_b)
            # Same content plan rendered into two genuinely distinct visual systems
            self.assertIn("#F6F2EA", html_a)
            self.assertIn("#11151E", html_b)
            self.assertIn("--anchor-bg:", html_a)
            self.assertIn("--accent2:", html_a)
            self.assertIn("slide-bleed", html_a)
            self.assertNotEqual(html_a, html_b)


class CropAndBoardTests(unittest.TestCase):
    def test_crop_detail_if_ffmpeg_available(self):
        if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
            self.skipTest("ffmpeg/ffprobe unavailable")
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            src = tmp_path / "src.png"
            out = tmp_path / "crop.png"
            subprocess.run(
                ["ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=navy:s=400x200", "-frames:v", "1", str(src)],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            meta = crop_detail.crop_image(src, out, region=(0.25, 0.25, 0.5, 0.5))
            self.assertTrue(out.exists())
            self.assertEqual(meta["sourceWidth"], 400)
            self.assertEqual(meta["sourceHeight"], 200)
            self.assertEqual(meta["cropWidth"], 200)
            self.assertEqual(meta["cropHeight"], 100)
            self.assertEqual(meta["sourceAspect"], 2.0)

    def test_compose_explore_and_compare_boards(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            p1 = tmp_path / "page-001.png"
            p1.write_bytes(b"fake")
            manifest = {
                "title": "Explore Test",
                "originals": [{"label": "Slide 1", "image": str(p1)}],
                "directions": [
                    {"id": "d1", "name": "Warm Editorial", "tagline": "Paper & serif", "swatches": ["#F6F2EA", "#B84227"], "images": [str(p1)]},
                    {"id": "d2", "name": "Obsidian Signal", "tagline": "Dark keynote", "swatches": ["#11151E", "#F59E0B"], "images": [str(p1)]},
                ],
            }
            doc, w, h = compose_board.build_explore_html(manifest, tmp_path, tmp_path)
            self.assertIn("Warm Editorial", doc)
            self.assertIn("Obsidian Signal", doc)
            self.assertGreater(w, 800)
            self.assertGreater(h, 600)

            cdoc, cw, ch = compose_board.build_compare_html([p1], [p1], tmp_path, "Before After")
            self.assertIn("BEFORE → AFTER", cdoc)
            self.assertGreater(cw, 800)
            self.assertGreater(ch, 300)


if __name__ == "__main__":
    unittest.main()
