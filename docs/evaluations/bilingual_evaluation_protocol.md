# 双语评价 · Active

[生成指令](../../src/regulens/agent_prompts/generate.txt)要求中文原子主张，英文引文保持原样。当前两条正式设计轨是 ZH（zh→zh）和 EN-to-ZH（en→zh）。EN（en→en）只作将来产品明确支持后的独立实验。actual_answer_language 从最终正文判断，排除法源引文、ID 和标题，混合或难判记 mixed/unknown。错语仍留在预期轨并报语言合规率，不按实际输出迁移或删除。每套件、划分、轨各报正确性、覆盖、引用品质、忠实度、拒答准确性及有效分母。跨语差只在同组两轨都有值时配对。

## 两层参考

- question_en / reference_answer_en 原样保留，question_zh / reference_answer_zh 为本次对原文的忠实译文，含过时表述。NOT_IN_CORPUS 是上游标签，中文“语料未载”只翻译标签。proposed_revision 是另存的 AI 建议双语答案，不能无条件回退原文。轨表以 group_id 连接，保存 query_language、expected_answer_language 和观测前为 null 的 actual_answer_language。legal_source_language 固定 en。
- 旧中文是按任务撰写的参考，有增补也有省略，详见[审查](legal_version_audit.md)。旧项目“通用 AI 模型”统一写“通用人工智能模型”。EUR-Lex 的欧盟官方语言版本未列中文，本表为项目用语，无官方中文译本背书。

|English|项目用语|
|---|---|
|provider / deployer|提供者 / 部署者|
|high-risk AI system / general-purpose AI model|高风险 AI 系统 / 通用人工智能模型|
|market surveillance authority / notified body|市场监督机构 / 公告机构|
|authorised representative / conformity assessment|授权代表 / 合格评定|
|SME / small mid-cap enterprise (SMC)|中小企业 / 小型中等市值企业|
|Commission / Board|欧委会 / 欧洲人工智能委员会|
|placing on the market / putting into service|投放市场 / 投入使用|

12.3-faithful-1 先逐题译原文，保留主体、义务强度、否定、例外、数值、推定和日期，不在翻译层补法。第二遍由同一会话重新读取双语内容，核对主客体、条件、增漏、单位和术语，区分 x56/57 的机构称谓，明确 x04 的 Board 与 x17 告知内容。translation_timestamp 是批次记录时刻，模型精确构建号不可见。[检查明细](../../evaluation/datasets/candidate/v2/checks.jsonl) 对原问题、答案及现有修订分开检查阿拉伯数字多重集、日期、百分比、指数、条号、括号项、附件和术语。金额去千分空格，文字数字与逻辑由语义复读核对。检查不保证条款嵌套和语义等价。通过仅记 AI Self-Reviewed，失败阻断构建。不是独立模型或专家审核，未授予 Translation Checked、AI Cross-Checked 或 Human Verified。
