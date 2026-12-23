"""Place explicitly selected review questions on unique, plain DOCX ranges."""
import io
import json
import zipfile
from xml.dom import minidom as dom
from xml.parsers.expat import ExpatError
from xml.sax.saxutils import escape

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
REL = "http://schemas.openxmlformats.org/package/2006/relationships"
CT = "http://schemas.openxmlformats.org/package/2006/content-types"
COMMENT = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/comments"
BODY = "word/document.xml"
RELS = "word/_rels/document.xml.rels"
TYPES = "[Content_Types].xml"


def parse(raw):
    if b"\x00" in raw or b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():
        raise ValueError("批注仅支持普通 UTF-8 XML。")
    try:
        return dom.parseString(raw)
    except ExpatError as exc:
        raise ValueError("原稿内部 XML 无法解析。") from exc


def children(node):
    return [n for n in node.childNodes if n.nodeType == n.ELEMENT_NODE]


def is_word(node, name):
    return node.namespaceURI == W and node.localName == name


def check_story(part):
    story = parse(part)
    for node in story.getElementsByTagNameNS(W, "*"):
        name = node.localName
        if name in ("fldSimple", "instrText", "fldChar", "altChunk", "object"):
            raise ValueError("包含域或嵌入内容，请提供已确认的普通副本。")
        if (name in ("ins", "del", "delText", "delInstrText", "cellIns", "cellDel", "cellMerge",
                     "trackRevisions", "moveFrom", "moveTo", "numberingChange")
                or name.endswith("Change") or name.startswith(("comment", "moveFromRange", "moveToRange",
                                                               "customXmlIns", "customXmlDel", "customXmlMove"))):
            raise ValueError("正文或附属内容包含批注或修订，请保留原件并确认版本。")


def package(data):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        files = z.infolist()
        names = {f.filename.lower() for f in files}
        if (len(files) != len(names) or len(files) > 2000
                or sum(f.file_size for f in files) > 64*1024*1024):
            raise ValueError("原稿有重名部件或展开后过大。")
        if any(("comment" in n or "_xmlsignatures/" in n or "vbaproject" in n or
                "activex/" in n or "embeddings/" in n or "\\" in n or ".." in n.split("/"))
               for n in names):
            raise ValueError("原稿含既有批注、签名或特殊部件。请保留原件并提供普通副本。")
        if any(f.flag_bits & 1 or f.compress_type not in (0, 8) for f in files):
            raise ValueError("不支持加密或特殊压缩的原稿。")
        parts = {f.filename: z.read(f) for f in files}
    if any(name not in parts for name in (BODY, TYPES, "_rels/.rels")):
        raise ValueError("缺少标准 Word 部件。")
    for name, part in parts.items():
        if name.lower().startswith("word/") and name.lower().endswith(".xml"):
            check_story(part)
        if not name.lower().endswith(".rels"):
            continue
        for rel in children(parse(part).documentElement):
            if rel.getAttribute("TargetMode").lower() == "external" or "comments" in rel.getAttribute("Type"):
                raise ValueError("含外部链接或已有批注关系，请提供不含这些内容的副本。")
    content = parse(parts[TYPES])
    types = children(content.documentElement)
    if (content.documentElement.namespaceURI != CT or
            not any(n.getAttribute("PartName") == "/word/document.xml" and
                    n.getAttribute("ContentType").endswith(".wordprocessingml.document.main+xml") for n in types)
            or any("comments" in n.getAttribute("PartName").lower() for n in types)):
        raise ValueError("原稿类型不支持或已有批注。")
    root = parse(parts[BODY])
    if (root.documentElement.getAttribute("xmlns:w") != W or
            len(root.getElementsByTagNameNS(W, "body")) != 1 or
            any(root.getElementsByTagNameNS(W, n) for n in
                ("commentRangeStart", "commentRangeEnd", "commentReference", "altChunk"))):
        raise ValueError("正文命名空间不受支持或存在批注标记。")
    return parts, root, content


def plain_runs(para):
    runs = []
    for run in children(para):
        if is_word(run, "pPr"):
            continue
        if not is_word(run, "r"):
            raise ValueError("批注段含书签、超链接或其他非普通文字，无法可靠定位。")
        text = [n for n in children(run) if not is_word(n, "rPr")]
        if not text:
            continue
        if len(text) != 1 or not is_word(text[0], "t"):
            raise ValueError("批注段含域、换行或复杂文字，请手动核对。")
        value = "".join(n.data for n in text[0].childNodes if n.nodeType == n.TEXT_NODE)
        if value:
            runs.append((run, value))
    return runs


def selected_ranges(root, draft, review, anchors):
    findings = {f["id"]: f for f in review["findings"]}
    if not anchors:
        raise ValueError("请明确选择至少一条有申请稿引文的意见。")
    body = root.getElementsByTagNameNS(W, "body")[0]
    paras = []
    for child in children(body):
        if is_word(child, "tbl"):
            raise ValueError("含表格的原稿暂只提供复核报告，不自动定位批注。")
        if is_word(child, "p"):
            paras.append(child)
    # The CLI indexes only nonempty paragraphs. Require the complete index to
    # agree with extracted text, including paragraphs which receive no comment.
    def raw_text(p):
        return "".join(t.data for node in p.getElementsByTagNameNS(W, "t")
                       for t in node.childNodes if t.nodeType == t.TEXT_NODE)
    paras = [p for p in paras if raw_text(p).strip()]
    if [raw_text(p).strip() for p in paras] != [b["text"] for b in draft["blocks"]]:
        raise ValueError("段落结构较复杂，无法重现段落定位。")
    by_id = {b["id"]: p for b, p in zip(draft["blocks"], paras)}
    selected = {}
    for number, (fid, ref) in enumerate(anchors.items()):
        f = findings.get(fid)
        if not f or not isinstance(ref, dict) or ref not in f["evidence"] or ref.get("block_id") not in by_id:
            raise ValueError("批注位置必须是该意见已校验的申请稿引文。")
        bid, quote = ref["block_id"], ref["quote"]
        para = by_id[bid]
        if bid in selected:
            raise ValueError("一段暂只接受一条批注，请合并相关问题或另选原文。")
        runs = plain_runs(para)
        value = "".join(t for _, t in runs)
        first = value.find(quote)
        if first < 0 or value.find(quote, first + 1) >= 0 or value != raw_text(para):
            raise ValueError("引文在目标段中不唯一或位置不可靠，未写入。")
        selected[bid] = (number, fid, f["question"], runs, first, first+len(quote))
    return selected


def add_range(doc, row):
    number, _, _, runs, start, end = row
    offset, first, last = 0, None, None
    for run, value in runs:
        parent = run.parentNode
        limit = offset + len(value)
        if start < limit and end > offset:
            lo, hi = max(0, start-offset), min(len(value), end-offset)
            for piece, inside in ((value[:lo], False), (value[lo:hi], True), (value[hi:], False)):
                if not piece:
                    continue
                copy = run.cloneNode(True)
                text = next(n for n in children(copy) if is_word(n, "t"))
                while text.firstChild:
                    text.removeChild(text.firstChild)
                text.setAttribute("xml:space", "preserve")
                text.appendChild(doc.createTextNode(piece))
                parent.insertBefore(copy, run)
                if inside:
                    first = first or copy
                    last = copy
            parent.removeChild(run)
        offset = limit

    def marker(tag):
        node = doc.createElementNS(W, "w:"+tag)
        node.setAttributeNS(W, "w:id", str(number))
        return node

    parent = first.parentNode
    parent.insertBefore(marker("commentRangeStart"), first)
    after = last.nextSibling
    parent.insertBefore(marker("commentRangeEnd"), after)
    reference = doc.createElementNS(W, "w:r")
    reference.appendChild(marker("commentReference"))
    parent.insertBefore(reference, after)


def annotate(data, draft, review, anchors, out):
    parts, doc, types = package(data)
    selected = selected_ranges(doc, draft, review, anchors)
    comments = [f'<w:comments xmlns:w="{W}">']
    for row in selected.values():
        number, fid, question = row[:3]
        add_range(doc, row)
        comments.append(f'<w:comment w:id="{number}" w:author="专利第二意见" w:initials="PSO">'
                        f'<w:p><w:r><w:t>{fid}　{escape(question)}</w:t></w:r></w:p></w:comment>')
    parts["word/comments.xml"] = ("".join(comments)+"</w:comments>").encode("utf-8")
    parse(parts["word/comments.xml"])
    parts[BODY] = doc.toxml(encoding="UTF-8")
    parse(parts[BODY])
    rels = parse(parts.get(RELS, f'<Relationships xmlns="{REL}"/>'.encode()))
    rid = "rIdPSO"
    ids = {n.getAttribute("Id") for n in children(rels.documentElement)}
    while rid in ids:
        rid += "X"
    for tree, tag, ns, attrs in (
        (rels, "Relationship", REL, {"Id": rid, "Type": COMMENT, "Target": "comments.xml"}),
        (types, "Override", CT, {"PartName": "/word/comments.xml",
         "ContentType": "application/vnd.openxmlformats-officedocument.wordprocessingml.comments+xml"})):
        if tree.documentElement.namespaceURI != ns:
            raise ValueError("原稿内部关系格式不支持。")
        node = tree.createElementNS(ns, tag)
        node.setAttribute("xmlns", ns)
        for key, value in attrs.items():
            node.setAttribute(key, value)
        tree.documentElement.appendChild(node)
    parts[RELS], parts[TYPES] = rels.toxml(encoding="UTF-8"), types.toxml(encoding="UTF-8")
    result = {"status": "annotated", "source_sha256": draft["sha256"], "comments": anchors,
              "unselected": [f["id"] for f in review["findings"] if f["id"] not in anchors],
              "notice": "副本含原稿全部内容与原有元数据。分享前请核对批注、位置和保密范围。"}
    out.mkdir(parents=True, exist_ok=False)
    with zipfile.ZipFile(out/"annotated.docx", "x") as output:
        for name, body in parts.items():
            output.writestr(zipfile.ZipInfo(name), body)
    (out/"annotation.json").write_text(json.dumps(result, ensure_ascii=False, indent=2)+"\n",
                                       encoding="utf-8", newline="\n")
    return result
