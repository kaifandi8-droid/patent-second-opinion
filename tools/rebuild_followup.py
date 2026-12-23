"""Replay a synthetic return review and comment the matching DOCX, without a model."""
import argparse
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CASE = ROOT / "examples/offline-coldstore"
SCRIPTS = ROOT / "skills/patent-second-opinion/scripts"
sys.path.insert(0, str(SCRIPTS))
from word_export import PARTS, START, END, para


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2)+"\n", encoding="utf-8", newline="\n")


def run(*args):
    subprocess.run([sys.executable, "-B", "-X", "utf8", str(SCRIPTS/"pso.py"), *map(str, args)],
                   check=True, stdout=subprocess.DEVNULL)


def docx(title, doc, path):
    elements = [para("冷链采集终端　" + title, "Title")]
    for block in doc["blocks"][1:]:
        s = block["text"]
        elements.append(para(s[2:], "Heading1") if s.startswith("# ") else para(s))
    with zipfile.ZipFile(path, "x") as z:
        for name, content in {**PARTS, "word/document.xml": START+"".join(elements)+END}.items():
            z.writestr(zipfile.ZipInfo(name), content.encode("utf8"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True)
    out = Path(parser.parse_args().out)
    out.mkdir(parents=True, exist_ok=False)
    original = read(CASE/"reference/bundle.json")["documents"][0]
    docx("初稿 A", original, out/"original.docx")
    run("prepare", "--draft", out/"original.docx", "--technical", CASE/"technical.md",
        "--case-id", "offline-coldstore", "--title", "冷链终端", "--synthetic", "--stage", "pre-filing",
        "--out", out/"prior")
    bundle = out/"prior/bundle.json"
    review = read(CASE/"author-revision/review.json")
    # This fixture alone replays a saved synthetic review on the same text.
    # Verify that only the title and heading markup changed before rebinding.
    doc = read(bundle)
    if any(a["text"].removeprefix("# ") != b["text"] for a, b in
           zip(original["blocks"][1:], doc["documents"][0]["blocks"][1:], strict=True)):
        raise ValueError("Source fixture changed")
    review["bundle_sha256"] = doc["bundle_sha256"]
    review["provenance"]["method"] = "合成案例改为 DOCX 后回放原有意见，未重新运行模型。"
    prior = out/"prior/review.json"
    save(prior, review)
    anchors = {"F1": next(r for r in review["findings"][0]["evidence"] if r["block_id"] == "draft:p0005")}
    save(out/"anchors.json", anchors)
    common = ["--bundle", bundle, "--review", prior]
    run("annotate", *common, "--draft", out/"original.docx", "--anchors", out/"anchors.json", "--out", out/"comments")
    returned = original["blocks"]
    returned[1]["text"] = returned[1]["text"].replace("初稿 A", "返稿 B")
    returned[4]["text"] = returned[4]["text"].replace("将所述采样值存入本地存储器", "由本地控制器判断是否超温，并将所述采样值存入本地存储器")
    returned[5]["text"] = returned[5]["text"].replace("一分钟", "十分钟")
    docx("返稿 B", original, out/"returned.docx")
    common += ["--revision", out/"returned.docx"]
    run("recheck", *common, "--out", out/"pending")
    decisions = read(out/"pending/decisions.json")
    decisions["items"][0].update(status="partial",
        reason="教学判断：返稿权利要求 2 增加了断网时由本地控制器判断超温的步骤，仍需确认是否有意让现场蜂鸣只出现在说明书中。请代理师说明与权利要求 1 的云端指令如何衔接。",
        evidence=[{"block_id":"draft:p0005", "quote":"由本地控制器判断是否超温"},
                  {"block_id":"draft:p0010", "quote":"超过阈值时直接驱动蜂鸣器"}])
    decisions["additional"].append({"question":"权利要求 3 的采样周期从一分钟变为十分钟。这项变化是否经过研发确认？",
        "evidence":[{"block_id":"draft:p0006", "quote":"采样周期为十分钟"}]})
    save(out/"reviewed.json", decisions)
    run("recheck", *common, "--decisions", out/"reviewed.json", "--out", out/"checked")
    public = out/"demo"
    public.mkdir()
    for rel in ("original.docx","returned.docx","comments/annotated.docx","checked/index.html"):
        shutil.copyfile(out/rel, public/Path(rel).name)


if __name__ == "__main__":
    main()
