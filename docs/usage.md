# 使用与复现

## 最省事的入口

向能访问本地文件的 AI 宿主提供本仓库的 skills/patent-second-opinion/SKILL.md 与你指定的案件材料，让它按 Skill 完成流程。安装后可直接按名称调用；宿主自动发现/刷新方式以其配置为准。

不要只执行脚本就期待出现复核意见。脚本负责准备、校验、渲染，模型负责阅读、理解和形成 review.json。

## 手动查看流程

以下命令在项目根目录执行。Windows 建议保留 -X utf8，避免中文输出编码不一致。

准备示例输入：

    python -X utf8 skills/patent-second-opinion/scripts/pso.py prepare --draft examples/offline-coldstore/draft.md --technical examples/offline-coldstore/technical.md --case-id my-coldstore --title "冷链稿件复核" --stage pre-filing --synthetic --out outputs/my-coldstore

这只生成 bundle.json 和 reading.md。接着让 AI 按 SKILL.md、review-guide.md、result-format.md 阅读这个新材料包并生成对应的 review.json。

校验和生成报告：

    python -X utf8 skills/patent-second-opinion/scripts/pso.py validate --bundle outputs/my-coldstore/bundle.json --review outputs/my-coldstore/review.json
    python -X utf8 skills/patent-second-opinion/scripts/pso.py render --bundle outputs/my-coldstore/bundle.json --review outputs/my-coldstore/review.json --out outputs/my-coldstore/report

新材料包有新指纹，不可直接套用仓库中绑定旧指纹的 review.json。不要编辑指纹来绕过版本校验。

实际案件去掉 --synthetic。--technical 可重复或省略；未确认提交前阶段时省略 --stage，保留 unknown。

## 报告怎么用

打开 report.html，先看技术目标和最值得问代理师的一句话。只有申请稿时先看稿件描述和材料边界。已有明确取舍时，首屏会说明为什么可以暂不问。

电脑宽屏的原文摘录在右侧，窄屏在问题下方。点选摘录或正文引用会打开原文并高亮对应句子。选择“返回报告”或按 Esc 回到阅读位置。想通读材料时，选择“查看全文”。重号或无法可靠识别时显示材料名与抽取段序，可能与 Word 页码、印刷段号不同。独权、从权归类是复核意见。

低优先级策略提示默认收起，留在复核意见里，不放入默认沟通清单。没有必问项时清单留空，仍可补充。编辑后的清单用于两种 Word 导出、复制、TXT、完整 Markdown 下载和打印。原始首屏提问、意见、引用和磁盘上的原始 report.md 不随编辑改变。编辑不自动保存，刷新前请复制或导出。

### 把问题交给代理师，自己留复核记录

1. 打开 report.html，先点首屏摘录核对原文，再到“代理师沟通清单”修改提问和参考位置。网页不自动保存修改。
2. 导出代理师沟通单。文件保留案名、材料版本短标识、必要的范围提示、当前清单和可填写的回复表。删除的问题不会从报告中补回。清单为空时按钮停用，手动补充后恢复。发送前核对清单本身，系统不会替你脱敏。
3. 导出内部复核报告。正文编号指向文末摘录。当前清单与原始意见分开，删除清单文字不会删除内部意见和引用。缺材料和未检查的范围需要一起阅读。请勿直接把内部报告当沟通单发出。

命令行 render 也会生成 report.docx，有默认必问项时另生成 questions.docx。浏览器另存当前版本，不回写命令行原件。若内置浏览器拦截下载，在桌面浏览器打开本地 HTML 重试。两份文件均为独立的可编辑文档，不在原申请稿上做批注、修订或自动发送。

右上角“打印 / PDF”调用浏览器打印，可选择另存为 PDF。A4 版式将原文摘录放在摘要下方，保留报告正文、当前编辑的沟通清单和完整引用索引。PDF 不附整份材料。引用索引按逐字引文编号，同一段落的不同引文可以有不同编号。打印对话框若有额外网址或日期，可关闭浏览器“页眉和页脚”选项。

本地修订版在 Windows Edge 无头模式下检查了清单下载、完整 Markdown 下载和 A4 PDF 清单内容。部分内置浏览器可能限制下载。原始 Markdown 也已由 CLI 保存在 report.md。

HTML 嵌入全部抽取原文；分享一份报告可能相当于分享全部案件文本。材料是否适合交给当前 AI 宿主，应由使用者依据授权和保密要求决定。

## 输入限制

- 单个输入不超过 20 MiB，总抽取文本不超过 180000 字符；超限报错，不截断后声称读完。
- DOCX 正文段落与表格行按文档顺序抽取；样式、布局、合并单元格含义不构成可靠语义输入。
- 未处理的增删修订会报错。先保存经确认的干净版本，再复核。
- 表格增删/合并修订、格式修订也会报错。自动编号（含所用/默认段落样式中的编号）、字体编码符号和自定义 XML 正文结构无法可靠还原时拒绝输入；请提供经核对的普通文本副本。首版不声称支持任意 DOCX。
- 图片、公式、域、批注、页眉页脚、内容控件和嵌入对象可能不完整；提示进入材料包与最终报告。
- 不读取案件目录里的其他文件，不自动访问文档中的链接。PDF/OCR 当前不支持。

材料角色、法域、版本冲突或程序阶段影响任务时先澄清。缺少权利要求或读取不全时，模型应缩小范围并明确未执行；零项发现不能替代失败状态。

## 维护与构建

    python -X utf8 -m unittest discover -s tests -v
    python -X utf8 tools/rebuild_examples.py --out outputs/rebuilt-examples
    python -X utf8 tools/rebuild_examples.py --original-reviews --out outputs/original-examples
    python -X utf8 tools/build_release.py --out dist/patent-second-opinion-0.2.0-alpha.1.zip

默认回放三份作者反馈修订意见；--original-reviews 回放保留的原始 AI 意见，包括案例2的零项发现。两种命令都只是重新渲染已保存意见，不执行新的模型分析。

所有输出位置须没有同名成果。构建脚本按明确文件清单打包，并校验演示与当前渲染器一致。它不创建 GitHub 仓库、不推送、不上传。

## 原稿批注与返稿复核

[完整示例与命令](followup.md)
