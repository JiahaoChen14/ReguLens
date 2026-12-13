> 历史记录。本文的德语、双语方案、测试结果及后续开发建议均属于当时的实现。当前约定见 [README](../../README.md)、[AGENTS.md](../../AGENTS.md) 和 [英文知识库报告](stage_02_english_only.md)。

# Stage 02 交接

Stage 02.1 已发布可供 Stage 03 使用的知识库快照，19 项自动化测试通过。参见 [Stage 02.1 交接](stage_02.1.md) 的数据、读取接口、验收结果与待人工核验事项。

以下保留 Stage 02 原型交接的历史记录。

## Stage 02 原型记录：当时尚未验收

## 输入与发现

项目根为 `ReguLens_stage01_starter`。原始资料及 manifest 的所有文件 SHA256 在生成前检查；不匹配即终止。DE Formex `PROD.SEQ=001.002.0`，EN 为 `001.001.0`。实际根节点 `CONS.ACT`，正文 `CONS.DOC/ENACTING.TERMS/DIVISION/ARTICLE`，段落 `PARAG`、`ALINEA`，列表 `LIST/ITEM/NP`；附件 `CONS.ANNEX/CONTENTS`；`PREAMBLE` 为空，因此该整合文件不包含 recitals。附件及列表还包含 `GR.SEQ`、表格等结构。没有取得另一份带序言的官方原始版本。

## 当前产物与数据契约

运行 `G:\AI\envs\regulens\python.exe scripts/build_knowledge.py`，生成 `data/processed/chunks.jsonl` 和 `data/processed/knowledge.sqlite3`。JSONL 包含 chunk_id、celex、language、document_version、chapter、section、article、paragraph、annex、point、structure_path、unit_type、title、text、source_url、source_file、source_xml_locator、raw_file_hash。ID 为 CELEX、语言、语言版本与结构路径的 SHA256。SQLite 有 documents、chunks、bilingual_mapping；索引支持语言、版本、Article、Paragraph 查询。`src/regulens/knowledge.py` 的 `query(db, language=..., article=..., paragraph=..., version=...)` 是暂定只读接口。

文本当前为 ElementTree 的 `itertext()` 直接拼接，保留 XML 文本节点的字符和顺序，但不插入原 XML 没有的显示分隔符：例如列表编号与正文会相连，不应视作排版完整的最终文本。标题、编号和完整元素可通过 XML 定位回溯。当前不是最终数据契约，禁止作为第三阶段正式语料。

## 实测

`G:\AI\envs\regulens\python.exe -m unittest discover -s tests -v`：11 项通过（9 项原有、2 项新增）。每种语言 590 条：553 Paragraph、23 Article 内 ALINEA、14 整个 Annex；Article 各 119 个。553 个 Article/Paragraph 键标记 aligned，37 个路径 unverified。数字只代表结构路径对应，尚非法律语义验证。测试检查德英 Article 1(2)、5(1)、6(1) 的输出与本地官方 Formex 源节点逐字符一致，并检查 Article 1(2) 映射及重复生成 ID 稳定性。尚未与在线官方页面逐项对照，未测所有特殊字符、列表和覆盖率，不能视为完整验收。

## Bad cases 与未完成事项

- Article 3 德语约 19,285 字符，定义列表未拆分；整附件也未按独立条款拆分，超过合理 chunk 大小。
- 列表 points、嵌套 subpoints、附件内部层级和独立 subparagraph 未建模，`point` 当前始终为 null；标题未作为完整结构节点保留。
- 直接连接 XML 文本使编号与正文及列表项之间缺少显示边界；必须设计可无损回溯的结构化文本片段。
- 未建立条款引用关系表，也没有引用抽取或校验。
- 未提取 Recitals；当前 Formex 没有序言，需要获取并验证同一法规的官方原始版本，将版本来源分开记录。
- 当前只对编号段落做结构键映射，37 条待核验。未检查映射条款内部结构是否相同；不能将 aligned 等同于人工验证的语义等价。
- 未对每个引用文本做线上官方页面对照、全量覆盖率或异常计数验证。构建脚本输出直接覆盖当前生成文件，构建中断可能留下不一致产物，需改为临时构建和原子发布。
- 原始日期未提取为生效日期；manifest 中 consolidation_start_date 是整合版本起始日期，不能称为法规生效日期。

下一步先解决以上问题，增加结构和边界验证、引用关系、覆盖率及已知条款官方页面比对，再发布稳定接口与验收报告。尚未开发 Agent 或 embedding。

> **Historical** · 新评测遵循 [Evaluation Framework V2](../evaluations/README.md)。
