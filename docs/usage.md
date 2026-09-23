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

打开 report.html，正文采用连续的报告版式。点击“[编号] 申请稿 · 第几段”等引用，可以定位并高亮右侧原文；手机上会跳到原文区。“合理解释”直接列在复核发现中，逐字依据可展开。技术对应表按独立权利要求、从属权利要求和说明书区分位置，不自动表示保护充分。

在沟通清单中调整措辞，复制或导出后再自行分享。编辑不自动保存，刷新页面前应先复制或导出。Markdown 下载对应原始报告，编辑后的清单单独导出。

右上角“打印 / PDF”调用浏览器打印，可选择另存为 PDF。A4 版式保留报告正文、当前编辑的沟通清单和完整引用索引，隐藏网页导航及原文侧栏；原文侧栏中的完整材料不会全部附在 PDF 中。引用索引按逐字引文编号，同一段落的不同引文可以有不同编号。打印对话框若有额外网址或日期，可关闭浏览器“页眉和页脚”选项。

新版已在 Windows Edge 的无头浏览器中验证清单下载落盘、A4 PDF 内容与分页；普通打印对话框和其他浏览器仍需实测。部分内置浏览器可能限制下载；可复制清单，原始 Markdown 也已经由 CLI 保存在 report.md。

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
    python -X utf8 tools/build_release.py --out dist/patent-second-opinion-0.1.0-alpha.1.zip

所有输出位置须没有同名成果。构建脚本按明确文件清单打包，并校验演示与当前渲染器一致。它不创建 GitHub 仓库、不推送、不上传。
