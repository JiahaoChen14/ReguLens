# s06-en

In the general case, within how many days must a provider report a serious incident to the market surveillance authorities?

固定于 2026-07-27 整合快照。题内日期为该快照的条文所载日期。

人工审核状态 **Pending**

可选状态 `Pending` · `Approved` · `Needs Revision` · `Requires Adjudication`

审核者与日期由授权人员在完成时填写。

## 原始 Draft 标注

<details><summary>完整原始记录</summary>

```json
{
  "question_id": "s06-en",
  "question_group_id": "s06",
  "upstream_question_id": "s06",
  "question": "In the general case, within how many days must a provider report a serious incident to the market surveillance authorities?",
  "query_language": "en",
  "question_type": "incident_deadline",
  "hop_type": "Single-hop",
  "split": "dev",
  "expected_subqueries": [
    {
      "subquery_id": "q1",
      "purpose": "提供者确定系统和事件之间存在因果联系或存在合理可能性后，应立即报告，最迟不得晚于提供者或适用时部署者知悉事件后 15 天。",
      "dependencies": [],
      "expected_evidence": [
        "g1"
      ],
      "required_claims": [
        "c1"
      ]
    }
  ],
  "expected_dependencies": [],
  "expected_chunk_ids": [
    "b5e29a53550f59eeba68042960cc172acbe0de5251eaabeecde8364e8a7e5493"
  ],
  "expected_article_refs": [
    "art_73(2)"
  ],
  "expected_evidence_groups": [
    {
      "group_id": "g1",
      "role": "required",
      "reference": "art_73(2)",
      "alternatives": [
        [
          "b5e29a53550f59eeba68042960cc172acbe0de5251eaabeecde8364e8a7e5493"
        ]
      ]
    }
  ],
  "expected_claims": [
    {
      "claim_id": "c1",
      "text": "提供者确定系统和事件之间存在因果联系或存在合理可能性后，应立即报告，最迟不得晚于提供者或适用时部署者知悉事件后 15 天。",
      "evidence_group_ids": [
        "g1"
      ]
    }
  ],
  "reference_answer": "提供者确定系统和事件之间存在因果联系或存在合理可能性后，应立即报告，最迟不得晚于提供者或适用时部署者知悉事件后 15 天。",
  "required_facts": [
    "提供者确定系统和事件之间存在因果联系或存在合理可能性后，应立即报告，最迟不得晚于提供者或适用时部署者知悉事件后 15 天。"
  ],
  "answerable": true,
  "refusal_reason": null,
  "source_url": "http://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0001.01/zip",
  "CELEX": "02024R1689-20260727",
  "document_version": "001.001.0",
  "temporal_scope": "固定于 2026-07-27 整合快照。题内日期为该快照的条文所载日期。",
  "verification_status": "Draft",
  "review": null,
  "confusion_notes": "两日和十日期限分别是第 73 条第 3 和第 4 款的特殊规则。",
  "source_evidence": [
    {
      "chunk_id": "b5e29a53550f59eeba68042960cc172acbe0de5251eaabeecde8364e8a7e5493",
      "article": "73",
      "paragraph": "2",
      "annex": null,
      "point": null,
      "structure_path": "document:1/enacting_terms:1/chapter:IX/section:2/article:73/paragraph:2",
      "source_xml_locator": "./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[9]/DIVISION[2]/ARTICLE[1]/PARAG[2]",
      "source_url": "http://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0001.01/zip",
      "celex": "02024R1689-20260727",
      "document_version": "001.001.0",
      "official_excerpt": "2.\n\nThe report referred to in paragraph 1 shall be made immediately after the provider has established a causal link between the AI system and the serious incident or the reasonable likelihood of such a link, and, in any event, not later than 15 days after the provider or, where applicable, the deployer, becomes aware of the serious incident.\n\nThe period for the reporting referred to in the first subparagraph shall take account of the severity of the serious incident."
    }
  ],
  "diagnostic_tags": []
}
```

</details>

## AI 1 · Codex

- **问题与可答性**　一般报告时限可答。原问省略高风险及投放欧盟市场的语境，应在答案限定。
- **研究目标与依赖**　q1 保持单目标。报告触发时点和绝对上限在同款核对，无前置依赖。
- **必要主张**　c1 的 15 天及知悉起算正确。明确这是 Art. 73(2) 的通常报告，并保留确定因果或合理可能性后立即报告。
- **证据组**　g1 为 Art. 73(2)，足够核对通常期限。Art. 73(1) 界定主体、市场和接收机构，已有 Locked Test 必需证据，只作辅助。具体例外可按 Art. 73(3)–(4)、(9)–(10) 复核。
- **参考答案**　在参考答案交代高风险 AI 系统投放欧盟市场的限定，并以事发成员国的机构为接收方。通常期限可直接答。

## AI 2 · 独立盲审

- **question**　In the general case, within how many days must a provider report a serious incident to the market surveillance authorities?
- **answerability**　true
- **objectives**　Identify the standard reporting deadline for serious incidents under Article 73(2) of Regulation (EU) 2024/1689.
- **dependencies**　None; the question specifies 'general case', excluding death (Art. 73(4)) or widespread infringement (Art. 73(3)).
- **claims**　c1: The provider must report immediately upon establishing a causal link or reasonable likelihood, and no later than 15 days after becoming aware of the incident.
- **evidence**　E5 supports claim c1 as the general rule for reporting deadlines.
- **answer**　The provider must report immediately after establishing a causal link or reasonable likelihood, and in any event not later than 15 days after becoming aware of the serious incident.
- **open**　None; the 'general case' excludes specific exceptions found in E4 (2 days) and E6 (10 days).
- **decision**　retain

[原始响应与逐题 Prompt SHA-256](independent/s06-en.json)

## 模型分歧

AI 2 的答案用 provider 为唯一显式知悉方。Art. 73(2) 同时列适用时的 deployer，Art. 73(1) 补足市场和接收方。两轮的 15 天上限一致。

## 建议修改内容

<details><summary>候选字段及完整新值</summary>

```json
{
  "expected_subqueries": [
    {
      "subquery_id": "q1",
      "purpose": "核实一般报告情形的触发与最长时限",
      "dependencies": [],
      "expected_evidence": [
        "g1"
      ],
      "required_claims": [
        "c1"
      ]
    }
  ],
  "expected_article_refs": [
    "art_73(2)",
    "art_73(1)"
  ],
  "expected_evidence_groups": [
    {
      "group_id": "g1",
      "role": "required",
      "reference": "art_73(2)",
      "alternatives": [
        [
          "b5e29a53550f59eeba68042960cc172acbe0de5251eaabeecde8364e8a7e5493"
        ]
      ]
    },
    {
      "group_id": "a_scope",
      "role": "auxiliary",
      "reference": "art_73(1)",
      "alternatives": [
        [
          "04be6ad90ebe32fae2d48528f4c8f16e74e3a1ea33a762942ec7a3739d841259"
        ]
      ]
    }
  ],
  "expected_claims": [
    {
      "claim_id": "c1",
      "text": "第 73(1) 款所述报告一般在提供者确定因果关系或其合理可能性后立即作出，最迟为提供者或适用时部署者知悉严重事件后 15 天。",
      "evidence_group_ids": [
        "g1"
      ]
    }
  ],
  "reference_answer": "适用于已投放欧盟市场的高风险 AI 系统。提供者须向事发成员国的市场监督机构报告，一般应在确定因果关系或其合理可能性后立即报告，最迟在提供者或适用时部署者知悉严重事件后 15 天。",
  "required_facts": [
    "第 73(1) 款所述报告一般在提供者确定因果关系或其合理可能性后立即作出，最迟为提供者或适用时部署者知悉严重事件后 15 天。"
  ],
  "source_evidence": [
    {
      "chunk_id": "b5e29a53550f59eeba68042960cc172acbe0de5251eaabeecde8364e8a7e5493",
      "article": "73",
      "paragraph": "2",
      "annex": null,
      "point": null,
      "structure_path": "document:1/enacting_terms:1/chapter:IX/section:2/article:73/paragraph:2",
      "source_xml_locator": "./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[9]/DIVISION[2]/ARTICLE[1]/PARAG[2]",
      "source_url": "http://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0001.01/zip",
      "celex": "02024R1689-20260727",
      "document_version": "001.001.0",
      "official_excerpt": "2.\n\nThe report referred to in paragraph 1 shall be made immediately after the provider has established a causal link between the AI system and the serious incident or the reasonable likelihood of such a link, and, in any event, not later than 15 days after the provider or, where applicable, the deployer, becomes aware of the serious incident.\n\nThe period for the reporting referred to in the first subparagraph shall take account of the severity of the serious incident."
    },
    {
      "chunk_id": "04be6ad90ebe32fae2d48528f4c8f16e74e3a1ea33a762942ec7a3739d841259",
      "article": "73",
      "paragraph": "1",
      "annex": null,
      "point": null,
      "structure_path": "document:1/enacting_terms:1/chapter:IX/section:2/article:73/paragraph:1",
      "source_xml_locator": "./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[9]/DIVISION[2]/ARTICLE[1]/PARAG[1]",
      "source_url": "http://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0001.01/zip",
      "celex": "02024R1689-20260727",
      "document_version": "001.001.0",
      "official_excerpt": "1.\n\nProviders of high-risk AI systems placed on the Union market shall report any serious incident to the market surveillance authorities of the Member States where that incident occurred."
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
- [ ] Required Claim `c1`
- [ ] Evidence Group `g1`
- [ ] Evidence Group `a_scope`

## 官方英文原文

[EUR-Lex 冻结版本](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/eng)

E 编号对应独立模型输入。各节保留冻结 Chunk 坐标，证据充分性由人工逐组确认。

**E2**

#### document:1/enacting_terms:1/chapter:IX/section:2/article:73/paragraph:1

Chunk ID `04be6ad90ebe32fae2d48528f4c8f16e74e3a1ea33a762942ec7a3739d841259` · CELEX `02024R1689-20260727` · 版本 `001.001.0`

XML `./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[9]/DIVISION[2]/ARTICLE[1]/PARAG[1]`

> 1.
> 
> Providers of high-risk AI systems placed on the Union market shall report any serious incident to the market surveillance authorities of the Member States where that incident occurred.


**E4**

#### document:1/enacting_terms:1/chapter:IX/section:2/article:73/paragraph:3

Chunk ID `b00daba5b9bdee878655d409c1d22ce0e361a6afc2eceeb959727da899e1ae7a` · CELEX `02024R1689-20260727` · 版本 `001.001.0`

XML `./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[9]/DIVISION[2]/ARTICLE[1]/PARAG[3]`

> 3.
> 
> Notwithstanding paragraph 2 of this Article, in the event of a widespread infringement or a serious incident as defined in Article 3, point (49)(b), the report referred to in paragraph 1 of this Article shall be provided immediately, and not later than two days after the provider or, where applicable, the deployer becomes aware of that incident.


**E5**

#### document:1/enacting_terms:1/chapter:IX/section:2/article:73/paragraph:2

Chunk ID `b5e29a53550f59eeba68042960cc172acbe0de5251eaabeecde8364e8a7e5493` · CELEX `02024R1689-20260727` · 版本 `001.001.0`

XML `./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[9]/DIVISION[2]/ARTICLE[1]/PARAG[2]`

> 2.
> 
> The report referred to in paragraph 1 shall be made immediately after the provider has established a causal link between the AI system and the serious incident or the reasonable likelihood of such a link, and, in any event, not later than 15 days after the provider or, where applicable, the deployer, becomes aware of the serious incident.
> 
> The period for the reporting referred to in the first subparagraph shall take account of the severity of the serious incident.


**E6**

#### document:1/enacting_terms:1/chapter:IX/section:2/article:73/paragraph:4

Chunk ID `f1db56ed641cab37aa148f82774a06fb633ef55fa8675b23218eafd259de6ef0` · CELEX `02024R1689-20260727` · 版本 `001.001.0`

XML `./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[9]/DIVISION[2]/ARTICLE[1]/PARAG[4]`

> 4.
> 
> Notwithstanding paragraph 2, in the event of the death of a person, the report shall be provided immediately after the provider or the deployer has established, or as soon as it suspects, a causal relationship between the high-risk AI system and the serious incident, but not later than 10 days after the date on which the provider or, where applicable, the deployer becomes aware of the serious incident.

