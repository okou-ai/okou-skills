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
lint_deck = _load_module("lint_deck")
compose_board = _load_module("compose_board")


def _make_sample_pptx(path: Path) -> None:
    """Create a minimal valid PPTX with 2 visible slides, 1 hidden slide,
    a hidden shape, a table, a cached chart, and a tiny PNG."""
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


class LintDeckTests(unittest.TestCase):
    def test_lint_passes_clean_deck_and_flags_issues(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            img = tmp_path / "ok.png"
            img.write_bytes(b"png")

            clean = tmp_path / "clean.html"
            clean.write_text(
                """<!doctype html><html><head><style>
                :root { --bg: #F4EFE6; --ink: #16211F; --muted: #53635E; --anchor-bg: #122923; --anchor-ink: #F4EFE6; --accent: #D45D2F; --contrast-text: #FFFFFF; }
                .slide { width: 1600px; height: 900px; }
                </style></head><body><section class="slide"><img src="ok.png" /></section></body></html>""",
                encoding="utf-8",
            )
            rep = lint_deck.lint_html_deck(clean)
            self.assertTrue(rep["ok"])
            self.assertEqual(rep["slides"], 1)
            self.assertEqual(rep["warnings"], [])

            bad = tmp_path / "bad.html"
            bad.write_text(
                """<!doctype html><html><head><style>
                :root { --bg: #FFFFFF; --ink: #DDDDDD; --muted: #999999; }
                .card { backdrop-filter: blur(8px); border-left: 4px solid #3b82f6; }
                .grad { -webkit-background-clip: text; font-size: 9px; }
                .sub { font-size: 13.5px; }
                </style></head><body><section class="slide"><div style="opacity:0.5"><img src="missing.png" />🚀 Introducing</div><svg><line stroke-dasharray="4 4" /><text>x</text></svg></section></body></html>""",
                encoding="utf-8",
            )
            bad_rep = lint_deck.lint_html_deck(bad)
            self.assertFalse(bad_rep["ok"])
            self.assertTrue(any("missing.png" in e for e in bad_rep["errors"]))
            self.assertTrue(any("backdrop-filter" in w for w in bad_rep["warnings"]))
            self.assertTrue(any("background-clip-text" in w for w in bad_rep["warnings"]))
            self.assertTrue(any("border-left" in w for w in bad_rep["warnings"]))
            self.assertTrue(any("unreadable tiny font-size" in w for w in bad_rep["warnings"]))
            self.assertTrue(any("fractional pixel font-size" in w for w in bad_rep["warnings"]))
            self.assertTrue(any("emoji" in w for w in bad_rep["warnings"]))
            self.assertTrue(any("opacity" in w for w in bad_rep["warnings"]))
            self.assertTrue(any("Low contrast (--ink vs --bg)" in w for w in bad_rep["warnings"]))
            self.assertTrue(any("Low contrast (--muted vs --bg)" in w for w in bad_rep["warnings"]))
            self.assertTrue(any("<text> inside <svg>" in w for w in bad_rep["warnings"]))
            self.assertTrue(any("stroke-dasharray" in w for w in bad_rep["warnings"]))


class CropAndBoardTests(unittest.TestCase):
    def test_crop_detail_and_spotlight_overview_if_ffmpeg_available(self):
        if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
            self.skipTest("ffmpeg/ffprobe unavailable")
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            src = tmp_path / "src.png"
            out = tmp_path / "crop.png"
            spot = tmp_path / "spot.png"
            subprocess.run(
                ["ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=navy:s=400x200", "-frames:v", "1", str(src)],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            meta = crop_detail.crop_image(
                src,
                out,
                region=(0.25, 0.25, 0.5, 0.5),
                spotlight_out=spot,
                border_color="#D45D2F",
            )
            self.assertTrue(out.exists())
            self.assertTrue(spot.exists())
            self.assertEqual(meta["sourceWidth"], 400)
            self.assertEqual(meta["sourceHeight"], 200)
            self.assertEqual(meta["cropWidth"], 200)
            self.assertEqual(meta["cropHeight"], 100)
            self.assertEqual(meta["sourceAspect"], 2.0)
            self.assertEqual(meta["spotlightImage"], str(spot))

    def test_compose_explore_and_compare_boards(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            p1 = tmp_path / "page-001.png"
            p1.write_bytes(b"fake")
            manifest = {
                "title": "Explore Test",
                "originals": [{"label": "Slide 1", "image": str(p1)}],
                "directions": [
                    {"id": "d1", "name": "Tactile Editorial", "tagline": "Sunlit travertine & pine", "swatches": ["#122923", "#D45D2F"], "images": [str(p1)]},
                    {"id": "d2", "name": "Swiss Poster", "tagline": "Bold exhibition type", "swatches": ["#141518", "#DC3824"], "images": [str(p1)]},
                ],
            }
            doc, w, h = compose_board.build_explore_html(manifest, tmp_path, tmp_path)
            self.assertIn("Tactile Editorial", doc)
            self.assertIn("Swiss Poster", doc)
            self.assertGreater(w, 800)
            self.assertGreater(h, 600)

            cdoc, cw, ch = compose_board.build_compare_html([p1], [p1], tmp_path, "Before After")
            self.assertIn("BEFORE → AFTER", cdoc)
            self.assertGreater(cw, 800)
            self.assertGreater(ch, 300)


if __name__ == "__main__":
    unittest.main()
