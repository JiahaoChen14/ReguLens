# Answer · Active

比较发布正文、原子主张、主张–引用对、Gold 必需主张、官方原文及发布尝试的实际上下文。正文额外法律断言须补入审核，不能以结构化输出漏记规避。先用 Python 验 ID、结构、CELEX、版本、条款、区间和非空逐字引文，再独立核语义。禁止关键词、相似度或 BLEU 替代法律正确性。

|指标|逐题分子 / 分母|
|---|---|
|Claim Coverage|完整表达的必要 Gold 数 / 必要 Gold 数，跨句合并，每个 Gold 只计一次|
|Answer Completeness|必要 Gold 完整1、部分0.5、明确缺失0 的和 / 必要 Gold 数|
|Answer Correctness / Legal Claim Correctness|对官方文本完全正确的发布主张 / 发布主张|
|Unsupported Claim Rate|整组所引证据不足的主张 / 发布主张|
|Contradiction Rate|与适用法源矛盾的主张 / 发布主张|
|Faithfulness|被实际生成上下文充分支持的主张 / 发布主张，独立于法律正确性|
|Citation Validity|快照存在、坐标与原文通过且有效的发布引用对 / 所有发布引用对|
|Citation Precision|有效且单对充分支持的引用对 / 所有发布引用对|
|Citation Recall|完整主张有有效支持且满足对应组的 Gold 主张–组关系 / 必要关系，联合支持允许多条引文|
|Correct Refusal / False Refusal|适当拒答数 / 应拒数，误拒数 / 应答数|
|Refusal Accuracy|正确拒答或正确选择作答数 / 可判定二分类题数，bounded 单列是否说明边界且答出可答部分|

拒答决策先报终态代理值，内容是否臆造或回避需另审。已确认误拒的必要主张均 Missing，发布主张空时正确性无分母。系统故障单报，不替代拒答。部分支持与矛盾分开；无审核、证据不足以判断和不适用均标明原因。
