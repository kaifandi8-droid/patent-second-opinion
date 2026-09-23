# review.json 合同 1.0
保存一个 JSON 对象，不含 Markdown 围栏。除特别说明外各字段必需，列表可以为空。
只用真实 bundle 的指纹、case.id 和段落 ID。

- schema_version: "1.0"
- bundle_sha256: 与材料包相同
- case_id: 与 case.id 相同
- provenance: 含 reviewer_kind（ai / human / ai_with_human_review）、model、method、skill_version 四个非空字符串。自动 Agent 使用 ai，method 为 skill-guided，版本为 0.1.0-alpha.1。模型未知写 unknown，未人工审阅不得声称有人审阅。
- reviewed_block_ids: 实际阅读的唯一段落 ID 列表。
- overview: 含 summary（易懂总结）、key_limitations 列表。每个限定含 text、evidence（引申请稿）。
- technical_map: 每项含 point、basis、source_evidence、locations、note。
  - basis 为 technical_material 或 draft_only，source_evidence 分别引用技术材料或申请稿。
  - locations 列表每项含 kind（independent_claim / dependent_claim / description）、label（如权利要求1）、evidence（引申请稿）。
  - 未定位时 locations 为空，note 解释已读范围和不确定性，不补造依据。
- findings: 每项含 id（唯一 F1、F2…）、status（confirmed_issue / risk / question）、priority（high / medium / low）、title、observation、impact、alternative_explanation、question、evidence。所有文本非空。question 能直接供沟通。未明确的背景只能作为可能解释，不能断言。允许空 findings。
- checks: 六项，每项含 id、status（performed / limited / not_performed）、note。
  - id 恰好为 claim_reading、technical_alignment、internal_consistency、figures、prior_art、legal_opinion。
  - 首版后三项必须 not_performed。无技术材料时 technical_alignment 也必须 not_performed。
- limitations: 非空文本组成的列表；脚本另加入抽取警告。

evidence 必须是非空列表，每项含 block_id、quote 两个非空字符串。
quote 是指定段落中的逐字连续子串，不能改写、拼接段落或自行加入省略号。
示意形状：{"block_id":"draft:p0002","quote":"替换成实际原文"}。示意文字不能作为真实引用。
脚本校验结构与引文存在，不裁定语义正确性。
