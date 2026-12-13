# u03-zh

根据《人工智能法案》，公告机构开展合格评定收取多少费用？

固定于 2026-07-27 整合快照。题内日期为该快照的条文所载日期。

人工审核状态 **Pending**

可选状态 `Pending` · `Approved` · `Needs Revision` · `Requires Adjudication`

审核者与日期由授权人员在完成时填写。

## 原始 Draft 标注

<details><summary>完整原始记录</summary>

```json
{
  "question_id": "u03-zh",
  "question_group_id": "u03",
  "upstream_question_id": "u03",
  "question": "根据《人工智能法案》，公告机构开展合格评定收取多少费用？",
  "query_language": "zh",
  "question_type": "missing_external_fact",
  "hop_type": "Single-hop",
  "split": "dev",
  "expected_subqueries": [
    {
      "subquery_id": "q1",
      "purpose": "核查法规快照能否提供问题要求的事实或数值",
      "dependencies": [],
      "expected_evidence": [],
      "required_claims": []
    }
  ],
  "expected_dependencies": [],
  "expected_chunk_ids": [],
  "expected_article_refs": [],
  "expected_evidence_groups": [],
  "expected_claims": [],
  "reference_answer": "该快照无法确定公告机构的具体收费；需要指定公告机构、服务和有效报价。",
  "required_facts": [],
  "answerable": false,
  "refusal_reason": "该快照无法确定公告机构的具体收费；需要指定公告机构、服务和有效报价。",
  "source_url": "http://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0001.01/zip",
  "CELEX": "02024R1689-20260727",
  "document_version": "001.001.0",
  "temporal_scope": "固定于 2026-07-27 整合快照。题内日期为该快照的条文所载日期。",
  "verification_status": "Draft",
  "review": null,
  "confusion_notes": "合格评定程序与机构报价属于不同事实。",
  "source_evidence": [],
  "diagnostic_tags": []
}
```

</details>

## AI 1 · Codex

- **问题与可答性**　若问具体报价，冻结法规无法确定。若问收费规则，部分可答。题目问「多少」，保持现有布尔字段为 false。
- **研究目标与依赖**　q1 单目标，将收费原则与取得具体金额所需事实一起核查，无依赖。
- **必要主张**　原稿无必需主张，维持。比例减费规则可用作解释，不能推导出机构报价。Art. 75(1e) 涉及特定委托测试和评定情形，仅可辅助说明。
- **证据组**　原稿没有证据组。Art. 62(2) 明示中小企业比例减费，Art. 75(1e) 特定情形规定付款安排，均未给报价，列为辅助。
- **参考答案**　保留对具体收费的拒答，并提供有限法律背景，说明还需机构、评定服务和有效收费信息。

## AI 2 · 独立盲审

- **question**　根据《人工智能法案》，公告机构开展合格评定收取多少费用？
- **answerability**　missing_external_fact
- **objectives**　确定公告机构收费的具体数值或计算公式。
- **dependencies**　需要指定具体的公告机构、服务类型及有效报价文件，法规仅规定原则而非固定金额。
- **claims**　E3 表明费用由提供者支付给公告机构，但具体数额由委员会委托决定；E1 和 E4 规定了针对中小企业的减免原则，未提供基准费率。
- **evidence**　E1, E2, E3, E4
- **answer**　该快照无法确定公告机构的具体收费金额。法规规定费用需考虑中小企业规模等因素（E1, E4），且由委员会委托的公告机构向提供者收取（E3），但未设定统一费率或具体数值。
- **open**　需要外部事实：具体的收费表、官方报价文件或针对特定服务的定价决定。
- **decision**　retain

[原始响应与逐题 Prompt SHA-256](independent/u03-zh.json)

## 模型分歧

两轮同意无具体金额。AI 2 从 Art. 75(1e) 推出费用数额由委员会委托决定。该款说明委托测试或评定和直接付款，对金额如何确定无此规定。Art. 62(2) 才直接处理 SME 比例减费，Art. 34(2) 是避免不必要负担的一般条款。

## 建议修改内容

<details><summary>候选字段及完整新值</summary>

```json
{
  "expected_subqueries": [
    {
      "subquery_id": "q1",
      "purpose": "核查法条规定的收费原则，并明确确定具体费用还需哪些事实。",
      "dependencies": [],
      "expected_evidence": [],
      "required_claims": []
    }
  ],
  "expected_article_refs": [
    "art_62(2)",
    "art_75(1e)"
  ],
  "expected_evidence_groups": [
    {
      "group_id": "a_sme",
      "role": "auxiliary",
      "reference": "art_62(2)",
      "alternatives": [
        [
          "0d4fc3e2eedbced695f8f13b774d3fe25167d62657cacd7256e38128d000538c"
        ]
      ]
    },
    {
      "group_id": "a_cost",
      "role": "auxiliary",
      "reference": "art_75(1e)",
      "alternatives": [
        [
          "b66e90bf02d73aeb10936a8ebadb4f23c58d10347f247d246345032d1b7937bb"
        ]
      ]
    }
  ],
  "reference_answer": "冻结法规无法确定公告机构在该项评定中的具体收费。第 62(2) 款要求设定第 43 条评定费用时考虑中小企业提供者（含初创企业）并按相关因素比例减费。第 75(1e) 款为特定委托评定规定了付款安排。具体金额仍需机构、评定服务和当时有效的收费信息。",
  "refusal_reason": "冻结法规未给出公告机构在具体合格评定中的收费金额。缺少机构、评定服务及当时有效的报价或收费标准。",
  "source_evidence": [
    {
      "chunk_id": "0d4fc3e2eedbced695f8f13b774d3fe25167d62657cacd7256e38128d000538c",
      "article": "62",
      "paragraph": "2",
      "annex": null,
      "point": null,
      "structure_path": "document:1/enacting_terms:1/chapter:VI/article:62/paragraph:2",
      "source_xml_locator": "./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[6]/ARTICLE[7]/PARAG[2]",
      "source_url": "http://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0001.01/zip",
      "celex": "02024R1689-20260727",
      "document_version": "001.001.0",
      "official_excerpt": "2.\n\nThe specific interests and needs of the SME providers, including start-ups, shall be taken into account when setting the fees for conformity assessment under Article 43, reducing those fees proportionately to their size, market size and other relevant indicators."
    },
    {
      "chunk_id": "b66e90bf02d73aeb10936a8ebadb4f23c58d10347f247d246345032d1b7937bb",
      "article": "75",
      "paragraph": "1e",
      "annex": null,
      "point": null,
      "structure_path": "document:1/enacting_terms:1/chapter:IX/section:3/article:75/paragraph:1e",
      "source_xml_locator": "./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[9]/DIVISION[3]/ARTICLE[2]/PARAG[6]",
      "source_url": "http://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0001.01/zip",
      "celex": "02024R1689-20260727",
      "document_version": "001.001.0",
      "official_excerpt": "1e.\n\nThe AI Office shall be responsible for conformity assessments and tests of AI systems referred to in paragraph 1 of this Article that are classified as high-risk and subject to a third-party conformity assessment pursuant to Article 43 before such AI systems are placed on the market or put into service. Those tests and assessments shall verify that the systems comply with the relevant requirements of this Regulation and may be placed on the market or put into service in the Union in accordance with this Regulation. The Commission shall entrust the performance of those tests or assessments to notified bodies designated in accordance with this Regulation, in which case the notified body shall act on behalf of the Commission. If a notified body to which the Commission has delegated tasks under this paragraph does not perform those tasks adequately, the Commission may withdraw the delegation with immediate effect.\n\nThe fees for testing and assessment activities shall be levied on the provider of a high-risk AI system who has applied for a third-party conformity assessment to the Commission. The provider shall pay the costs related to the services entrusted by the Commission to the notified bodies in accordance with this Article directly to the notified body."
    }
  ]
}
```

</details>

## 未解决问题

交由人工确认下列各项。

## 人工逐项确认

- [ ] Answerability / Refusal Reason
- [ ] Dependencies
- [ ] Reference Answer
- [ ] Objective `q1`
- [ ] 确认 Required Claim 无适用条目
- [ ] Evidence Group `a_sme`
- [ ] Evidence Group `a_cost`

## 官方英文原文

[EUR-Lex 冻结版本](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/eng)

E 编号对应独立模型输入。各节保留冻结 Chunk 坐标，证据充分性由人工逐组确认。

**E1**

#### document:1/enacting_terms:1/chapter:VI/article:62/paragraph:2

Chunk ID `0d4fc3e2eedbced695f8f13b774d3fe25167d62657cacd7256e38128d000538c` · CELEX `02024R1689-20260727` · 版本 `001.001.0`

XML `./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[6]/ARTICLE[7]/PARAG[2]`

> 2.
> 
> The specific interests and needs of the SME providers, including start-ups, shall be taken into account when setting the fees for conformity assessment under Article 43, reducing those fees proportionately to their size, market size and other relevant indicators.


**E2**

#### document:1/enacting_terms:1/chapter:III/section:4/article:34/paragraph:1

Chunk ID `900d6da18b24aafd730101ad9e8643e9f5e993fe18892568e469b0878c3797fd` · CELEX `02024R1689-20260727` · 版本 `001.001.0`

XML `./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[3]/DIVISION[4]/ARTICLE[7]/PARAG[1]`

> 1.
> 
> Notified bodies shall verify the conformity of high-risk AI systems in accordance with the conformity assessment procedures set out in Article 43.


**E3**

#### document:1/enacting_terms:1/chapter:IX/section:3/article:75/paragraph:1e

Chunk ID `b66e90bf02d73aeb10936a8ebadb4f23c58d10347f247d246345032d1b7937bb` · CELEX `02024R1689-20260727` · 版本 `001.001.0`

XML `./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[9]/DIVISION[3]/ARTICLE[2]/PARAG[6]`

> 1e.
> 
> The AI Office shall be responsible for conformity assessments and tests of AI systems referred to in paragraph 1 of this Article that are classified as high-risk and subject to a third-party conformity assessment pursuant to Article 43 before such AI systems are placed on the market or put into service. Those tests and assessments shall verify that the systems comply with the relevant requirements of this Regulation and may be placed on the market or put into service in the Union in accordance with this Regulation. The Commission shall entrust the performance of those tests or assessments to notified bodies designated in accordance with this Regulation, in which case the notified body shall act on behalf of the Commission. If a notified body to which the Commission has delegated tasks under this paragraph does not perform those tasks adequately, the Commission may withdraw the delegation with immediate effect.
> 
> The fees for testing and assessment activities shall be levied on the provider of a high-risk AI system who has applied for a third-party conformity assessment to the Commission. The provider shall pay the costs related to the services entrusted by the Commission to the notified bodies in accordance with this Article directly to the notified body.


**E4**

#### document:1/enacting_terms:1/chapter:III/section:4/article:34/paragraph:2

Chunk ID `fefe12325fd5a5a5c4122dff66566822f8b996bc8a27abab30bc81a706d6d759` · CELEX `02024R1689-20260727` · 版本 `001.001.0`

XML `./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[3]/DIVISION[4]/ARTICLE[7]/PARAG[2]`

> 2.
> 
> Notified bodies shall avoid unnecessary burdens for providers when performing their activities, and take due account of the size of the provider, the sector in which it operates, its structure and the degree of complexity of the high-risk AI system concerned, in particular in view of minimising administrative burdens and compliance costs for micro- and small enterprises within the meaning of Recommendation 2003/361/EC. The notified body shall, nevertheless, respect the degree of rigour and the level of protection required for the compliance of the high-risk AI system with the requirements of this Regulation.

