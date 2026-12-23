"""Two editable, offline DOCX exports. Only the notes slot is editable in HTML.

The CLI and browser share the same fixed package parts and document fragments.
No field codes, macros, remote relationships or embedded source attachments.
"""
from __future__ import annotations

import io
import re
import zipfile
from xml.sax.saxutils import escape

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
OFFICE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/"
PACKAGE = "http://schemas.openxmlformats.org/package/2006/relationships"
CT = "application/vnd.openxmlformats-officedocument.wordprocessingml."
XML = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
START = XML + f'<w:document xmlns:w="{W}"><w:body>'
END = ('<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
       '<w:pgMar w:top="1260" w:right="1360" w:bottom="1260" w:left="1360" '
       'w:header="600" w:footer="600" w:gutter="0"/></w:sectPr></w:body></w:document>')


def style(key, name, size, before=0, heading=None, color="191F25", bold=False):
    base = '<w:basedOn w:val="Normal"/>' if key != "Normal" else ""
    default = ' w:default="1"' if not base else ""
    level = f'<w:outlineLvl w:val="{heading}"/>' if heading is not None else ""
    after = 50 if key == "Detail" else 120
    keep = '<w:keepNext/>' if bold else ''
    return (f'<w:style w:type="paragraph" w:styleId="{key}"{default}><w:name w:val="{name}"/>'
            f'{base}<w:next w:val="Normal"/><w:qFormat/><w:pPr>{keep}<w:widowControl/>'
            f'<w:spacing w:before="{before}" w:after="{after}" w:line="276" w:lineRule="auto"/>'
            f'{level}</w:pPr><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" '
            f'w:eastAsia="宋体"/>{"<w:b/>" if bold else ""}<w:color w:val="{color}"/>'
            f'<w:sz w:val="{size}"/><w:lang w:val="en-US" w:eastAsia="zh-CN"/>'
            '</w:rPr></w:style>')


def relationship(kind, path):
    return (XML + f'<Relationships xmlns="{PACKAGE}"><Relationship Id="rId1" '
            f'Type="{OFFICE}{kind}" Target="{path}"/></Relationships>')


PARTS = {
    "[Content_Types].xml": XML + (
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        f'<Override PartName="/word/document.xml" ContentType="{CT}document.main+xml"/>'
        f'<Override PartName="/word/styles.xml" ContentType="{CT}styles+xml"/></Types>'),
    "_rels/.rels": relationship("officeDocument", "word/document.xml"),
    "word/_rels/document.xml.rels": relationship("styles", "styles.xml"),
    "word/styles.xml": (XML + f'<w:styles xmlns:w="{W}">' + style("Normal", "Normal", 24)
                        + style("Title", "Title", 36, bold=True, color="000000")
                        + style("Heading1", "heading 1", 30, 220, 0, bold=True, color="000000")
                        + style("Heading2", "heading 2", 25, 150, 1, bold=True, color="000000")
                        + style("Detail", "Detail", 21, color="384E52") + "</w:styles>"),
}


def literal(text):
    # Keep user text inert even when it looks like OOXML or a field code.
    clean = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]", "\ufffd", text)
    return (escape(clean.replace("\r\n", "\n").replace("\r", "\n"))
            .replace("\n", '</w:t><w:br/><w:t xml:space="preserve">')
            .replace("\t", '</w:t><w:tab/><w:t xml:space="preserve">'))


def para(text, key="Normal", *, links=(), anchor=None):
    start, end = "", ""
    if anchor is not None:
        start = f'<w:bookmarkStart w:id="{anchor}" w:name="evidence_{anchor}"/>'
        end = f'<w:bookmarkEnd w:id="{anchor}"/>'
    refs = "".join(
        f'<w:hyperlink w:anchor="evidence_{n}"><w:r><w:rPr><w:color w:val="155D58"/>'
        f'<w:sz w:val="21"/><w:u w:val="single"/></w:rPr><w:t>[{n}]</w:t></w:r></w:hyperlink>'
        for n in links)
    return (f'<w:p><w:pPr><w:pStyle w:val="{key}"/></w:pPr>{start}<w:r>'
            f'<w:t xml:space="preserve">{literal(text)}</w:t></w:r>{end}{refs}</w:p>')


def reply_table():
    # Fixed-width A4 form, with expandable blank cells for native editing.
    edges = "".join(f'<w:{edge} w:val="single" w:sz="5" w:color="CED8D4"/>'
                    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"))
    pad = "".join(f'<w:{edge} w:w="145" w:type="dxa"/>' for edge in ("top", "left", "bottom", "right"))
    rows = []
    for label in ("处理建议或保留理由", "对应位置或待补材料", "下一步及负责人"):
        rows.append(
            '<w:tr><w:trPr><w:trHeight w:val="1010" w:hRule="atLeast"/></w:trPr>'
            '<w:tc><w:tcPr><w:tcW w:w="2620" w:type="dxa"/><w:shd w:fill="E9F0ED"/></w:tcPr>'
            + para(label, "Detail") + '</w:tc><w:tc><w:tcPr><w:tcW w:w="6566" w:type="dxa"/>'
            '</w:tcPr><w:p/></w:tc></w:tr>')
    return ('<w:tbl><w:tblPr><w:tblW w:w="9186" w:type="dxa"/>'
            f'<w:tblBorders>{edges}</w:tblBorders><w:tblLayout w:type="fixed"/>'
            f'<w:tblCellMar>{pad}</w:tblCellMar></w:tblPr>'
            '<w:tblGrid><w:gridCol w:w="2620"/><w:gridCol w:w="6566"/></w:tblGrid>'
            + "".join(rows) + '</w:tbl>')


def split_at_notes(before, after):
    # Two fragments, not a replaceable magic token that could occur in a draft.
    return [START + "".join(before) + '<w:p><w:r><w:t xml:space="preserve">',
            '</w:t></w:r></w:p>' + "".join(after) + END]


def word_plan(bundle, review, validation, view, labels, checks, states):
    case = bundle["case"]
    origin = "合成教学案例" if case["origin"] == "synthetic" else "用户提供材料"
    short_id = bundle["bundle_sha256"][:12]
    meta = para(f'{origin}　材料版本标识 {short_id}', "Detail")
    boundary = [para(view["boundary"])] if view["boundary"] else []
    if validation["unreviewed_blocks"]:
        boundary.append(para("复核仅覆盖部分段落。请结合原稿确认。"))
    # The external copy is built independently. Never copy internal findings or
    # restore deleted questions, original excerpts or source paths into it.
    external = split_at_notes(
        [para(case["title"] + "　代理师沟通单", "Title"), meta, *boundary,
         para("请协助确认", "Heading1")],
        [para("代理师回复", "Heading1"),
         para("请按问题顺序填写。如已有相应安排，请注明稿件位置。", "Detail"),
         reply_table(), para("本单用于初稿沟通，修改申请文件需另行确认。", "Detail")])

    refs = {}

    def cite(items):
        numbers = []
        for item in items:
            key = (item["block_id"], item["quote"])
            number = refs.setdefault(key, len(refs) + 1)
            if number not in numbers:
                numbers.append(number)
        return numbers

    intro = [para(case["title"] + "　内部复核报告", "Title"), meta, *boundary,
             para(view["heading"], "Heading1"), para(view["goal"], links=cite(view["excerpts"])),
             para("本轮沟通清单", "Heading1")]
    tail = [para("编号可跳转至文末原文。下文保留原始复核意见，清单修改后请另行核对依据。", "Detail")]
    if not view["notes"]:
        tail.append(para("原复核意见未列必问项。" + view["message"]))
    overview = review["overview"]
    if "focus" in overview or overview["key_limitations"]:
        tail.append(para("稿件解读", "Heading1"))
        if "focus" in overview:
            tail.append(para(overview["summary"]))
        for item in overview["key_limitations"]:
            tail.append(para(item["text"], links=cite(item["evidence"])))
    tail.append(para("原始复核意见", "Heading1"))
    if not review["findings"]:
        tail.append(para("本轮未列出发现，仍需核对复核范围和未执行事项。"))
    priority = {"high": "优先讨论", "medium": "常规关注", "low": "低优先级"}
    for f in review["findings"]:
        tag = priority[f["priority"]]
        if f["status"] == "question" and f["priority"] == "low":
            tag = "仅供后续考虑"
        tail.extend([para(f["id"] + "　" + f["title"], "Heading2"),
                     para(states[f["status"]] + "　" + tag, "Detail"),
                     para(f["observation"], links=cite(f["evidence"])),
                     para("可能影响　" + f["impact"]), para("其他解释　" + f["alternative_explanation"]),
                     para("原问题　" + f["question"])])
    tail.append(para("技术要点与记载位置", "Heading1"))
    if not review["technical_map"]:
        tail.append(para("本轮未列出技术要点映射。"))
    for point in review["technical_map"]:
        basis = "技术材料" if point["basis"] == "technical_material" else "仅申请稿，原始意图待确认"
        tail.append(para(point["point"], "Heading2"))
        tail.append(para(basis, "Detail", links=cite(point["source_evidence"])))
        for loc in point["locations"]:
            for item in loc["evidence"]:
                where = labels[item["block_id"]]
                tail.append(para(where + "　" + (loc.get("classification") or ""), "Detail", links=cite([item])))
        tail.append(para(point["note"]))
    tail.append(para("复核范围与限制", "Heading1"))
    for check in review["checks"]:
        tail.append(para(checks[check["id"]] + "（" + states[check["status"]] + "）" + check["note"]))
    for line in dict.fromkeys(validation["warnings"] + review["limitations"]):
        tail.append(para(line, "Detail"))
    if validation["unreviewed_blocks"]:
        tail.append(para("未声明阅读的段落　" + "、".join(labels[k] for k in validation["unreviewed_blocks"])))
    prov = review["provenance"]
    tail += [para(f'声明已阅 {validation["declared_reviewed_blocks"]}/{validation["total_blocks"]} 段。'
                  + validation["meaning"], "Detail"),
             para(f'来源 {prov["reviewer_kind"]}　模型 {prov["model"]}　版本 {prov["skill_version"]}', "Detail"),
             para(prov["method"], "Detail"), para("材料包 SHA-256　" + bundle["bundle_sha256"], "Detail")]
    if refs:
        tail.append(para("原文索引", "Heading1"))
        for (block, quote), n in refs.items():
            tail.append(para(f'[{n}] {labels[block]}　「{quote}」', "Detail", anchor=n))
    return {"parts": PARTS, "questions": external, "report": split_at_notes(intro, tail)}


def write_word(plan, kind, notes):
    if kind == "questions" and not notes.strip():
        raise ValueError("空清单不生成代理师沟通单。")
    before, after = plan[kind]
    doc = before + literal(notes or "本轮暂无必问项。") + after
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, content in {**plan["parts"], "word/document.xml": doc}.items():
            archive.writestr(zipfile.ZipInfo(name), content.encode("utf-8"))
    return buffer.getvalue()
