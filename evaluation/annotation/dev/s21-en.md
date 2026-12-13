# s21-en

A provider concludes that its Annex III AI system is not high-risk. What must it do before placing the system on the market, and is it still required to register?

固定于 2026-07-27 整合快照。题内日期为该快照的条文所载日期。

人工审核状态 **Pending**

可选状态 `Pending` · `Approved` · `Needs Revision` · `Requires Adjudication`

审核者与日期由授权人员在完成时填写。

## 原始 Draft 标注

<details><summary>完整原始记录</summary>

```json
{
  "question_id": "s21-en",
  "question_group_id": "s21",
  "upstream_question_id": "s21",
  "question": "A provider concludes that its Annex III AI system is not high-risk. What must it do before placing the system on the market, and is it still required to register?",
  "query_language": "en",
  "question_type": "registration",
  "hop_type": "Single-hop",
  "split": "dev",
  "expected_subqueries": [
    {
      "subquery_id": "q1",
      "purpose": "提供者须在投放市场或投入使用前记录认定系统非高风险的评估；仍须依第 49 条第 2 款登记。",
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
    "112799eb51fbf3855bd8e194b73c12f288f3967c429d8e6f07725396baec82ea"
  ],
  "expected_article_refs": [
    "art_6(4)",
    "art_49(2)"
  ],
  "expected_evidence_groups": [
    {
      "group_id": "g1",
      "role": "required",
      "reference": "art_6(4)",
      "alternatives": [
        [
          "112799eb51fbf3855bd8e194b73c12f288f3967c429d8e6f07725396baec82ea"
        ]
      ]
    },
    {
      "group_id": "aux",
      "role": "auxiliary",
      "reference": "art_49(2)",
      "alternatives": [
        [
          "d3c7114b5ffdaeb3382cbb3e6917cf1c838074b82f0398ed856e222c42ecb686"
        ]
      ]
    }
  ],
  "expected_claims": [
    {
      "claim_id": "c1",
      "text": "提供者须在投放市场或投入使用前记录认定系统非高风险的评估；仍须依第 49 条第 2 款登记。",
      "evidence_group_ids": [
        "g1"
      ]
    }
  ],
  "reference_answer": "提供者须在投放市场或投入使用前记录认定系统非高风险的评估；仍须依第 49 条第 2 款登记。",
  "required_facts": [
    "提供者须在投放市场或投入使用前记录认定系统非高风险的评估；仍须依第 49 条第 2 款登记。"
  ],
  "answerable": true,
  "refusal_reason": null,
  "source_url": "http://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0001.01/zip",
  "CELEX": "02024R1689-20260727",
  "document_version": "001.001.0",
  "temporal_scope": "固定于 2026-07-27 整合快照。题内日期为该快照的条文所载日期。",
  "verification_status": "Draft",
  "review": null,
  "confusion_notes": "第 49 条第 1 款针对附件 III 高风险系统；此题明确指第 6 条第 3 款分类评估后的非高风险系统。",
  "source_evidence": [
    {
      "chunk_id": "112799eb51fbf3855bd8e194b73c12f288f3967c429d8e6f07725396baec82ea",
      "article": "6",
      "paragraph": "4",
      "annex": null,
      "point": null,
      "structure_path": "document:1/enacting_terms:1/chapter:III/section:1/article:6/paragraph:4",
      "source_xml_locator": "./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[3]/DIVISION[1]/ARTICLE[1]/PARAG[7]",
      "source_url": "http://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0001.01/zip",
      "celex": "02024R1689-20260727",
      "document_version": "001.001.0",
      "official_excerpt": "4.\n\nA provider who considers that an AI system referred to in Annex III is not high-risk shall document its assessment before that system is placed on the market or put into service. Such provider shall be subject to the registration obligation set out in Article 49(2). Upon request of national competent authorities, the provider shall provide the documentation of the assessment."
    },
    {
      "chunk_id": "d3c7114b5ffdaeb3382cbb3e6917cf1c838074b82f0398ed856e222c42ecb686",
      "article": "49",
      "paragraph": "2",
      "annex": null,
      "point": null,
      "structure_path": "document:1/enacting_terms:1/chapter:III/section:5/article:49/paragraph:2",
      "source_xml_locator": "./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[3]/DIVISION[5]/ARTICLE[10]/PARAG[2]",
      "source_url": "http://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0001.01/zip",
      "celex": "02024R1689-20260727",
      "document_version": "001.001.0",
      "official_excerpt": "2.\n\nBefore placing on the market or putting into service an AI system for which the provider has concluded that it is not high-risk according to Article 6(3), that provider or, where applicable, the authorised representative shall register themselves and that system in the EU database referred to in Article 71."
    }
  ],
  "diagnostic_tags": [
    "corrective",
    "cross_reference"
  ]
}
```

</details>

## AI 1 · Codex

- **问题与可答性**　两轨都问上市前措施及是否登记。冻结文本可答，以按 Art. 6(3) 作出的非高风险结论为前提。题面没有足够信息复核分类本身。
- **研究目标与依赖**　将 q1 拆为记录评估及登记两目标，两者共享题目给出的分类前提，可并行核查。法条均要求在上市或投入使用前，不推定两项的先后。
- **必要主张**　拆分 c1。登记项补齐提供者或适用时授权代表、自身及系统、欧盟数据库和时点。应申请文件为额外义务，可在参考答案加一句。
- **证据组**　原 g1 可证明登记义务存在，但不能单独证明办理要素。以 Art. 49(2) 作为新 g2，原辅助组升级。Art. 6(3) 已为 Locked Test 必需证据，本题仅引用作为分类前提。
- **参考答案**　在题设分类成立的条件下回答记录和登记。若要评测当前日历适用性，应单独核对 Art. 113(c)，不把整合文本日期当成所有义务的起算日。

## AI 2 · 独立盲审

- **question**　A provider concludes that its Annex III AI system is not high-risk. What must it do before placing the system on the market, and is it still required to register?
- **answerability**　true
- **objectives**　Determine documentation requirements for non-high-risk Annex III systems under Art. 6(4) and confirm registration obligation under Art. 49(2).
- **dependencies**　None.
- **claims**　c1: Provider must document the assessment of non-high-risk status before market placement; provider remains subject to registration under Art. 49(2).
- **evidence**　E2 (Art. 6(4)) supports documentation and referral to Art. 49(2); E8 (Art. 49(2)) confirms registration requirement for non-high-risk systems.
- **answer**　The provider must document its assessment that the system is not high-risk before placing it on the market or putting it into service. The provider is still required to register itself and the system in the EU database under Article 49(2).
- **open**　None.
- **decision**　retain

[原始响应与逐题 Prompt SHA-256](independent/s21-en.json)

## 模型分歧

AI 2 补充了自身及系统登记，但建议保留原标注，未覆盖授权代表及时点。Art. 49(2) 明确两处限定，候选将登记拆为单独评分项。

## 建议修改内容

<details><summary>候选字段及完整新值</summary>

```json
{
  "hop_type": "Multi-hop",
  "expected_subqueries": [
    {
      "subquery_id": "q1",
      "purpose": "核实非高风险分类评估的记录要求",
      "dependencies": [],
      "expected_evidence": [
        "g1"
      ],
      "required_claims": [
        "c1"
      ]
    },
    {
      "subquery_id": "q2",
      "purpose": "核实登记的主体、对象、地点及时点",
      "dependencies": [],
      "expected_evidence": [
        "g2"
      ],
      "required_claims": [
        "c2"
      ]
    }
  ],
  "expected_chunk_ids": [
    "112799eb51fbf3855bd8e194b73c12f288f3967c429d8e6f07725396baec82ea",
    "d3c7114b5ffdaeb3382cbb3e6917cf1c838074b82f0398ed856e222c42ecb686"
  ],
  "expected_evidence_groups": [
    {
      "group_id": "g1",
      "role": "required",
      "reference": "art_6(4)",
      "alternatives": [
        [
          "112799eb51fbf3855bd8e194b73c12f288f3967c429d8e6f07725396baec82ea"
        ]
      ]
    },
    {
      "group_id": "g2",
      "role": "required",
      "reference": "art_49(2)",
      "alternatives": [
        [
          "d3c7114b5ffdaeb3382cbb3e6917cf1c838074b82f0398ed856e222c42ecb686"
        ]
      ]
    }
  ],
  "expected_claims": [
    {
      "claim_id": "c1",
      "text": "提供者须在投放市场或投入使用前记录认定该附件 III 系统为非高风险的评估。",
      "evidence_group_ids": [
        "g1"
      ]
    },
    {
      "claim_id": "c2",
      "text": "依第 49(2) 款，提供者或适用时其授权代表须在投放市场或投入使用前，在欧盟数据库登记自身及该系统。",
      "evidence_group_ids": [
        "g2"
      ]
    }
  ],
  "reference_answer": "在第 6(3) 款的非高风险认定成立的前提下，提供者须在投放市场或投入使用前记录评估。登记仍然必需：提供者或适用时其授权代表须在该时点前于欧盟数据库登记自身及系统。国家主管机关提出请求时，提供者应提交评估文件（第 6(4) 款）。",
  "required_facts": [
    "提供者须在投放市场或投入使用前记录认定该附件 III 系统为非高风险的评估。",
    "依第 49(2) 款，提供者或适用时其授权代表须在投放市场或投入使用前，在欧盟数据库登记自身及该系统。"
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
- [ ] Objective `q2`
- [ ] Required Claim `c1`
- [ ] Required Claim `c2`
- [ ] Evidence Group `g1`
- [ ] Evidence Group `g2`

## 官方英文原文

[EUR-Lex 冻结版本](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/eng)

E 编号对应独立模型输入。各节保留冻结 Chunk 坐标，证据充分性由人工逐组确认。

**E2**

#### document:1/enacting_terms:1/chapter:III/section:1/article:6/paragraph:4

Chunk ID `112799eb51fbf3855bd8e194b73c12f288f3967c429d8e6f07725396baec82ea` · CELEX `02024R1689-20260727` · 版本 `001.001.0`

XML `./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[3]/DIVISION[1]/ARTICLE[1]/PARAG[7]`

> 4.
> 
> A provider who considers that an AI system referred to in Annex III is not high-risk shall document its assessment before that system is placed on the market or put into service. Such provider shall be subject to the registration obligation set out in Article 49(2). Upon request of national competent authorities, the provider shall provide the documentation of the assessment.


**E6**

#### document:1/enacting_terms:1/chapter:XIII/article:113/subparagraph:3

Chunk ID `6e9adcf348bc4e76ea80bad33c656d7327ab6f5493961065fa667a809fd7eed8` · CELEX `02024R1689-20260727` · 版本 `001.001.0`

XML `./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[13]/ARTICLE[12]/ALINEA[3]`

> However:
> 
> (a) Chapters I and II shall apply from 2 February 2025, with the exception of Article 5(1), first subparagraph, points (ba) and (bb), and Article 5(1a) and (1b) which shall apply from 2 December 2026;
> 
> (b) Chapter III Section 4, Chapter V, Chapter VII and Chapter XII and Article 78 shall apply from 2 August 2025, with the exception of Article 101;
> 
> (c) Chapter III, Sections 1, 2, and 3, with the exception of Article 6(5), shall apply from:
> 
> (i) 2 December 2027 as regards AI systems classified as high-risk pursuant to Article 6(2) and Annex III; and
> 
> (ii) 2 August 2028 as regards AI systems classified as high-risk pursuant to Article 6(1) and Annex I;
> 
> (d) Articles 102 to 110 shall apply from 27 July 2026.


**E7**

#### document:1/enacting_terms:1/chapter:III/section:1/article:6/paragraph:3

Chunk ID `77def8fecd641c1973787b4e876f8636a1f4dc57d1d24917522e9ffb0f150bae` · CELEX `02024R1689-20260727` · 版本 `001.001.0`

XML `./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[3]/DIVISION[1]/ARTICLE[1]/PARAG[6]`

> 3.
> 
> By derogation from paragraph 2, an AI system referred to in Annex III shall not be considered to be high-risk where it does not pose a significant risk of harm to the health, safety or fundamental rights of natural persons, including by not materially influencing the outcome of decision making.
> 
> The first subparagraph shall apply where any of the following conditions is fulfilled:
> 
> (a) the AI system is intended to perform a narrow procedural task;
> 
> (b) the AI system is intended to improve the result of a previously completed human activity;
> 
> (c) the AI system is intended to detect decision-making patterns or deviations from prior decision-making patterns and is not meant to replace or influence the previously completed human assessment, without proper human review; or
> 
> (d) the AI system is intended to perform a preparatory task to an assessment relevant for the purposes of the use cases listed in Annex III.
> 
> Notwithstanding the first subparagraph, an AI system referred to in Annex III shall always be considered to be high-risk where the AI system performs profiling of natural persons.


**E8**

#### document:1/enacting_terms:1/chapter:III/section:5/article:49/paragraph:2

Chunk ID `d3c7114b5ffdaeb3382cbb3e6917cf1c838074b82f0398ed856e222c42ecb686` · CELEX `02024R1689-20260727` · 版本 `001.001.0`

XML `./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[3]/DIVISION[5]/ARTICLE[10]/PARAG[2]`

> 2.
> 
> Before placing on the market or putting into service an AI system for which the provider has concluded that it is not high-risk according to Article 6(3), that provider or, where applicable, the authorised representative shall register themselves and that system in the EU database referred to in Article 71.

