# 从上轮意见到返稿

下例从仓库根目录执行。只需 Python 3.10+。脚本不会调用模型。首次体验可直接打开 demo/return-review/index.html。

## 用合成样稿走一遍

```sh
python -X utf8 tools/rebuild_followup.py --out runs/round1
```

命令会生成教学初稿、原生批注副本、模拟返稿和两种状态的复核页。先看 pending/index.html，所有问题待确认。再看 checked/index.html，F1 显示部分回应，并有一个新增提问。这些判断来自明确编写的教学记录，不能当成模型测评。原件和带批注副本在 demo 子目录下。

## 在初稿选中一句话

用 prepare 建立材料包，宿主完成 review.json 后先 validate。批注定位文件是 JSON 对象。键为意见 ID，值从该意见的 evidence 里完整复制一条申请稿证据。只有列出的 ID 会写入，示例可见 runs/round1/anchors.json。

```sh
python -X utf8 skills/patent-second-opinion/scripts/pso.py annotate --bundle runs/round1/prior/bundle.json --review runs/round1/prior/review.json --draft runs/round1/original.docx --anchors runs/round1/anchors.json --out runs/commented
```

生成 annotated.docx 和 annotation.json。输出使用已保存的原问题，修改网页清单不会改变批注。必须是建立材料包时的同一份 DOCX。一个段落最多一条，目标段内重复或无法精确映射时整批停止。不会把技术交底的文字强行贴到近似段落。原稿保留，副本含原稿全部内容和元数据，应先检查再发送。

仅支持常规正文及跨普通文字片段的引文。带已有批注、未决修订、自动编号、表格、外部链接、签名、部分复杂格式的文件不自动写批注。可改用独立沟通单，或由用户先在副本中确认处理，再重新建包复核。不能沿用旧版本的指纹。

## 核对返稿

```sh
python -X utf8 skills/patent-second-opinion/scripts/pso.py recheck --bundle runs/round1/prior/bundle.json --review runs/round1/prior/review.json --revision runs/round1/returned.docx --out runs/pending
python -X utf8 skills/patent-second-opinion/scripts/pso.py recheck --bundle runs/round1/prior/bundle.json --review runs/round1/prior/review.json --revision runs/round1/returned.docx --decisions runs/round1/reviewed.json --out runs/checked
```

- 首次只做机械对照。changes.json 含全部抽取的返稿段落、差异和原句是否仍在。变化以段落为单位，移动可能显示为删除和新增，未抽取的图表和格式需另查。
- 复制本轮 decisions.json，保留三个指纹、全部上轮 ID 和顺序。将待确认项保留为 pending。复核后可标 addressed（已回应）、partial（部分回应）、unaddressed（未回应）、deferred（保留原安排）。除 pending 外必须写 reason 和至少一条返稿 evidence，逐字核对 block_id 与 quote。旧句消失不能单独证明问题已解决。
- 新增事项写入 additional，每项有 question 和返稿 evidence。用同一次运行的材料与判断文件生成另一份对照页。更换任一输入后重新建立待确认清单。输出必须使用新目录。
- 返稿只比较两版申请稿，旧技术材料并不代表本轮技术目标没有改变。遇到技术目标变化或缺失，另做全量复核。
