import json
import hashlib
import re
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "skills" / "patent-second-opinion" / "scripts" / "pso.py"

class CliTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.work = Path(self.temp.name)

    def run_cli(self, *args):
        return subprocess.run([sys.executable, "-X", "utf8", str(CLI), *map(str, args)],
                              capture_output=True, text=True, encoding="utf-8")

    def prepare(self):
        draft = self.work / "draft.md"
        draft.write_text("# 权利要求书\n\n1. 一种装置，包括传感器及本地控制器。\n\n# 说明书\n\n控制器在断网时继续采集。\n", encoding="utf-8")
        result = self.run_cli("prepare", "--draft", draft, "--case-id", "example", "--title", "示例", "--out", self.work / "bundle")
        self.assertEqual(result.returncode, 0, result.stderr)
        return self.work / "bundle" / "bundle.json"

    def test_prepare_preserves_text_and_assigns_source_locations(self):
        path = self.prepare()
        bundle = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(bundle["documents"][0]["blocks"][1]["text"], "1. 一种装置，包括传感器及本地控制器。")
        self.assertEqual(bundle["documents"][0]["blocks"][1]["id"], "draft:p0002")
        self.assertEqual(len(bundle["bundle_sha256"]), 64)
        self.assertIn("技术材料未提供", " ".join(bundle["warnings"]))
        self.assertTrue((path.parent / "reading.md").is_file())

    def make_review(self, path):
        bundle = json.loads(path.read_text(encoding="utf-8"))
        blocks = bundle["documents"][0]["blocks"]
        review = {
            "schema_version": "1.0", "bundle_sha256": bundle["bundle_sha256"],
            "case_id": "example",
            "provenance": {"reviewer_kind": "ai", "model": "test-fixture",
                           "method": "test-fixture", "skill_version": "0.1.0-alpha.1"},
            "reviewed_block_ids": [b["id"] for b in blocks],
            "overview": {"summary": "传感器与本地控制器的装置。",
                         "key_limitations": [{"text": "包含本地控制器",
                                              "evidence": [{"block_id": "draft:p0002", "quote": "包括传感器及本地控制器"}]}]},
            "technical_map": [], "findings": [],
            "checks": [{"id": cid, "status": "not_performed", "note": "测试材料未执行此项"}
                       for cid in ["claim_reading", "technical_alignment", "internal_consistency", "figures", "prior_art", "legal_opinion"]],
            "limitations": ["这是机械校验测试，不是专业评测。"]
        }
        target = self.work / "review.json"
        target.write_text(json.dumps(review, ensure_ascii=False), encoding="utf-8")
        return target, review

    def test_validate_rejects_invented_quote(self):
        bundle = self.prepare()
        path, review = self.make_review(bundle)
        review["overview"]["key_limitations"][0]["evidence"][0]["quote"] = "从未存在的原文"
        path.write_text(json.dumps(review, ensure_ascii=False), encoding="utf-8")
        result = self.run_cli("validate", "--bundle", bundle, "--review", path)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("引文不在指定段落中", result.stderr)

    def test_docx_preserves_paragraph_and_table_order(self):
        draft = self.work / "draft.docx"
        xml = '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>权利要求书</w:t></w:r></w:p><w:tbl><w:tr><w:tc><w:p><w:r><w:t>周期</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>五分钟</w:t></w:r></w:p></w:tc></w:tr></w:tbl><w:p><w:r><w:t>说明书正文</w:t></w:r></w:p></w:body></w:document>'
        with zipfile.ZipFile(draft, "w") as package:
            package.writestr("word/document.xml", xml)
        result = self.run_cli("prepare", "--draft", draft, "--case-id", "docx-test", "--title", "表格稿", "--out", self.work / "docx-bundle")
        self.assertEqual(result.returncode, 0, result.stderr)
        bundle = json.loads((self.work / "docx-bundle/bundle.json").read_text(encoding="utf-8"))
        self.assertEqual([b["text"] for b in bundle["documents"][0]["blocks"]], ["权利要求书", "周期 | 五分钟", "说明书正文"])

    def test_render_zero_findings_keeps_scope_and_sources(self):
        bundle = self.prepare()
        path, review = self.make_review(bundle)
        result = self.run_cli("render", "--bundle", bundle, "--review", path, "--out", self.work / "report")
        self.assertEqual(result.returncode, 0, result.stderr)
        exported = (self.work / "report/report.md").read_text(encoding="utf-8")
        self.assertIn("本轮未形成需沟通的发现", exported)
        self.assertIn("draft:p0002", exported)
        self.assertIn("技术材料未提供", exported)
        self.assertTrue((self.work / "report/report.html").is_file())

    def save_review(self, path, review):
        path.write_text(json.dumps(review, ensure_ascii=False), encoding="utf-8")

    def test_wrong_version_and_unknown_source_never_render(self):
        bundle = self.prepare()
        path, review = self.make_review(bundle)
        original_hash = review["bundle_sha256"]
        for mutation in ("version", "source"):
            with self.subTest(mutation=mutation):
                if mutation == "version":
                    review["bundle_sha256"] = "0" * 64
                else:
                    review["bundle_sha256"] = original_hash
                    review["overview"]["key_limitations"][0]["evidence"][0]["block_id"] = "draft:p9999"
                self.save_review(path, review)
                output = self.work / mutation
                result = self.run_cli("render", "--bundle", bundle, "--review", path, "--out", output)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertFalse(output.exists())

    def test_partial_reading_is_visible(self):
        bundle = self.prepare()
        path, review = self.make_review(bundle)
        review["reviewed_block_ids"] = ["draft:p0002"]
        self.save_review(path, review)
        result = self.run_cli("render", "--bundle", bundle, "--review", path, "--out", self.work / "partial")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = (self.work / "partial/report.md").read_text(encoding="utf-8")
        self.assertIn("部分复核", report)
        self.assertIn("未声明阅读的段落：draft:p0001", report)

    def test_html_and_markdown_keep_case_text_inert(self):
        bundle = self.prepare()
        path, review = self.make_review(bundle)
        hostile = '</script><script>alert("case")</script>\n![remote](https://example.test/pixel)\n<img src="https://example.test/pixel">'
        review["overview"]["summary"] = hostile
        self.save_review(path, review)
        result = self.run_cli("render", "--bundle", bundle, "--review", path, "--out", self.work / "safe")
        self.assertEqual(result.returncode, 0, result.stderr)
        output = (self.work / "safe/report.html").read_text(encoding="utf-8")
        self.assertNotIn(hostile, output)
        self.assertEqual(output.count("</script>"), 2)
        payload = re.search(r'<script type="application/json" id="report-data">(.*?)</script>', output, re.S).group(1)
        self.assertEqual(json.loads(payload)["review"]["overview"]["summary"], hostile)
        markdown = (self.work / "safe/report.md").read_text(encoding="utf-8")
        self.assertNotIn("<script>", markdown)
        self.assertNotIn("![remote]", markdown)

    def test_existing_report_is_preserved(self):
        bundle = self.prepare()
        path, review = self.make_review(bundle)
        output = self.work / "existing"
        output.mkdir()
        original = output / "report.md"
        original.write_text("existing user notes", encoding="utf-8")
        result = self.run_cli("render", "--bundle", bundle, "--review", path, "--out", output)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(original.read_text(encoding="utf-8"), "existing user notes")
        self.assertFalse((output / "report.html").exists())

    def test_docx_revisions_are_rejected(self):
        draft = self.work / "revised.docx"
        xml = '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:ins><w:r><w:t>待接受修订</w:t></w:r></w:ins></w:p></w:body></w:document>'
        with zipfile.ZipFile(draft, "w") as package:
            package.writestr("word/document.xml", xml)
        result = self.run_cli("prepare", "--draft", draft, "--case-id", "revision", "--title", "修订稿", "--out", self.work / "revision")
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("未处理修订", result.stderr)
        self.assertFalse((self.work / "revision").exists())

    def test_docx_cell_paragraphs_never_merge_values(self):
        draft = self.work / "cell.docx"
        xml = '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:tbl><w:tr><w:tc><w:p><w:r><w:t>10</w:t></w:r></w:p><w:p><w:r><w:t>20</w:t></w:r></w:p></w:tc></w:tr></w:tbl></w:body></w:document>'
        with zipfile.ZipFile(draft, "w") as package:
            package.writestr("word/document.xml", xml)
        result = self.run_cli("prepare", "--draft", draft, "--case-id", "cell", "--title", "表格", "--out", self.work / "cell")
        self.assertEqual(result.returncode, 0, result.stderr)
        bundle = json.loads((self.work / "cell/bundle.json").read_text(encoding="utf-8"))
        self.assertEqual(bundle["documents"][0]["blocks"][0]["text"], "10\n20")

    def test_docx_cell_revision_and_unresolved_symbols_are_rejected(self):
        bodies = {
            "cellDel": '<w:tbl><w:tr><w:tc><w:tcPr><w:cellDel w:id="1"/></w:tcPr><w:p><w:r><w:t>已删值</w:t></w:r></w:p></w:tc></w:tr></w:tbl>',
            "cellIns": '<w:tbl><w:tr><w:tc><w:tcPr><w:cellIns w:id="1"/></w:tcPr><w:p><w:r><w:t>新增值</w:t></w:r></w:p></w:tc></w:tr></w:tbl>',
            "symbol": '<w:p><w:r><w:t>10</w:t><w:sym w:font="Symbol" w:char="F0B0"/><w:t>C</w:t></w:r></w:p>',
        }
        for name, body in bodies.items():
            with self.subTest(name=name):
                draft = self.work / (name + ".docx")
                with zipfile.ZipFile(draft, "w") as package:
                    package.writestr("word/document.xml", '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>' + body + '</w:body></w:document>')
                result = self.run_cli("prepare", "--draft", draft, "--case-id", "unsupported", "--title", name, "--out", self.work / name)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertFalse((self.work / name).exists())

    def test_docx_automatic_numbering_is_disclosed(self):
        draft = self.work / "numbered.docx"
        xml = '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:pPr><w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr></w:pPr><w:r><w:t>一种设备。</w:t></w:r></w:p></w:body></w:document>'
        with zipfile.ZipFile(draft, "w") as package:
            package.writestr("word/document.xml", xml)
        result = self.run_cli("prepare", "--draft", draft, "--case-id", "numbered", "--title", "自动编号", "--out", self.work / "numbered")
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("自动编号", result.stderr)

    def test_docx_default_style_numbering_is_rejected(self):
        draft = self.work / "default-numbering.docx"
        xml = '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>一种设备。</w:t></w:r></w:p></w:body></w:document>'
        styles = '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:pPr><w:numPr><w:numId w:val="1"/></w:numPr></w:pPr></w:style></w:styles>'
        for flag in ("1", "true", "on"):
            with self.subTest(default=flag):
                with zipfile.ZipFile(draft, "w") as package:
                    package.writestr("word/document.xml", xml)
                    package.writestr("word/styles.xml", styles.replace('w:default="1"', 'w:default="' + flag + '"'))
                result = self.run_cli("prepare", "--draft", draft, "--case-id", "default", "--title", "默认编号", "--out", self.work / ("default-" + flag))
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn("自动编号", result.stderr)
                self.assertFalse((self.work / ("default-" + flag)).exists())

    def test_docx_custom_xml_never_silently_loses_paragraphs(self):
        draft = self.work / "wrapped.docx"
        xml = '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>权利要求书</w:t></w:r></w:p><w:customXml><w:p><w:r><w:t>1. 一种不能被遗漏的设备。</w:t></w:r></w:p></w:customXml></w:body></w:document>'
        with zipfile.ZipFile(draft, "w") as package:
            package.writestr("word/document.xml", xml)
        result = self.run_cli("prepare", "--draft", draft, "--case-id", "wrapped", "--title", "结构", "--out", self.work / "wrapped")
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertFalse((self.work / "wrapped").exists())

    def test_unavailable_checks_cannot_claim_completion(self):
        bundle = self.prepare()
        path, review = self.make_review(bundle)
        for index in (1, 3, 4, 5):
            with self.subTest(index=index):
                review["checks"][index]["status"] = "performed"
                self.save_review(path, review)
                result = self.run_cli("validate", "--bundle", bundle, "--review", path)
                self.assertEqual(result.returncode, 2, result.stderr)
                review["checks"][index]["status"] = "not_performed"

    def test_malformed_nested_data_returns_actionable_error(self):
        bundle = self.prepare()
        path, review = self.make_review(bundle)
        review["checks"][0]["status"] = []
        self.save_review(path, review)
        result = self.run_cli("validate", "--bundle", bundle, "--review", path)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(json.loads(result.stderr)["status"], "error")

    def test_rehashed_malformed_bundle_returns_actionable_error(self):
        bundle = self.prepare()
        path, review = self.make_review(bundle)
        bad = json.loads(bundle.read_text(encoding="utf-8"))
        bad["case"] = None
        bad.pop("bundle_sha256")
        bad["bundle_sha256"] = hashlib.sha256(json.dumps(bad, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()
        review["bundle_sha256"] = bad["bundle_sha256"]
        self.save_review(path, review)
        self.save_review(bundle, bad)
        result = self.run_cli("render", "--bundle", bundle, "--review", path, "--out", self.work / "bad")
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(json.loads(result.stderr)["status"], "error")
        self.assertFalse((self.work / "bad").exists())

if __name__ == "__main__":
    unittest.main()
