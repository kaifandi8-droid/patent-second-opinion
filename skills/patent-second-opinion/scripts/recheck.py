"""Compare two extracted draft versions. Text matches never decide the review."""
from difflib import SequenceMatcher
from html import escape as esc
import json

STATUS = {"pending": "待确认", "addressed": "已回应", "partial": "部分回应",
          "unaddressed": "未回应", "deferred": "保留原安排"}
MATCH = {"missing": "未找到原句", "unique": "原句仍在", "ambiguous": "多处匹配"}
CHANGE = {"replace": "改写", "insert": "新增", "delete": "删除"}


def locate(item, blocks):
    quote = item["quote"]
    places = []
    for block in blocks:
        at = block["text"].find(quote)
        if at >= 0:
            places.append(block["id"])
            if block["text"].find(quote, at + 1) >= 0 or len(places) > 1:
                return {**item, "match": "ambiguous", "current": None}
    return {**item, "match": "unique" if places else "missing", "current": next(iter(places), None)}


def confirm(item, index):
    if not isinstance(item, dict) or item.get("status") not in tuple(STATUS):
        raise ValueError("缺少复核状态或状态未知。")
    reason, evidence = item.get("reason"), item.get("evidence")
    if not isinstance(reason, str) or not isinstance(evidence, list):
        raise ValueError("请填写判断理由和返稿证据列表。")
    if item["status"] != "pending" and (not reason.strip() or not evidence):
        raise ValueError("更改待确认状态需要理由和返稿原文。")
    for ref in evidence:
        if not isinstance(ref, dict):
            raise ValueError("返稿证据格式错误。")
        key, quote = ref.get("block_id"), ref.get("quote")
        if (not isinstance(key, str) or not isinstance(quote, str) or not quote.strip()
                or quote not in index.get(key, "")):
            raise ValueError("返稿引文与指定段落不符。")


def compare(bundle, review, original, revised, identity, decisions, validation):
    old, current = original["blocks"], revised["blocks"]
    if len(old) + len(current) > 10000:
        raise ValueError("合计超过一万段。请按章准备，未截断。")
    index = {x["id"]: x["text"] for x in current}
    template = {**identity, "items": [{"id": f["id"], "status": "pending", "reason": "", "evidence": []}
                                     for f in review["findings"]], "additional": []}
    if decisions is None:
        decisions = template
    if any(decisions.get(k) != v for k, v in identity.items()):
        raise ValueError("上轮材料、上轮意见或返稿版本不一致。请重新生成待确认清单。")
    items = decisions.get("items")
    if (not isinstance(items, list) or any(not isinstance(x, dict) for x in items)
            or [x.get("id") for x in items] != [x["id"] for x in template["items"]]):
        raise ValueError("请按原顺序保留每个上轮意见 ID，不能删除或重复。")
    rows = []
    for finding, item in zip(review["findings"], items):
        confirm(item, index)
        anchors = [locate(e, current) for e in finding["evidence"] if e["block_id"].startswith("draft:")]
        rows.append({**item, "title": finding["title"], "question": finding["question"], "anchors": anchors,
                     "optional": finding["priority"] == "low" and finding["status"] == "question"})
    extra = decisions.get("additional", [])
    if not isinstance(extra, list):
        raise ValueError("新增问题必须是列表。")
    for issue in extra:
        if not isinstance(issue, dict):
            raise ValueError("新增问题格式错误。")
        confirm({"status": "partial", "reason": issue.get("question"), "evidence": issue.get("evidence")}, index)
    matcher = SequenceMatcher(None, [x["text"] for x in old], list(index.values()), autojunk=False)
    changes = [{"kind": tag, "before": old[a:b], "after": current[c:d]}
               for tag, a, b, c, d in matcher.get_opcodes() if tag != "equal"]
    warnings = list(dict.fromkeys(validation["warnings"] + original["warnings"] + revised["warnings"]))
    if validation["unreviewed_blocks"]:
        warnings.append("上轮存在未声明阅读的段落。")
    return {**identity, "title": bundle["case"]["title"], "origin": bundle["case"]["origin"],
            "old_sha256": original["sha256"], "findings": rows, "additional": extra,
            "changes": changes, "return_blocks": current, "warnings": warnings,
            "prior_limitations": review["limitations"]}, decisions


CSS = """
*{box-sizing:border-box}body{margin:0 auto;width:min(94%,1060px);color:#173b36;background:#f7f6ef;
font:16px/1.75 'Segoe UI','Microsoft YaHei',sans-serif;overflow-wrap:anywhere;padding:32px 8px 70px}
header{border-top:5px solid #135b51;padding-top:17px}h1{font-size:clamp(27px,4vw,44px);line-height:1.25;margin:12px 0}
h2{margin:34px 0 10px;font-size:21px}h3{font-size:17px;margin:10px 0}small,summary{color:#425e59}
a{color:#0b6153;text-underline-offset:4px}nav{display:flex;gap:24px;flex-wrap:wrap}
article,details{background:#fffefa;padding:18px 22px;border:1px solid #cad6cd;margin:12px 0}
mark{background:#ffdfa1;color:#532a10}strong{color:#914423}blockquote{border-left:3px solid #bad4ca;margin:12px 0;padding-left:12px}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:20px}.grid div{min-width:0;background:#f8f2e7;padding:14px}
.grid div+div{background:#edf5f0}p{margin:9px 0;white-space:pre-wrap}summary{cursor:pointer}
:target{outline:2px solid #b6713f;outline-offset:4px}section:target{outline:0}
@media(max-width:700px){.grid{grid-template-columns:1fr}article,details{padding:15px}}
@media print{nav{display:none}body{width:100%;padding:0;font:11pt/1.45 serif}article,h2{break-inside:avoid}h2{break-after:avoid}}
"""


def page(result):
    def block(b, side="new_labels", other=None):
        value = b["text"]
        content = esc(value)
        if other is not None and len(value) + len(other) < 3000:
            content = "".join(esc(value[i:j]) if tag == "equal" else
                              "<mark>" + esc(value[i:j]) + "</mark>"
                              for tag, i, j, _, _ in SequenceMatcher(None, value, other, autojunk=False).get_opcodes()
                              if i < j)
        return f'<p><small>{esc(result[side][b["id"]])}</small><br>{content}</p>'

    def evidence(items):
        return "".join(f'<blockquote><a href="#{esc(x["block_id"])}">{esc(result["new_labels"][x["block_id"]])}</a>　'
                       f'{esc(x["quote"])}</blockquote>' for x in items)

    title = esc(result["title"])
    origin = "合成教学案例" if result["origin"] == "synthetic" else "用户提供材料"
    parts = ['<!doctype html><html lang="zh-CN"><meta charset="utf-8">',
             '<meta name="viewport" content="width=device-width,initial-scale=1">',
             """<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">""",
             f'<title>{title} · 返稿复核</title><style>{CSS}</style><body><header>专利第二意见　/　{origin}',
             f'<h1>{title}　返稿复核</h1><small>原稿 {result["old_sha256"][:12]} → 返稿 {result["revision_sha256"][:12]}</small>',
             '<p>逐项核对上轮问题，再检查清单之外的变化。段落差异由程序计算，回应状态来自复核记录。原句消失或保留都不能证明问题已经解决。</p>',
             f'<nav><a href="#issues">上轮意见 {len(result["findings"])}</a><a href="#changes">变化区段 {len(result["changes"])}</a>'
             f'<a href="#added">新增提问 {len(result["additional"])}</a><a href="#text">返稿全文</a></nav></header>',
             '<section id="issues"><h2>上轮问题有回应吗？</h2>']
    if not result["findings"]:
        parts.append("<p>上轮没有列出问题。仍需核对本次变化。</p>")
    for item in result["findings"]:
        parts += [f'<article><strong>{item["id"]}　{STATUS[item["status"]]}</strong>',
                  "　上轮可选" if item["optional"] else "", f'<h3>{esc(item["question"])}</h3>']
        if item["reason"]:
            parts.append(f'<p>{esc(item["reason"])}</p>')
        if item["evidence"]:
            parts.append("<small>本次判断的返稿依据</small>" + evidence(item["evidence"]))
        parts.append("<details><summary>核对上轮申请稿引文及去向</summary>")
        for a in item["anchors"]:
            target = a["current"]
            link = f'　<a href="#{target}">{esc(result["new_labels"][target])}</a>' if target else ""
            parts.append(f'<p>{esc(result["old_labels"][a["block_id"]])}　{MATCH[a["match"]]}{link}<br>{esc(a["quote"])}</p>')
        if not item["anchors"]:
            parts.append("上轮没有可追踪的申请稿引文，请核对其他材料。")
        parts.append("</details></article>")
    parts.append('</section><section id="changes"><h2>逐段对照</h2>')
    if not result["changes"]:
        parts.append("<p>抽取的正文没有逐段变化。格式、附图和其他未抽取部分需要另行检查。</p>")
    for change in result["changes"]:
        parts.append(f'<article><strong>{CHANGE[change["kind"]]}</strong><div class="grid">')
        for label, key in (("原稿", "before"), ("返稿", "after")):
            side, opposite = ("old_labels", "after") if key == "before" else ("new_labels", "before")
            paired = len(change[key]) == len(change[opposite])
            rows = [block(b, side, change[opposite][i]["text"] if paired else None)
                    for i, b in enumerate(change[key])]
            parts.append(f"<div><b>{label}</b>" + ("".join(rows) or "<p>此处无对应段落</p>") + "</div>")
        parts.append("</div></article>")
    parts.append('</section><section id="added"><h2>这次还要问什么？</h2>')
    for i in result["additional"]:
        parts.append(f'<article>{esc(i["question"])}{evidence(i["evidence"])}</article>')
    if not result["additional"]:
        parts.append("<p>未记录新增提问。请继续检查上轮清单以外的变化。</p>")
    parts.append('</section><h2>核对范围</h2><p>仅比较所抽取的两版申请稿。段落移动可能显示成删除和新增。技术材料沿用上轮，未核对变动的技术目标。未进行授权判断。</p>')
    parts.extend(f"<p>{esc(w)}</p>" for w in result["warnings"])
    parts.append("<details><summary>上轮复核限制与未完整执行的检查</summary>")
    parts.extend(f"<p>{esc(w)}</p>" for w in result["prior_limitations"] + result["prior_checks"])
    parts.append("</details>")
    parts.append('<section id="text"><h2>本次返稿全文</h2>')
    for b in result["return_blocks"]:
        parts.append(f'<article id="{esc(b["id"])}">{block(b)}<a href="#issues">回到上轮意见</a></article>')
    return "\n".join(parts + ["</section></body></html>"])


def write_result(out, result, decisions):
    out.mkdir(parents=True, exist_ok=False)
    for name, data in (("changes", result), ("decisions", decisions)):
        (out / (name+".json")).write_text(json.dumps(data, ensure_ascii=False, indent=2)+"\n",
                                          encoding="utf-8", newline="\n")
    (out/"index.html").write_text(page(result), encoding="utf-8", newline="\n")
    return {"status": "compared", "report": str(out / "index.html"), "changes": len(result["changes"]),
            "pending": sum(r["status"] == "pending" for r in result["findings"])}
