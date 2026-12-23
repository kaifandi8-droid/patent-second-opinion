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

    def synthetic(self, case="offline-coldstore"):
        base = ROOT / "examples" / case
        return base / "reference/bundle.json", json.loads((base / "author-revision/review.json").read_bytes())

    def reject_review(self, bundle, review, message):
        path = self.work / "mutated.json"
        self.save_review(path, review)
        out = self.work / "invalid"
        for command in ("validate", "render"):
            result = self.run_cli(command, "--bundle", bundle, "--review", path,
                                  *(["--out", out] if command == "render" else []))
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertIn(message, result.stderr)
            self.assertFalse(out.exists())

    def test_true_quote_cannot_be_assigned_to_another_location(self):
        for index, changes in [(1, dict(kind="independent_claim", label="权利要求99")),
                               (1, dict(label="说明书[0099]")), (0, dict(label="权利要求2")),
                               (0, dict(kind="description")), (1, dict(label="权利要求1"))]:
            with self.subTest(changes=changes):
                bundle, review = self.synthetic()
                review["technical_map"][0]["locations"][index].update(changes)
                self.reject_review(bundle, review, "记载位置")

    def test_alignment_requires_a_technical_point_but_not_a_draft_match(self):
        bundle, review = self.synthetic()
        point = review["technical_map"][0]
        review["technical_map"] = []
        self.reject_review(bundle, review, "technical_map")
        point["locations"] = []
        point["note"] = "在已读范围内未定位到对应记载。"
        review["technical_map"] = [point]
        path = self.work / "unlocated.json"
        self.save_review(path, review)
        result = self.run_cli("validate", "--bundle", bundle, "--review", path)
        self.assertEqual(result.returncode, 0, result.stderr)
        point.update(basis="draft_only", source_evidence=[review["findings"][0]["evidence"][-1]])
        self.reject_review(bundle, review, "technical_map")

    def test_explicit_comparison_needs_both_sources(self):
        bundle, review = self.synthetic()
        finding = review["findings"][0]
        finding["scope"] = "cross_material"
        finding["evidence"] = finding["evidence"][-1:]
        self.reject_review(bundle, review, "两侧")

    def test_first_page_needs_real_quotes_and_a_reason_for_no_question(self):
        bundle, review = self.synthetic("deliberate-limit")
        focus = review["overview"]["focus"]
        reason = focus.pop("reason")
        self.reject_review(bundle, review, "focus.reason")
        focus["reason"] = reason
        focus["evidence"][0]["quote"] = "这里没有这句话"
        self.reject_review(bundle, review, "引文不在指定段落中")

    def test_three_briefs_and_default_exports_agree(self):
        for case in ("offline-coldstore", "deliberate-limit", "draft-only"):
            with self.subTest(case=case):
                bundle, review = self.synthetic(case)
                path = self.work / "review.json"
                self.save_review(path, review)
                out = self.work / case
                result = self.run_cli("render", "--bundle", bundle, "--review", path, "--out", out)
                self.assertEqual(result.returncode, 0, result.stderr)
                md = (out / "report.md").read_text(encoding="utf-8")
                html = (out / "report.html").read_text(encoding="utf-8")
                data = json.loads(re.search(r'<script type="application/json" id="report-data">(.*?)</script>',
                                            html, re.S).group(1))
                self.assertEqual(data["markdown"], md)
                view = data["view"]
                brief = md.split("## 稿件解读")[0]
                checklist = md.split("## 给代理师的沟通清单")[1].split("## 复核范围与限制")[0]
                for text in [view["goal"], view["message"], view["action"], view["heading"]]:
                    self.assertIn(text, brief)
                for item in view["excerpts"]:
                    self.assertIn(item["quote"], brief)
                self.assertNotRegex(md + view["notes"], r"(draft|technical\d+):p\d+")
                question = review["findings"][0]["question"]
                if case == "deliberate-limit":
                    self.assertFalse(view["notes"])
                    self.assertNotIn(question, checklist + brief)
                    self.assertIn(question, md)
                    self.assertIn("有意保留", view["message"])
                else:
                    self.assertEqual(view["message"], question)
                    self.assertIn(question, view["notes"])
                    self.assertIn(question, checklist)
                if case == "draft-only":
                    self.assertIn("原始技术目标未确认", brief)
                    self.assertEqual(view["heading"], "稿件描述")

    def test_comparison_cannot_drop_scope_or_relabel_a_draft_review(self):
        bundle, review = self.synthetic()
        review["findings"][0].pop("scope")
        self.reject_review(bundle, review, "finding.scope")
        review["findings"][0]["scope"] = "draft_only"
        self.reject_review(bundle, review, "稿内意见")

    def test_duplicate_number_uses_distinct_ordinals(self):
        draft = self.work / "draft.md"
        draft.write_text("# 权利要求书\n1. 包括传感器及本地控制器。\n1. 另一部分。\n", encoding="utf-8")
        bundle = self.work / "bundle/bundle.json"
        result = self.run_cli("prepare", "--draft", draft, "--case-id", "example", "--title", "重号",
                              "--out", bundle.parent)
        self.assertEqual(result.returncode, 0, result.stderr)
        path, review = self.make_review(bundle)
        review["overview"]["key_limitations"][0]["evidence"].append(
            {"block_id": "draft:p0003", "quote": "另一部分"})
        self.save_review(path, review)
        result = self.run_cli("render", "--bundle", bundle, "--review", path, "--out", self.work / "dup")
        self.assertEqual(result.returncode, 0, result.stderr)
        md = (self.work / "dup/report.md").read_text(encoding="utf-8")
        self.assertIn("申请稿 · 第2段", md)
        self.assertIn("申请稿 · 第3段", md)
        self.assertNotIn("申请稿 · 权利要求1", md)

    def test_uncertain_location_uses_only_extracted_ordinal(self):
        bundle = self.prepare()
        path, review = self.make_review(bundle)
        evidence = [{"block_id": "draft:p0004", "quote": "断网时继续采集"}]
        review["technical_map"] = [dict(point="采集", basis="draft_only", source_evidence=evidence,
                                        locations=[dict(kind="independent_claim", label="权利要求99",
                                                        evidence=evidence)], note="仅核对本稿。")]
        self.save_review(path, review)
        result = self.run_cli("render", "--bundle", bundle, "--review", path, "--out", self.work / "ordinal")
        self.assertEqual(result.returncode, 0, result.stderr)
        for name in ("report.html", "report.md"):
            report = (self.work / "ordinal" / name).read_text(encoding="utf-8")
            self.assertIn("申请稿 · 第4段", report)
            self.assertNotIn("权利要求99", report)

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
        self.assertIn("申请稿 · 权利要求1", exported)
        self.assertNotIn("draft:p0002", exported)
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
        self.assertIn("未声明阅读的段落：申请稿 · 第1段", report)

    def test_render_uses_readable_locations_in_report_and_communication(self):
        draft = self.work / "draft.md"
        draft.write_text("# 权利要求书\n1. 一种记录方法。\n2. 根据权利要求1所述的方法，每五分钟上传。\n# 说明书\n[0002] 本实施例每两小时上传。\n", encoding="utf-8")
        bundle = self.work / "bundle/bundle.json"
        prepared = self.run_cli("prepare", "--draft", draft, "--case-id", "example", "--title", "引用定位", "--out", bundle.parent)
        self.assertEqual(prepared.returncode, 0, prepared.stderr)
        path, review = self.make_review(bundle)
        evidence = [{"block_id": "draft:p0003", "quote": "每五分钟上传"},
                    {"block_id": "draft:p0005", "quote": "每两小时上传"}]
        review["overview"]["key_limitations"] = [{"text": "上传周期待确认", "evidence": evidence}]
        review["findings"] = [{"id": "F1", "title": "上传周期待确认", "status": "risk", "priority": "medium",
                               "observation": "两处周期不同。", "impact": "需要明确适用条件。",
                               "alternative_explanation": "可能针对不同场景。", "question": "请确认两种周期的适用条件。", "evidence": evidence}]
        self.save_review(path, review)
        result = self.run_cli("render", "--bundle", bundle, "--review", path, "--out", self.work / "readable")
        self.assertEqual(result.returncode, 0, result.stderr)
        markdown = (self.work / "readable/report.md").read_text(encoding="utf-8")
        checklist = markdown.split("## 给代理师的沟通清单")[1].split("## 复核范围与限制")[0]
        self.assertIn("申请稿 · 权利要求2", checklist)
        self.assertIn(r"申请稿 · 说明书\[0002\]", checklist)
        self.assertNotRegex(markdown, r"draft:p\d+")
        output = (self.work / "readable/report.html").read_text(encoding="utf-8")
        payload = json.loads(re.search(r'<script type="application/json" id="report-data">(.*?)</script>', output, re.S).group(1))
        self.assertEqual(payload["source_labels"]["draft:p0003"], "申请稿 · 权利要求2")
        self.assertEqual(payload["source_labels"]["draft:p0005"], "申请稿 · 说明书[0002]")
        self.assertEqual(payload["review"]["findings"][0]["evidence"][0]["block_id"], "draft:p0003")

    def test_render_never_promotes_mentions_headings_or_technical_numbers_to_claims(self):
        draft = self.work / "draft.md"
        draft.write_text("# 权利要求书\n1. 一种装置包括控制器。\n本文提到权利要求2，并不表示本段为该权利要求。\n3.14 是参数示例，不是编号。\n# 2. 数字标题\n2. 下列步骤仅作说明。\n# 说明书\n[0002] 说明书中提到权利要求2。\n# 附图\n[0003] 此处是附图索引。\n", encoding="utf-8")
        first = self.work / "first.md"
        first.write_text("# 权利要求书\n2. 两项材料说明。\n", encoding="utf-8")
        second = self.work / "second.md"
        second.write_text("# 说明书\n[0002] 技术记录。\n", encoding="utf-8")
        bundle = self.work / "bundle/bundle.json"
        prepared = self.run_cli("prepare", "--draft", draft, "--technical", first, "--technical", second,
                                "--case-id", "example", "--title", "保守定位", "--out", bundle.parent)
        self.assertEqual(prepared.returncode, 0, prepared.stderr)
        path, review = self.make_review(bundle)
        review["overview"]["key_limitations"] = []
        review["reviewed_block_ids"].extend(["technical1:p0002", "technical2:p0002"])
        review["findings"] = [{"id": "F1", "title": "材料需共同确认", "status": "question", "priority": "low",
                               "observation": "存在两份技术材料。", "impact": "需确认材料关系。",
                               "alternative_explanation": "材料可以互补。", "question": "请确认材料关系。",
                               "evidence": [{"block_id": "technical1:p0002", "quote": "两项材料说明"},
                                            {"block_id": "technical2:p0002", "quote": "技术记录"}]}]
        self.save_review(path, review)
        result = self.run_cli("render", "--bundle", bundle, "--review", path, "--out", self.work / "conservative")
        self.assertEqual(result.returncode, 0, result.stderr)
        output = (self.work / "conservative/report.html").read_text(encoding="utf-8")
        payload = json.loads(re.search(r'<script type="application/json" id="report-data">(.*?)</script>', output, re.S).group(1))
        labels = payload["source_labels"]
        self.assertEqual(labels["draft:p0004"], "申请稿 · 第4段")
        self.assertEqual(labels["draft:p0003"], "申请稿 · 第3段")
        self.assertEqual(labels["draft:p0005"], "申请稿 · 第5段")
        self.assertEqual(labels["draft:p0006"], "申请稿 · 第6段")
        self.assertEqual(labels["draft:p0010"], "申请稿 · 第10段")
        self.assertEqual(labels["draft:p0008"], "申请稿 · 说明书[0002]")
        self.assertEqual(labels["technical1:p0002"], "技术材料1 · 第2段")
        self.assertEqual(labels["technical2:p0002"], "技术材料2 · 第2段")
        markdown = (self.work / "conservative/report.md").read_text(encoding="utf-8")
        self.assertIn("技术材料1 · 第2段", markdown)
        self.assertIn("技术材料2 · 第2段", markdown)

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

    def test_word_exports_keep_counsel_copy_separate_and_internal_links_resolvable(self):
        import xml.etree.ElementTree as ET
        w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        for case in ("offline-coldstore", "draft-only", "deliberate-limit"):
            case_dir = ROOT / "examples" / case
            out = self.work / case
            source = case_dir / "author-revision/review.json"
            review = json.loads(source.read_text(encoding="utf-8"))
            result = self.run_cli("render", "--bundle", case_dir / "reference/bundle.json",
                                  "--review", source, "--out", out)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual((out / "questions.docx").exists(), case != "deliberate-limit")
            self.assertEqual(len(json.loads(result.stdout)["word"]), 1 if case == "deliberate-limit" else 2)
            with zipfile.ZipFile(out / "report.docx") as z:
                self.assertIsNone(z.testzip())
                xml = ET.fromstring(z.read("word/document.xml"))
                text = "".join(xml.itertext())
                self.assertIn(review["bundle_sha256"], text)
                self.assertIn(review["overview"]["summary"], text)
                self.assertIn("复核范围与限制", text)
                self.assertIn("原文索引", text)
                for finding in review["findings"]:
                    for ref in finding["evidence"]:
                        self.assertIn(ref["quote"], text)
                links = {n.get(w+"anchor") for n in xml.iter(w+"hyperlink")}
                targets = [n.get(w+"name") for n in xml.iter(w+"bookmarkStart")]
                self.assertTrue(links)
                self.assertEqual(links, set(targets))
                self.assertEqual(len(targets), len(links))
                if case == "deliberate-limit":
                    self.assertIn("本轮暂无必问项", text)
                    continue
            with zipfile.ZipFile(out / "questions.docx") as z:
                self.assertEqual(set(z.namelist()), {"[Content_Types].xml", "_rels/.rels",
                                 "word/document.xml", "word/styles.xml", "word/_rels/document.xml.rels"})
                xml = ET.fromstring(z.read("word/document.xml"))
                text = "".join(xml.itertext())
                self.assertIn(review["findings"][0]["question"], text)
                self.assertNotIn(review["findings"][0]["observation"], text)
                self.assertNotIn(review["overview"]["summary"], text)
                self.assertNotIn(review["bundle_sha256"], text)
                self.assertIsNotNone(xml.find(".//"+w+"tbl"))
                if case == "draft-only":
                    self.assertIn("原始技术目标未确认", text)
                for name in z.namelist():
                    ET.fromstring(z.read(name))
                    self.assertNotIn(b'TargetMode="External"', z.read(name))

    def test_word_literal_edits_cannot_create_fields(self):
        import xml.etree.ElementTree as ET
        bundle = self.prepare()
        path, review = self.make_review(bundle)
        review["overview"]["summary"] = '<&> </w:t><w:fldSimple/> 中文\n第二行\t制表'
        self.save_review(path, review)
        out = self.work / "word-text"
        result = self.run_cli("render", "--bundle", bundle, "--review", path, "--out", out)
        self.assertEqual(result.returncode, 0, result.stderr)
        with zipfile.ZipFile(out / "report.docx") as z:
            xml = ET.fromstring(z.read("word/document.xml"))
            self.assertIn("<&> </w:t><w:fldSimple/> 中文", "".join(xml.itertext()))
            self.assertIsNone(xml.find(".//{*}fldSimple"))
            self.assertIsNotNone(xml.find(".//{*}br"))
            self.assertIsNotNone(xml.find(".//{*}tab"))

    def test_preexisting_word_output_is_preserved(self):
        bundle = self.prepare()
        path, _ = self.make_review(bundle)
        for filename in ("questions.docx", "report.docx"):
            out = self.work / (filename + "-existing")
            out.mkdir()
            (out / filename).write_bytes(b"previous")
            result = self.run_cli("render", "--bundle", bundle, "--review", path, "--out", out)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual((out / filename).read_bytes(), b"previous")
            self.assertEqual(len(list(out.iterdir())), 1)

    def test_browser_word_package_matches_cli_and_drops_deleted_questions(self):
        import io
        import shutil
        import xml.etree.ElementTree as ET
        node = shutil.which("node")
        if not node:
            self.skipTest("Optional Node 18+ browser export regression")
        src = ROOT / "examples/offline-coldstore"
        out = self.work / "browser"
        result = self.run_cli("render", "--bundle", src / "reference/bundle.json",
                              "--review", src / "author-revision/review.json", "--out", out)
        self.assertEqual(result.returncode, 0, result.stderr)
        page = (out / "report.html").read_text(encoding="utf-8")
        payload = re.search(r'<script type="application/json" id="report-data">(.*?)</script>', page, re.S)
        # Execute only the export routine from the trusted local template. The case
        # data travels as JSON via stdin and is never evaluated as source code.
        template = (CLI.parents[1] / "assets/report.html").read_text(encoding="utf-8")
        builder = template[template.index("function wordBytes("):template.index("function exportWord(")]
        js = builder + """
const data=JSON.parse(require("fs").readFileSync(0,"utf8"));
const notes=process.argv[2] === "edit" ? "<&>\\n</w:t><tag/>" : data.view.notes;
wordBytes(process.argv[1],notes).arrayBuffer().then(a=>process.stdout.write(Buffer.from(a)));
"""
        for kind, mode in (("report", "original"), ("questions", "original"), ("questions", "edit")):
            run = subprocess.run([node, "-e", js, kind, mode], input=payload.group(1).encode("utf-8"),
                                 capture_output=True, timeout=15)
            self.assertEqual(run.returncode, 0, run.stderr)
            with zipfile.ZipFile(io.BytesIO(run.stdout)) as web, zipfile.ZipFile(out / (kind+".docx")) as cli:
                self.assertIsNone(web.testzip())
                self.assertEqual(web.namelist(), cli.namelist())
                for name in web.namelist():
                    if mode == "edit" and name == "word/document.xml":
                        text = "".join(ET.fromstring(web.read(name)).itertext())
                        self.assertIn("<&></w:t><tag/>", text)
                        self.assertNotIn("参考位置", text)
                        self.assertNotIn("现场报警", text)
                    else:
                        self.assertEqual(web.read(name), cli.read(name))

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
