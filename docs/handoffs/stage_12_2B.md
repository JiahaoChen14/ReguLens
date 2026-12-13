# ReguLens Stage 12.2B · Dev Gold 双轮审核

> **Historical** · 新评测遵循 [Evaluation Framework V2](../evaluations/README.md)。

21 道 Dev 题已完成 Codex 初审及 Qwen3.5 独立盲审。候选版 `1.0.0-draft.3` 有 46 条 Draft，签核字段均为空。原发行版文件和清单已保留。候选的 25 条 Locked Test 记录及行尾逐字节一致。 [原发行版](../../evaluation/datasets/agent_quality_v1.jsonl) · [候选 JSONL](../../evaluation/datasets/agent_quality_v1.0.0-draft.3.jsonl) · [候选 manifest](../../evaluation/datasets/agent_quality_v1.0.0-draft.3.manifest.json)

| 统计 | 题数 | 口径 |
| --- | ---: | --- |
| 原标注无须改动 | 6 | 候选保留原标注。 |
| 建议修改 | 15 | 候选包含至少一处标注变更。 |
| AI 有分歧 | 17 | 涵盖法律条件、可答性、评分粒度、证据或依赖。仅标签措辞不一致未单独计入。 |
| 需要法律专业仲裁 | 1 | 死亡和两天规则的双重触发，兼及行业限缩。 |
| 尚未完成 AI 双审 | 0 | 每题有通过结构及引用编号校验的独立响应。 |
| 尚未人工审核 | 21 | 20 项标记 `Pending`，1 项标记 `Requires Adjudication`。 |

各行允许重叠。候选有 31 条 Dev 必需主张、27 个必需证据组和 12 个辅助证据组。中英文轨继续共享中文参考答案。可答性继续使用现有布尔字段，部分可答范围和缺失事实记入逐题审核。新增证据各自列为必需或辅助，替代证据路径保留现状。 [既有标注协议](../evaluations/stage_05_protocol.md) · [Schema](../../evaluation/datasets/agent_quality_v1.schema.json) · [校验及统计明细](../../evaluation/annotation/dev/validation.json)

## 待人工处理

按逐题报告核对可答性、目标、依赖、各主张、各证据组和参考答案。由授权审核者记录决定和理由，并填写真实审核人及日期。完成签核后按 Stage 05 协议发布正式 Dev 发行版。

| 逐题报告 | 人工确认重点 |
| --- | --- |
| [s07-zh](../../evaluation/annotation/dev/s07-zh.md) | **法律仲裁。** 确认 Art. 73(3)/(4) 同时触发时的评测口径，以及第 (9)–(10) 款范围。候选主张限定为第 (4) 款单独适用。 |
| [m11-zh](../../evaluation/annotation/dev/m11-zh.md) · [m11-en](../../evaluation/annotation/dev/m11-en.md) | 确认 Art. 50(1) 公众举报的双层例外、Art. 50(5) 的必答范围、Art. 99(6) 的 SME 上限，以及罚款上限与个案罚额的区分。 |
| [s21-zh](../../evaluation/annotation/dev/s21-zh.md) · [s21-en](../../evaluation/annotation/dev/s21-en.md) | 确认记录与登记分别评分、无先后依赖，核对授权代表、登记对象及时点。 |
| [s06-zh](../../evaluation/annotation/dev/s06-zh.md) · [s06-en](../../evaluation/annotation/dev/s06-en.md) | 核对通常 15 天、知悉方和市场范围。Art. 73(1) 是辅助背景，该 Chunk 已用于 Locked Test 必需证据。 |
| [s08-zh](../../evaluation/annotation/dev/s08-zh.md) | 确认题设已给定法定广泛侵权，Art. 3(61) 作辅助，时限由 Art. 73(3) 支持。 |
| [s10-zh](../../evaluation/annotation/dev/s10-zh.md) · [s10-en](../../evaluation/annotation/dev/s10-en.md) | 核对 Art. 50(2) 的输出要求与三类适用例外，确认技术实现要求的评分范围。 |
| [x12-zh](../../evaluation/annotation/dev/x12-zh.md) | 核对持续学习限定和预先确定的技术文档坐标。 |
| [x18-zh](../../evaluation/annotation/dev/x18-zh.md) · [x19-zh](../../evaluation/annotation/dev/x19-zh.md) | 区分部署者与提供者，核对各自最低期限、法律例外及金融机构文件义务。 |
| [u03-zh](../../evaluation/annotation/dev/u03-zh.md) · [u10-zh](../../evaluation/annotation/dev/u10-zh.md) | 保持具体金额和登记数量的拒答，确认可给出的背景及计算所需事实。 |
| [s02-zh](../../evaluation/annotation/dev/s02-zh.md) · [s02-en](../../evaluation/annotation/dev/s02-en.md) | 确认一般适用日、生效日和分阶段适用分别对应 Art. 113 不同分段。 |
| [s05-zh](../../evaluation/annotation/dev/s05-zh.md) · [s05-en](../../evaluation/annotation/dev/s05-en.md) | 保留 Art. 2(3) 的专用活动排除结论，核对独立模型在两轨提供的额外表述。 |
| [s17-zh](../../evaluation/annotation/dev/s17-zh.md) | 确认 Art. 99(6) 本身足够支持取较低上限。 |
| [x16-zh](../../evaluation/annotation/dev/x16-zh.md) | 继续使用 Art. 27(3) 的可能免于通知表述，核对交叉引用。 |

## 审核来源与模型记录

- **AI 1** 使用本会话 OpenAI Codex（GPT-6 系列）。精确模型构建号不可见。初审在读取 AI 2 响应前落盘，校验 JSON 记录初审任务摘要和结果的 SHA-256。 [任务摘要](../../evaluation/annotation/first_prompt.txt) · [初审结果及候选补丁](../../evaluation/annotation/first_pass.json) · [模型比较](../../evaluation/annotation/comparison.json)
- **AI 2** 使用本地 Ollama 0.40.21 的 `qwen3.5:9b-q4_K_M`，模型 digest 为 `56671c2ab9385f9cfcb404638e32cd62d88e3501d44822208363c010179a3c90`。每次输入只含一条原始 Dev Draft（含原题和适用时点）及从冻结快照按条款选取的英文材料。发现可补充证据的范围受选取条款限制。清单存实际模型、系统 Prompt、脚本、输出 Schema 及选项，逐题存输入 Prompt SHA-256、完整响应和 Chunk 别名。首次普通 JSON 模式的 21 次输出未通过字段或别名校验。结构化输出通过 19 题，再约束引用别名重跑余下两题。两项重跑使用相同原题和英文条款。 [独立 Prompt](../../evaluation/annotation/independent_prompt.txt) · [主运行](../../evaluation/annotation/dev/independent/manifest.json) · [重跑](../../evaluation/annotation/dev/independent_retry/manifest.json) · [首次尝试](../../evaluation/annotation/dev/independent/failed-json-mode.manifest.json)
- **法源** 使用本地冻结的 EUR-Lex 英文整合版 `02024R1689-20260727`，FORMEX 版本 `001.001.0`。逐题报告的坐标和摘录来自冻结语料。在线 EUR-Lex 用于确认相同 CELEX 和版本。 [EUR-Lex 版本固定链接](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/eng) · [本地来源清单](../../data/raw/manifest.json)

## Python 验证与复现

两版各 46 行，均通过现有 CLI Validator 和已发布的 JSON Schema。现有 Validator 检查 Chunk ID、CELEX、Article/Paragraph、XML 定位、原文子串、数据和语料哈希、证据组、目标与主张链接、依赖拓扑及划分约束。生成脚本另检查 6 个 Dev 中英配对的共享字段一致、原发行版哈希、25 条 Locked Test 原始行及签核字段。双语题意、证据充分性和法律正确性需人工确认。全量单测 93 项，92 通过，1 项因可选 Snowball stemmer 依赖而跳过。 [校验明细](../../evaluation/annotation/dev/validation.json)

```powershell
$py = 'G:/AI/envs/regulens/python.exe'
$env:PYTHONPATH = 'src'
& $py -X utf8 -m evaluation.run --validate
& $py -X utf8 -m evaluation.run --validate --dataset evaluation/datasets/agent_quality_v1.0.0-draft.3.jsonl
& $py -X utf8 -m evaluation.annotation_dev
& $py -X utf8 -m unittest discover -s tests -v
```

生成脚本可用已存响应重建候选及报告，并拒绝覆盖内容已有变化的文件。重新进行独立盲审时使用新目录，再复核新的比较结果。 [报告生成脚本](../../evaluation/annotation_dev.py) · [独立盲审脚本](../../evaluation/annotation_model.py)

```powershell
& $py -X utf8 -m evaluation.annotation_model --model qwen3.5:9b-q4_K_M --strict-citations --output evaluation/annotation/dev/independent_new
```
