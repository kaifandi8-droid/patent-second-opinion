# review.json 合同 1.0
保存一个 JSON 对象，不含 Markdown 围栏。除特别说明外各字段必需，列表可以为空。
只用真实 bundle 的指纹、case.id 和段落 ID。

- schema_version: "1.0"
- bundle_sha256: 与材料包相同
- case_id: 与 case.id 相同
- provenance: 含 reviewer_kind（ai / human / ai_with_human_review）、model、method、skill_version 四个非空字符串。自动 Agent 使用 ai，method 为 skill-guided，版本为 0.2.0-alpha.1。模型未知写 unknown，未人工审阅不得声称有人审阅。
- reviewed_block_ids: 实际阅读的唯一段落 ID 列表。
- overview: 含 summary（优先两至三句的易懂总结，保留方案、重点及必要边界）、key_limitations 列表。每个限定含 text、evidence（引申请稿）。
  - 新意见另填 focus 对象。goal 为一句技术目标，未对照技术材料时只概括稿件。evidence 选取少量连续短引文，包含申请稿，已做或部分做过技术对照时还要引技术材料。没有必问项时 reason 必填，用一句话说明依据或材料边界。不要把问题另写进 goal。
  - 兼容没有 focus 的旧版 1.0 意见。此时显示稿件摘要和已有引文，不自动推断发明人意图。
- technical_map: 每项含 point、basis、source_evidence、locations、note。
  - basis 为 technical_material 或 draft_only，source_evidence 分别引用技术材料或申请稿。
  - locations 列表每项含 kind（independent_claim / dependent_claim / description / paragraph）、label（如权利要求1）、evidence（引申请稿）。结构不明时用 paragraph 和抽取段序。不同编号宜分项。报告按原稿生成位置，明确的章节或编号冲突会被拒绝，重号和未识别编号只显示材料名及抽取段序。独权、从权归类仍由复核者判断。
  - 未定位时 locations 为空，note 解释已读范围和不确定性，不补造依据。
- findings: 每项含 id（唯一 F1、F2…）、status（confirmed_issue / risk / question）、priority（high / medium / low）、title、observation、impact、alternative_explanation、question、evidence。所有文本非空。question 能直接供沟通。未明确的背景只能作为可能解释，不能断言。允许空 findings。
  - 有 focus 时每条发现须填 scope。cross_material 对照技术目标和申请稿，evidence 必须同时引用两侧。draft_only 只比较稿内文字，只能引用申请稿。旧记录未声明 scope 时不推断比较类型。
  - status 为 question 且 priority 为 low 的条目只作后续可选提示，不放入默认清单。当前需要答复的问题按优先级排列，同级保持输入顺序。首屏复用第一条问题。
- checks: 六项，每项含 id、status（performed / limited / not_performed）、note。
  - id 恰好为 claim_reading、technical_alignment、internal_consistency、figures、prior_art、legal_opinion。
  - 首版后三项必须 not_performed。无技术材料时 technical_alignment 也必须 not_performed。
  - technical_alignment 标为 performed 或 limited 时，technical_map 至少有一个以 technical_material 为依据的要点。这项检查不能证明对照充分。确实未找到稿内对应处时保留空 locations 并交代已查范围。
- limitations: 非空文本组成的列表；脚本另加入抽取警告。

evidence 必须是非空列表，每项含 block_id、quote 两个非空字符串。
quote 是指定段落中的逐字连续子串，不能改写、拼接段落或自行加入省略号。
示意形状：{"block_id":"draft:p0002","quote":"替换成实际原文"}。示意文字不能作为真实引用。
脚本校验结构与引文存在，不裁定语义正确性。
