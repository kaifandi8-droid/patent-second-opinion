"""Replay saved author revisions when present, or the original AI reviews on request.

Does not call a model or change source artifacts.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CASES = ("offline-coldstore", "deliberate-limit", "draft-only")
CLI = ROOT / "skills" / "patent-second-opinion" / "scripts" / "pso.py"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True)
    parser.add_argument("--original-reviews", action="store_true",
                        help="Replay the original forward-test reviews, including the zero-finding case.")
    args = parser.parse_args()
    output = Path(args.out).resolve()
    if output.exists():
        parser.error("Use a new output directory; existing results are not overwritten.")
    for case in CASES:
        source = ROOT / "examples" / case
        revision = source / "author-revision" / "review.json"
        use_revision = not args.original_reviews and revision.is_file()
        review = revision if use_revision else source / "reference" / "review.json"
        review_set = "author-revision" if use_revision else "original"
        bundle = json.loads((source / "reference" / "bundle.json").read_text(encoding="utf-8"))
        for document in bundle["documents"]:
            filename = document["filename"]
            if Path(filename).name != filename or filename not in ("draft.md", "technical.md"):
                parser.error("Unexpected example source filename.")
            digest = hashlib.sha256((source / filename).read_bytes()).hexdigest()
            if digest != document["sha256"]:
                parser.error("Example source changed: " + case + "/" + filename)
        command = [sys.executable, "-X", "utf8", str(CLI), "render",
                   "--bundle", str(source / "reference" / "bundle.json"),
                   "--review", str(review),
                   "--out", str(output / case)]
        result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8")
        if result.returncode:
            print(result.stderr, file=sys.stderr)
            return result.returncode
        metadata = json.loads(result.stdout)
        print(json.dumps({"case": case, "status": metadata["status"],
                          "review_set": review_set,
                          "review_file": review.relative_to(ROOT).as_posix(),
                          "citations": metadata["validation"]["citations_checked"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
