"""Build an allowlisted source package after verifying reproducible demos."""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CASES = ("offline-coldstore", "deliberate-limit", "draft-only")
VERSION = "0.2.0-alpha.1"
PUBLIC_FILES = [
    "README.md", "README.en.md", "LICENSE", ".gitignore",
    "docs/usage.md", "docs/architecture.md", "docs/evaluation.md", "docs/preview.svg",
    "tools/build_release.py", "tools/rebuild_examples.py", "tests/test_cli.py",
    "demo/index.html", "CHANGELOG.md", "docs/cover.svg", "docs/followup.md",
    "tools/rebuild_followup.py", "tests/test_followup.py",
    "skills/patent-second-opinion/scripts/annotate.py",
    "skills/patent-second-opinion/scripts/recheck.py",
    "demo/return-review/index.html", "demo/return-review/original.docx",
    "demo/return-review/returned.docx", "demo/return-review/annotated.docx",
    "skills/patent-second-opinion/SKILL.md",
    "skills/patent-second-opinion/agents/openai.yaml",
    "skills/patent-second-opinion/scripts/pso.py",
    "skills/patent-second-opinion/scripts/word_export.py",
    "skills/patent-second-opinion/assets/report.html",
    "skills/patent-second-opinion/references/review-guide.md",
    "skills/patent-second-opinion/references/result-format.md",
    "skills/patent-second-opinion/references/cn-sources.md",
]
for case in CASES:
    PUBLIC_FILES.append("examples/" + case + "/draft.md")
    if case != "draft-only":
        PUBLIC_FILES.append("examples/" + case + "/technical.md")
    for filename in ("bundle.json", "review.json", "reading.md"):
        PUBLIC_FILES.append("examples/" + case + "/reference/" + filename)
    PUBLIC_FILES.append("examples/" + case + "/author-revision/review.json")
    for filename in ("report.html", "report.md", "validation.json"):
        PUBLIC_FILES.append("demo/" + case + "/" + filename)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    target = Path(args.out).resolve()
    if target.exists():
        parser.error("Release already exists; choose a new path.")
    for relative in PUBLIC_FILES:
        path = ROOT / relative
        if not path.is_file() or path.is_symlink():
            parser.error("Missing or nonregular allowlisted file: " + relative)
    samples = {}
    with tempfile.TemporaryDirectory(prefix="pso-build-") as temp:
        replay = Path(temp) / "replay"
        result = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "tools/rebuild_examples.py"),
                                 "--out", str(replay)], capture_output=True, text=True, encoding="utf-8")
        if result.returncode:
            parser.error("Demo replay failed: " + result.stderr)
        follow = Path(temp) / "followup"
        subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "tools/rebuild_followup.py"),
                        "--out", str(follow)], check=True)
        for name in ("index.html", "original.docx", "returned.docx", "annotated.docx"):
            a, b = follow/"demo"/name, ROOT/"demo/return-review"/name
            match = (a.read_text("utf8") == b.read_text("utf8") if name.endswith(".html")
                     else a.read_bytes() == b.read_bytes())
            if not match:
                parser.error("Stale follow-up example: " + name)
        for case in CASES:
            for filename in ("report.html", "report.md", "validation.json"):
                if (replay / case / filename).read_text("utf8") != (ROOT / "demo" / case / filename).read_text("utf8"):
                    parser.error("Stale demo: " + case + "/" + filename + ". Rebuild and inspect it first.")
            # Only public synthetic examples freshly rebuilt in the temporary
            # directory. Never collect DOCX files from the developer's workspace.
            expected = ["report.docx"] if case == "deliberate-limit" else ["report.docx", "questions.docx"]
            if sorted(p.name for p in (replay / case).glob("*.docx")) != sorted(expected):
                parser.error("Unexpected Word example set: " + case)
            for filename in expected:
                samples["demo/" + case + "/" + filename] = (replay / case / filename).read_bytes()
    contents = {relative: (ROOT / relative).read_bytes() for relative in sorted(PUBLIC_FILES)}
    contents.update(samples)
    manifest = {"version": VERSION, "files": [
        {"path": relative, "sha256": hashlib.sha256(content).hexdigest(), "bytes": len(content)}
        for relative, content in contents.items()
    ]}
    contents["MANIFEST.json"] = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    target.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(target, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        for relative, content in contents.items():
            info = zipfile.ZipInfo("patent-second-opinion/" + relative, date_time=(2026, 9, 20, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, content)
    print(json.dumps({"status": "built", "archive": str(target), "files": len(contents),
                      "sha256": hashlib.sha256(target.read_bytes()).hexdigest()}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
