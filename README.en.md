# Patent Second Opinion

![Patent Second Opinion workflow](docs/preview.svg)

**Understand the draft. Check the evidence. Ask better questions.**

A portable AI Skill for reviewing Chinese invention patent application drafts. It helps inventors, applicants and IP practitioners explain claim limitations, compare supplied technical material and prepare questions for their patent attorney.

[中文](README.md) · [Live examples](https://kaifandi8-droid.github.io/patent-second-opinion/) · [Download Alpha](https://github.com/kaifandi8-droid/patent-second-opinion/releases/tag/v0.1.0-alpha.1) · [Validation record](docs/evaluation.md)

Version **0.1.0-alpha.1** is a public alpha. Three synthetic cases have been reviewed by AI agents using the Skill. Human professional acceptance, real-user validation and comparative benchmarks are still pending.

## What it produces

- A plain-language explanation of the draft.
- Technical points mapped to independent claims, dependent claims or the description.
- Evidence-linked findings with alternative explanations and explicit uncertainty.
- An editable question list and matching HTML/Markdown reports.

Examples and new cases share the same report template: continuous document layout, structured review findings, technical-location tables and an adjacent source viewer. Browser printing provides an A4 layout with the current edited question list and a complete quotation index.

Zero findings is a valid outcome. Narrower claims are not automatically mistakes. A statement in the description does not automatically establish claim coverage.

## Try it

Open the [live demo](https://kaifandi8-droid.github.io/patent-second-opinion/) to explore source citations, edit the question list and print a report. These are saved reports from synthetic cases; the website does not accept uploads or run a new AI review.

For offline use, get the package from the [Alpha release](https://github.com/kaifandi8-droid/patent-second-opinion/releases/tag/v0.1.0-alpha.1), extract it and open **demo/index.html** locally. The online and offline reports contain the same material.

For your own case, copy the complete **skills/patent-second-opinion/** folder into the Skill directory configured by your AI host, then invoke **patent-second-opinion** with explicit input paths. It needs Python 3.10+ and a host that can read files and run scripts. You can also ask the host to read the repository's SKILL.md directly.

The helper scripts use only the Python standard library. The host model performs the semantic review. No separate API key is required by the scripts, but the host's subscription, model access and data policies apply.

Supported inputs: UTF-8 text, Markdown and a limited subset of ordinary DOCX. Unresolved tracked changes, automatic numbering, font-encoded symbols and custom XML are rejected; see the usage guide. PDF/OCR, images and complex formulas are not supported in this alpha. Reports disclose other extraction limits.

To rebuild the saved examples without calling a model:

    python -X utf8 tools/rebuild_examples.py --out outputs/demo-replay
    python -X utf8 -m unittest discover -s tests -v

This is a replay of saved AI outputs, not a new review. Cross-host discovery and installation have not been exhaustively tested.

## Scope and privacy

Citation validation checks exact text and bundle identity, not reasoning or legal accuracy. This alpha does not perform prior-art search, office-action response, FTO, claim rewriting or final legal assessment.

The helper scripts make no network calls. Your AI host may process materials remotely. **Each HTML report contains the complete extracted source text**; treat sharing it as sharing those materials.

All included examples are original synthetic teaching materials. They are not real client cases, granted-patent benchmarks or accuracy evidence. Feedback should use authorized, nonconfidential reproduction material.

MIT licensed. No claim of exclusivity or superiority over existing patent review products.
