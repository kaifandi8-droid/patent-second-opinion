"""Cross-version review and native annotations via the public CLI."""
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "skills/patent-second-opinion/scripts/pso.py"
CASE = ROOT / "examples/offline-coldstore"
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


class FollowUpTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.out = Path(work.name)
        self.old = CASE / "reference/bundle.json"
        self.review = CASE / "author-revision/review.json"
        self.new = self.out / "returned.txt"
        self.new.write_text("改写后的权利要求\n本地报警。<script>bait</script>\n本地报警。", encoding="utf8")

    def run_task(self, command, folder, *params, ok=True):
        dest = self.out / folder
        result = subprocess.run([sys.executable, "-X", "utf8", str(CLI), command, "--bundle", str(self.old),
                                 "--review", str(self.review), "--out", str(dest), *map(str, params)],
                                capture_output=True, text=True, encoding="utf8")
        self.assertEqual(ok, result.returncode == 0, result.stderr or result.stdout)
        if not ok:
            self.assertNotIn("Traceback", result.stderr)
        return dest

    def diff(self, folder="first", *params, ok=True):
        return self.run_task("recheck", folder, "--revision", self.new, *params, ok=ok)

    def test_lost_text_never_closes_a_question(self):
        dest = self.diff()
        result = json.loads((dest/"changes.json").read_text(encoding="utf8"))
        self.assertEqual(result["findings"][0]["status"], "pending")
        self.assertIn("missing", {x["match"] for x in result["findings"][0]["anchors"]})
        page = (dest/"index.html").read_text(encoding="utf8")
        self.assertNotIn("<script>bait", page)
        self.assertIn("待确认", page)
        self.assertIn("现场报警", page)
        prior = json.loads(self.review.read_text("utf8"))
        self.assertEqual(result["prior_limitations"], prior["limitations"])
        import html
        for note in prior["limitations"]:
            self.assertIn(html.escape(note), page)
        self.assertIn("原稿 · 权利要求2", page)
        self.diff(ok=False)

    def test_explicit_response_binds_both_versions_and_current_evidence(self):
        f = self.diff()/"decisions.json"
        d = json.loads(f.read_text(encoding="utf8"))
        row = d["items"][0]
        row.update(status="addressed", reason="逐段确认本地报警", evidence=[])
        def save():
            f.write_text(json.dumps(d), encoding="utf8")
        save()
        self.diff("missing", "--decisions", f, ok=False)
        row["evidence"] = [{"block_id": "draft:p0002", "quote": "确凿不存在"}]
        save()
        self.diff("fake", "--decisions", f, ok=False)
        row["evidence"][0]["quote"] = "本地报警。"
        save()
        dest = self.diff("checked", "--decisions", f)
        self.assertIn("已回应", (dest/"index.html").read_text(encoding="utf8"))
        self.new.write_text("同一案件的另一版。", encoding="utf8")
        self.diff("stale", "--decisions", f, ok=False)

    def fixture(self, repeated=False, existing=False, story=None):
        sys.path.insert(0, str(CLI.parent))
        try:
            from word_export import PARTS, START, END, para
        finally:
            sys.path.pop(0)
        doc = json.loads(self.old.read_text("utf8"))["documents"][0]
        self.source = self.out / "source.docx"
        target = doc["blocks"][3]["text"]
        body = "".join(para(b["text"]) for b in doc["blocks"])
        body = body.replace("每个采样值", '每个</w:t></w:r><w:r><w:rPr><w:b/></w:rPr><w:t>采样值', 1)
        if story == "field":
            body += '<w:p><w:fldSimple w:instr="HYPERLINK"/></w:p>'
        if repeated:
            body = body.replace(target[-17:], target[-17:] + target, 1)
        with zipfile.ZipFile(self.source, "w") as z:
            for name, value in PARTS.items():
                z.writestr(name, value)
            z.writestr("word/document.xml", START + body + END)
            if story == "header":
                z.writestr("word/header1.xml", f'<w:hdr xmlns:w="{W[1:-1]}"><w:p><w:ins/></w:p></w:hdr>')
            if existing:
                z.writestr("word/comments.xml", "<comments/>")
        prep = self.out/"prep"
        subprocess.run([sys.executable, str(CLI), "prepare", "--draft", str(self.source), "--technical",
                        str(CASE/"technical.md"), "--case-id", "offline-coldstore", "--title", "教学",
                        "--synthetic", "--out", str(prep)], check=True, capture_output=True)
        self.old = prep/"bundle.json"
        review = json.loads(self.review.read_text("utf8"))
        review["bundle_sha256"] = json.loads(self.old.read_text("utf8"))["bundle_sha256"]
        self.review = self.out/"review.json"
        self.review.write_text(json.dumps(review), encoding="utf8")
        self.anchors = self.out/"anchors.json"
        anchor = next(a for a in review["findings"][0]["evidence"] if a["block_id"] == "draft:p0004")
        self.anchors.write_text(json.dumps({"F1":anchor}), encoding="utf8")
        return anchor["quote"]

    def annotate(self, ok=True):
        return self.run_task("annotate", "copy", "--draft", self.source, "--anchors", self.anchors, ok=ok)

    def test_native_range_exact_across_formatting_without_changing_body(self):
        quote = self.fixture()
        raw = self.source.read_bytes()
        out = self.annotate()
        self.assertEqual(raw, self.source.read_bytes())
        with zipfile.ZipFile(out/"annotated.docx") as changed, zipfile.ZipFile(self.source) as original:
            before = ET.fromstring(original.read("word/document.xml"))
            after = ET.fromstring(changed.read("word/document.xml"))
            self.assertEqual("".join(before.itertext()), "".join(after.itertext()))
            active, picked = False, ""
            for node in after.iter():
                if node.tag == W+"commentRangeStart":
                    active = True
                elif node.tag == W+"commentRangeEnd":
                    active = False
                elif active and node.tag == W+"t":
                    picked += node.text
            self.assertEqual(picked, quote)
            self.assertIsNotNone(after.find(".//"+W+"b"))
            comments = ET.fromstring(changed.read("word/comments.xml"))
            self.assertEqual(len(comments), 1)
            self.assertIn("现场报警", "".join(comments.itertext()))
            self.assertNotIn("低优先级", "".join(comments.itertext()))
        self.annotate(ok=False)

    def test_duplicate_phrase_is_not_guessed(self):
        self.fixture(repeated=True)
        self.annotate(ok=False)
        self.assertFalse((self.out/"copy/annotated.docx").exists())

    def test_protect_preexisting_comments(self):
        self.fixture(existing=True)
        self.annotate(ok=False)

    def test_wrong_version_and_uncited_selection_fail(self):
        self.fixture()
        self.anchors.write_text(json.dumps({"F1":{"block_id":"draft:p0004","quote":"云端"}}))
        self.annotate(ok=False)
        self.source.write_bytes(self.source.read_bytes()+b"modified")
        self.annotate(ok=False)

    def test_header_revision_rejected(self):
        self.fixture(story="header")
        self.annotate(ok=False)

    def test_word_field_outside_selected_paragraph_rejected(self):
        self.fixture(story="field")
        self.annotate(ok=False)

    def test_no_assumed_resolution_for_repeated_quote(self):
        row = json.loads(self.review.read_text("utf-8"))["findings"][0]
        quote = next(e["quote"] for e in row["evidence"] if e["block_id"] == "draft:p0004")
        self.new.write_text(quote+"\n"+quote, encoding="utf8")
        result = json.loads((self.diff()/"changes.json").read_text("utf-8"))
        self.assertIn("ambiguous", {x["match"] for x in result["findings"][0]["anchors"]})
        self.assertEqual(result["findings"][0]["status"], "pending")
