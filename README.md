# 专利第二意见 · Patent Second Opinion

![专利第二意见的核心工作流程](docs/preview.svg)

**收到专利稿，先看懂，再讨论。**

帮助发明人、申请人和 IP 从业者理解中国发明专利申请草稿，核对技术表达，形成有原文依据的代理师沟通清单。

这是一个可安装的 AI Skill，配有文档处理脚本、引文校验器和交互报告。模型负责语义复核，脚本负责材料版本、段落定位和报告生成。

**当前版本：0.1.0-alpha.1。** 已完成三份合成材料上的 AI 前向试用；尚未经过人工专业验收、真实用户验证或竞品效果对照。

[在线体验三个案例](https://kaifandi8-droid.github.io/patent-second-opinion/) · [下载 Alpha](https://github.com/kaifandi8-droid/patent-second-opinion/releases/tag/v0.1.0-alpha.1) · [English](README.en.md) · [使用说明](docs/usage.md) · [验证记录](docs/evaluation.md)

## 一次复核，你会拿到什么

- **稿件解读**：用容易理解的语言解释独权组合、从权附加限定和说明书记载。
- **技术对应表**：对照所给技术材料，指出要点写在哪里；只有申请稿也能开始。
- **有依据的发现**：每项附原文、影响、合理解释与待确认问题，允许零项发现。
- **可编辑的沟通清单**：同一份意见生成 HTML 和 Markdown；点击引用即可核对原文。

实际输出与演示使用同一套报告模板：连续正文、分项复核意见、技术对照表及原文侧栏。可通过浏览器“打印 / PDF”保存 A4 版式，保留当前沟通清单与完整引用索引。

没有“专利质量 90 分”，也不以问题数量衡量效果。范围较窄可能是已确认的保护策略。

## 先看效果

打开 [在线演示](https://kaifandi8-droid.github.io/patent-second-opinion/)，即可体验三个报告的原文定位、沟通清单编辑与打印功能。不需要安装依赖、提供 API Key 或上传文件。演示展示的是合成案例的已有报告，不提供在线上传或实时分析。

也可以从 [Alpha 下载页](https://github.com/kaifandi8-droid/patent-second-opinion/releases/tag/v0.1.0-alpha.1) 获取试用包，解压后在浏览器打开 **demo/index.html**。离线报告与在线演示使用相同内容。

| 案例 | 场景 | 本次 AI 输出 |
| --- | --- | --- |
| [冷链终端](demo/offline-coldstore/report.html) | 申请稿＋技术材料 | 提出断网本地报警在权利要求中的安排问题 |
| [双传感器](demo/deliberate-limit/report.html) | 已确认合理限定 | 零项发现，保留复核范围与限制 |
| [巡检终端](demo/draft-only/report.html) | 只有申请稿 | 提醒确认五分钟与两小时上传周期的关系 |

全部是明确标记的合成教学材料。报告使用实际 AI 输出生成，重建示例是回放已有意见，不是重新调用模型。

## 用在自己的材料上

需要 **Python 3.10+**，以及能读取本地文件、执行脚本的 AI 宿主。脚本没有第三方 Python 依赖。

1. 将整个 **skills/patent-second-opinion/** 目录复制到宿主配置的 Skill 目录，保留 scripts、references、assets 和 agents 子目录。宿主的安装入口和刷新方式以其当前说明为准。
2. 在新会话调用 **patent-second-opinion**，给出本次申请稿及可选技术材料的位置。
3. 说明稿件是否处于提交前阶段，等待生成 report.html 与 report.md。

可以直接这样说：

> 使用专利第二意见复核我指定的申请稿。它是中国发明专利提交前草稿，技术说明也在附件中。请解释关键限定，对照技术要点，生成能回查原文的报告和代理师沟通清单。材料不足的地方明确说明。

无需先安装的开发试用：让宿主读取仓库内的 **skills/patent-second-opinion/SKILL.md**，按其流程处理你明确指定的材料。本项目的前向试用采用这种方式；未宣称验证所有宿主的自动发现或安装机制。

支持 UTF-8 TXT、Markdown 和受限的普通 DOCX。未处理修订、自动编号、字体编码符号等会拒绝输入，具体见使用说明。PDF、扫描 OCR、复杂公式与附图识别暂不支持；其他抽取限制进入报告。

## 可复现演示

在项目根目录运行：

    python -X utf8 tools/rebuild_examples.py --out outputs/demo-replay
    python -X utf8 -m unittest discover -s tests -v

第一条命令校验已保存的材料包与 AI 意见，重新生成三个报告；不会调用模型。输出目录应为新目录。

实际新案需按 Skill 完成模型复核，中间结果格式见 [result-format.md](skills/patent-second-opinion/references/result-format.md)。只有 prepare、validate、render 脚本，不能独立产生专业意见。

## 材料与边界

辅助脚本不联网；语义分析使用你选择的 AI 宿主，其数据策略和模型能力仍适用。**HTML 报告嵌入本次全部抽取原文**，分享前应按原始材料的保密要求处理。公开示例不含客户案件或企业交付资产。

引文校验证明引用存在于指定版本，不能证明模型推理正确。首版不执行专利检索、OA 答复、权利要求重写、FTO、授权概率或最终法律意见；报告列出实际执行、部分执行和未执行的检查。

## 参与改进

欢迎反馈具体误报、遗漏、难理解的表述和安装问题。请提供可公开的最小复现材料、工具版本、宿主/模型、预期与实际表现；不要在公开 Issue 上传未公开发明、客户材料或密钥。

下一项候选扩展是“收到修改稿后，原问题是否解决、又发生了哪些变化”。真实使用反馈决定优先级。

项目代码、Skill、原创模板和合成案例采用 [MIT License](LICENSE)。外链法律文件和第三方服务不属于本项目许可范围。
