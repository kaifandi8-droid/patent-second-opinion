# 专利第二意见

[![从初稿到返稿，追踪每一个值得问的问题](docs/cover.svg)](https://kaifandi8-droid.github.io/patent-second-opinion/)

给发明人和企业知识产权团队的中国发明专利草稿复核工具。收到代理稿后，核对技术点写在了哪里，选择值得追问的原句。收到返稿后，再看上次的问题有没有得到回应。

**[在线试用](https://kaifandi8-droid.github.io/patent-second-opinion/)　·　[直接看返稿](https://kaifandi8-droid.github.io/patent-second-opinion/return-review/)　·　[下载完整试用包](https://kaifandi8-droid.github.io/patent-second-opinion/downloads/patent-second-opinion-v0.2.0-alpha.1.zip)　·　[English](README.en.md)**

`v0.2.0-alpha.1`　 Python 3.10+ 标准库　 /　 [MIT](LICENSE)　 /　 [验证记录](docs/evaluation.md)

## 一辆冷链车进了没有信号的仓库

研发同事希望温度超标时，司机当场就能听见蜂鸣声。你拿到代理师的初稿，看到权利要求 2 已经写了“通信中断”。

> 采集终端在通信中断时将所述采样值存入本地存储器，在通信恢复后按采集顺序上传。

这句话解释了数据怎么保存。谁来判断超温、何时触发蜂鸣，还得回到权利要求 1 和说明书第 [0003] 段核对。

| 你做的决定 | 打开一份真实格式的合成样稿 |
| --- | --- |
| **核原文**　权利要求 1 由云端判断，说明书另有本地判断和报警。 | [查看并点击原句](https://kaifandi8-droid.github.io/patent-second-opinion/offline-coldstore/report.html) |
| **留批注**　选中权利要求 2，问代理师是否有意只在说明书里安排本地报警。 | [原稿](https://kaifandi8-droid.github.io/patent-second-opinion/return-review/original.docx)　[带原生批注的副本](https://kaifandi8-droid.github.io/patent-second-opinion/return-review/annotated.docx) |
| **看返稿**　这次补了本地判断。现场蜂鸣怎么安排，仍需确认。采样周期也从一分钟改成了十分钟。 | [返稿](https://kaifandi8-droid.github.io/patent-second-opinion/return-review/returned.docx)　[两版并排看](https://kaifandi8-droid.github.io/patent-second-opinion/return-review/#changes) |

另两份案例展示何时可以少问一句。[双条件锁扣](https://kaifandi8-droid.github.io/patent-second-opinion/deliberate-limit/report.html)中的两个条件是研发有意保留的，沟通清单可以为空。[设备巡检](https://kaifandi8-droid.github.io/patent-second-opinion/draft-only/report.html)缺少原始技术材料，可以指出两种上传周期，却不能代替研发判断哪一种正确。

## 用自己的稿件

1. [下载并解压](https://kaifandi8-droid.github.io/patent-second-opinion/downloads/patent-second-opinion-v0.2.0-alpha.1.zip)，把整个 `skills/patent-second-opinion` 目录放入支持本地脚本的 AI 宿主技能目录。Codex 个人目录可用 `~/.agents/skills/`。在新会话里选择该技能。
2. 提供允许当前宿主处理的初稿和可选技术说明。支持普通 DOCX、UTF-8 TXT 或 Markdown。先试用时可直接用压缩包中的合成材料。
3. 保留本轮材料包和复核意见，下一轮用同一个项目目录继续。可直接这样提问。

> 请用专利第二意见复核这份提交前初稿。先核对断网报警，列出原文和其他可能解释。把内部意见与给代理师的问题分开。

> 请只把我选中的 F1 问题批注到初稿权利要求 2 对应的原句上，另存 DOCX 副本。

> 请把返稿与上轮材料包和意见逐项对照。每项给出返稿依据，再找出原清单外的变化。拿不准的保留待确认。

## 交付给谁

- **内部**　交互 HTML 可回查全文，Word 报告保留意见和引文索引，Markdown 便于归档。
- **代理师**　可编辑 Word 沟通单只附当前问题、必要提示和回复栏，空清单不生成。也可选定引文，生成保留原文的 Word 批注副本。
- **下一轮**　返稿对照页同时保留旧问题、逐段变化、回应理由与新问题。脚本不依据文字相似度自动关闭问题。

**使用边界**　静态网站展示合成样例，不接收稿件。语义复核由你选用的 AI 宿主完成，脚本在本地核对版本、引文和位置。原文匹配不能证明推理成立。HTML 含完整抽取文本，批注副本保留原稿和元数据。分享前请检查保密范围。

批注限普通、无既有批注或未决修订的 DOCX 正文，复杂结构会停止并说明原因。本工具不自动改写权利要求、代办申请或给出最终法律意见。专业盲评、首次用户验证与同条件竞品对照仍待完成。

[一步步复现](docs/usage.md)　·　[返稿与批注说明](docs/followup.md)　·　[版本变化](CHANGELOG.md)　·　[反馈问题](https://github.com/kaifandi8-droid/patent-second-opinion/issues)

反馈请使用可公开的最小合成例子，附上版本、预期和实际结果。请勿提交未公开发明、客户材料或密钥。
