# Patent Second Opinion

**Trace a review question from the inventor’s intent to the returned draft.** An open-source skill for inventors and in-house IP teams reviewing Chinese invention applications before filing.

[Guided tour](https://kaifandi8-droid.github.io/patent-second-opinion/#en) · [Revision comparison](https://kaifandi8-droid.github.io/patent-second-opinion/return-review/) · [Download v0.2.0-alpha.1](https://kaifandi8-droid.github.io/patent-second-opinion/downloads/patent-second-opinion-v0.2.0-alpha.1.zip) · [中文](README.md)

## A truck loses its signal. Will the driver hear an alarm?

The inventor needs an immediate warning. Claim 1 relies on a cloud decision. Claim 2 adds local storage and later upload. The description also mentions a local controller that can sound the buzzer.

1. [Trace the evidence](https://kaifandi8-droid.github.io/patent-second-opinion/offline-coldstore/report.html). Check the exact wording before deciding whether to ask counsel.
2. [Open the annotated Word copy](https://kaifandi8-droid.github.io/patent-second-opinion/return-review/annotated.docx). The selected question is anchored to claim 2. The application text is unchanged.
3. [Compare the returned draft](https://kaifandi8-droid.github.io/patent-second-opinion/return-review/#changes). Counsel added the local temperature check. The example reviewer still wants to clarify the audible warning. A separate change moved the sampling interval from one minute to ten.

The other examples show why a deliberate restriction can be left alone and why an inconsistency without the technical notes should trigger a question. The tour is bilingual. The reports and documents are in Chinese. All examples are synthetic.

## Run locally

Use Python 3.10+ and a host that can read files and run scripts. Extract the download and copy the entire `skills/patent-second-opinion` directory to your host’s skills folder. Start a fresh session. No extra Python packages are needed.

Ask the host to review a draft with optional technical notes. Retain the original bundle and review JSON. Specify the finding and the exact draft passage to annotate. For a returned version, ask the host to recheck outstanding questions and identify changes outside the original list. The [replay guide](docs/followup.md) includes working CLI examples.

- Internal HTML and Word reports preserve the original reasoning and sources. The separate Word question sheet uses the current list and leaves room for counsel to reply. No external sheet is generated for an empty list.
- Annotations require the exact original DOCX and a unique match within the selected plain paragraph. Existing comments, unresolved revisions, tables and some complex structures are unsupported. The annotated copy retains original content and metadata.
- The host evaluates meaning. The local scripts compare text and verify citations, not the reasoning behind them. The website accepts no uploads. Confirm your host’s data policy before providing confidential material.

This is an alpha. Professional blind review, first-time user testing and controlled comparisons are pending. It does not provide legal advice or rewrite claims automatically.

[Evaluation](docs/evaluation.md) · [Changes](CHANGELOG.md) · [MIT](LICENSE)
