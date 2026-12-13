# x12-zh

高风险 AI 系统经过实质性修改后，是否须重新进行合格评定？

固定于 2026-07-27 整合快照。题内日期为该快照的条文所载日期。

人工审核状态 **Pending**

可选状态 `Pending` · `Approved` · `Needs Revision` · `Requires Adjudication`

审核者与日期由授权人员在完成时填写。

## 原始 Draft 标注

<details><summary>完整原始记录</summary>

```json
{
  "question_id": "x12-zh",
  "question_group_id": "x12",
  "upstream_question_id": "x12",
  "question": "高风险 AI 系统经过实质性修改后，是否须重新进行合格评定？",
  "query_language": "zh",
  "question_type": "procedure",
  "hop_type": "Single-hop",
  "split": "dev",
  "expected_subqueries": [
    {
      "subquery_id": "q1",
      "purpose": "已经评定的高风险系统发生实质性修改后须重新评定，无论再分销还是原部署者继续使用。持续学习系统在初次评定时预先确定且列入规定技术文档的变更不构成实质性修改。",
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
    "61a0de6c7a85a7ac8d5736de8da1e5d76f74c707222f1ef5241a876debfea162"
  ],
  "expected_article_refs": [
    "art_43(4)"
  ],
  "expected_evidence_groups": [
    {
      "group_id": "g1",
      "role": "required",
      "reference": "art_43(4)",
      "alternatives": [
        [
          "61a0de6c7a85a7ac8d5736de8da1e5d76f74c707222f1ef5241a876debfea162"
        ]
      ]
    }
  ],
  "expected_claims": [
    {
      "claim_id": "c1",
      "text": "已经评定的高风险系统发生实质性修改后须重新评定，无论再分销还是原部署者继续使用。持续学习系统在初次评定时预先确定且列入规定技术文档的变更不构成实质性修改。",
      "evidence_group_ids": [
        "g1"
      ]
    }
  ],
  "reference_answer": "已经评定的高风险系统发生实质性修改后须重新评定，无论再分销还是原部署者继续使用。持续学习系统在初次评定时预先确定且列入规定技术文档的变更不构成实质性修改。",
  "required_facts": [
    "已经评定的高风险系统发生实质性修改后须重新评定，无论再分销还是原部署者继续使用。持续学习系统在初次评定时预先确定且列入规定技术文档的变更不构成实质性修改。"
  ],
  "answerable": true,
  "refusal_reason": null,
  "source_url": "http://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0001.01/zip",
  "CELEX": "02024R1689-20260727",
  "document_version": "001.001.0",
  "temporal_scope": "固定于 2026-07-27 整合快照。题内日期为该快照的条文所载日期。",
  "verification_status": "Draft",
  "review": null,
  "confusion_notes": "区分实质性修改和第 43 条第 4 款第二段所述预定变化。",
  "source_evidence": [
    {
      "chunk_id": "61a0de6c7a85a7ac8d5736de8da1e5d76f74c707222f1ef5241a876debfea162",
      "article": "43",
      "paragraph": "4",
      "annex": null,
      "point": null,
      "structure_path": "document:1/enacting_terms:1/chapter:III/section:5/article:43/paragraph:4",
      "source_xml_locator": "./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[3]/DIVISION[5]/ARTICLE[4]/PARAG[4]",
      "source_url": "http://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0001.01/zip",
      "celex": "02024R1689-20260727",
      "document_version": "001.001.0",
      "official_excerpt": "4.\n\nHigh-risk AI systems that have already been subject to a conformity assessment procedure shall undergo a new conformity assessment procedure in the event of a substantial modification, regardless of whether the modified system is intended to be further distributed or continues to be used by the current deployer.\n\nFor high-risk AI systems that continue to learn after being placed on the market or put into service, changes to the high-risk AI system and its performance that have been pre-determined by the provider at the moment of the initial conformity assessment and are part of the information contained in the technical documentation referred to in point 2(f) of Annex IV, shall not constitute a substantial modification."
    }
  ],
  "diagnostic_tags": []
}
```

</details>

## AI 1 · Codex

- **问题与可答性**　可答，题设已给出发生实质性修改。个案是否构成实质性修改取决于修改事实，可按 Art. 3(23) 说明。
- **研究目标与依赖**　一个目标即可。一般规则和持续学习限定分项评分，无前置依赖。
- **必要主张**　c1 的重新评定结论正确。持续学习限定补明发生在投放市场或投入使用后、由提供者预先确定、变更涉及系统及性能且载于 Annex IV 2(f) 文档。
- **证据组**　g1 已涵盖两规则。Art. 3(23) 定义为补充。Art. 46(1) 的临时授权属于特定例外情境，不是证明免于评定的替代路径。
- **参考答案**　明确持续学习的具体限定，原部署者继续使用仍适用重新评定规则。

## AI 2 · 独立盲审

- **question**　高风险 AI 系统经过实质性修改后，是否须重新进行合格评定？
- **answerability**　true
- **objectives**　确定已评定的高风险系统在发生实质性修改后是否需要重新评定；明确持续学习系统的预定义变更是否构成实质性修改。
- **dependencies**　需引用 E2 以确立实质性修改的触发条件及例外情形；E1 用于界定‘实质性修改’的定义边界。
- **claims**　c1: 已评定的高风险系统发生实质性修改后须重新评定，无论再分销还是原部署者继续使用。持续学习系统在初次评定时预先确定且列入规定技术文档的变更不构成实质性修改。
- **evidence**　E2 (art_43(4)) 直接回答核心问题；E1 (art_3(23)) 提供‘实质性修改’的定义以辅助理解例外条款；E4 (art_25) 说明第三方修改导致系统仍属高风险时的责任归属，虽非直接答案但构成相关背景。
- **answer**　是的，根据 E2，已评定的高风险系统在发生实质性修改后须重新进行合格评定，无论其是再分销还是由原部署者继续使用。然而，对于持续学习系统，若变更在初次评定时已由提供者预先确定并包含在技术文档中（E2），则不构成实质性修改。
- **open**　无未决法律解释问题；所有关键事实已在 E2 中明确。
- **decision**　retain

[原始响应与逐题 Prompt SHA-256](independent/x12-zh.json)

## 模型分歧

两轮都找到 Art. 3(23) 的定义。AI 2 保留单一 c1，并提出 Art. 25 作为背景。AI 1 将持续学习限定单列并补全初评时点、上市后持续学习及附件 IV 2(f) 文档的准确限定。Art. 25(1) 分配修改后的提供者责任，无需新增为本题 Gold。

## 建议修改内容

<details><summary>候选字段及完整新值</summary>

```json
{
  "expected_subqueries": [
    {
      "subquery_id": "q1",
      "purpose": "核实实质性修改后重新合格评定及持续学习限定",
      "dependencies": [],
      "expected_evidence": [
        "g1"
      ],
      "required_claims": [
        "c1",
        "c2"
      ]
    }
  ],
  "expected_article_refs": [
    "art_43(4)",
    "art_3(23)"
  ],
  "expected_evidence_groups": [
    {
      "group_id": "g1",
      "role": "required",
      "reference": "art_43(4)",
      "alternatives": [
        [
          "61a0de6c7a85a7ac8d5736de8da1e5d76f74c707222f1ef5241a876debfea162"
        ]
      ]
    },
    {
      "group_id": "a_def",
      "role": "auxiliary",
      "reference": "art_3(23)",
      "alternatives": [
        [
          "19c3323dc6c93b6de95a1118f8d11422555bd8f1acebcff2407f6d15ed9977aa"
        ]
      ]
    }
  ],
  "expected_claims": [
    {
      "claim_id": "c1",
      "text": "已经合格评定的高风险 AI 系统发生实质性修改后须重新评定，不论拟再分销还是由原部署者继续使用。",
      "evidence_group_ids": [
        "g1"
      ]
    },
    {
      "claim_id": "c2",
      "text": "系统在投放市场或投入使用后继续学习的，提供者在初次评定时预先确定并载入附件 IV 第 2(f) 点所指技术文档的系统及其性能变更，不构成实质性修改。",
      "evidence_group_ids": [
        "g1"
      ]
    }
  ],
  "reference_answer": "已经合格评定的高风险 AI 系统发生实质性修改后须重新评定，不论拟再分销还是由原部署者继续使用。 系统在投放市场或投入使用后继续学习的，提供者在初次评定时预先确定并载入附件 IV 第 2(f) 点所指技术文档的系统及其性能变更，不构成实质性修改。",
  "required_facts": [
    "已经合格评定的高风险 AI 系统发生实质性修改后须重新评定，不论拟再分销还是由原部署者继续使用。",
    "系统在投放市场或投入使用后继续学习的，提供者在初次评定时预先确定并载入附件 IV 第 2(f) 点所指技术文档的系统及其性能变更，不构成实质性修改。"
  ],
  "source_evidence": [
    {
      "chunk_id": "61a0de6c7a85a7ac8d5736de8da1e5d76f74c707222f1ef5241a876debfea162",
      "article": "43",
      "paragraph": "4",
      "annex": null,
      "point": null,
      "structure_path": "document:1/enacting_terms:1/chapter:III/section:5/article:43/paragraph:4",
      "source_xml_locator": "./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[3]/DIVISION[5]/ARTICLE[4]/PARAG[4]",
      "source_url": "http://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0001.01/zip",
      "celex": "02024R1689-20260727",
      "document_version": "001.001.0",
      "official_excerpt": "4.\n\nHigh-risk AI systems that have already been subject to a conformity assessment procedure shall undergo a new conformity assessment procedure in the event of a substantial modification, regardless of whether the modified system is intended to be further distributed or continues to be used by the current deployer.\n\nFor high-risk AI systems that continue to learn after being placed on the market or put into service, changes to the high-risk AI system and its performance that have been pre-determined by the provider at the moment of the initial conformity assessment and are part of the information contained in the technical documentation referred to in point 2(f) of Annex IV, shall not constitute a substantial modification."
    },
    {
      "chunk_id": "19c3323dc6c93b6de95a1118f8d11422555bd8f1acebcff2407f6d15ed9977aa",
      "article": "3",
      "paragraph": null,
      "annex": null,
      "point": null,
      "structure_path": "document:1/enacting_terms:1/chapter:I/article:3/subparagraph:1/definition:23",
      "source_xml_locator": "./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[1]/ARTICLE[3]/ALINEA[1]/LIST[1]/ITEM[25]",
      "source_url": "http://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0001.01/zip",
      "celex": "02024R1689-20260727",
      "document_version": "001.001.0",
      "official_excerpt": "(23) ‘substantial modification’ means a change to an AI system after its placing on the market or putting into service which is not foreseen or planned in the initial conformity assessment carried out by the provider and as a result of which the compliance of the AI system with the requirements set out in Chapter III, Section 2 is affected or results in a modification to the intended purpose for which the AI system has been assessed;"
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
- [ ] Required Claim `c2`
- [ ] Evidence Group `g1`
- [ ] Evidence Group `a_def`

## 官方英文原文

[EUR-Lex 冻结版本](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/eng)

E 编号对应独立模型输入。各节保留冻结 Chunk 坐标，证据充分性由人工逐组确认。

**E1**

#### document:1/enacting_terms:1/chapter:I/article:3/subparagraph:1/definition:23

Chunk ID `19c3323dc6c93b6de95a1118f8d11422555bd8f1acebcff2407f6d15ed9977aa` · CELEX `02024R1689-20260727` · 版本 `001.001.0`

XML `./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[1]/ARTICLE[3]/ALINEA[1]/LIST[1]/ITEM[25]`

> (23) ‘substantial modification’ means a change to an AI system after its placing on the market or putting into service which is not foreseen or planned in the initial conformity assessment carried out by the provider and as a result of which the compliance of the AI system with the requirements set out in Chapter III, Section 2 is affected or results in a modification to the intended purpose for which the AI system has been assessed;


**E2**

#### document:1/enacting_terms:1/chapter:III/section:5/article:43/paragraph:4

Chunk ID `61a0de6c7a85a7ac8d5736de8da1e5d76f74c707222f1ef5241a876debfea162` · CELEX `02024R1689-20260727` · 版本 `001.001.0`

XML `./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[3]/DIVISION[5]/ARTICLE[4]/PARAG[4]`

> 4.
> 
> High-risk AI systems that have already been subject to a conformity assessment procedure shall undergo a new conformity assessment procedure in the event of a substantial modification, regardless of whether the modified system is intended to be further distributed or continues to be used by the current deployer.
> 
> For high-risk AI systems that continue to learn after being placed on the market or put into service, changes to the high-risk AI system and its performance that have been pre-determined by the provider at the moment of the initial conformity assessment and are part of the information contained in the technical documentation referred to in point 2(f) of Annex IV, shall not constitute a substantial modification.


**E3**

#### document:1/enacting_terms:1/chapter:III/section:5/article:46/paragraph:1

Chunk ID `62d52714cacfffbdf99532578754aa0bf01da940f709bfe278ba7958b0a884e3` · CELEX `02024R1689-20260727` · 版本 `001.001.0`

XML `./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[3]/DIVISION[5]/ARTICLE[7]/PARAG[1]`

> 1.
> 
> By way of derogation from Article 43 and upon a duly justified request, any market surveillance authority may authorise the placing on the market or the putting into service of specific high-risk AI systems within the territory of the Member State concerned, for exceptional reasons of public security or the protection of life and health of persons, environmental protection or the protection of key industrial and infrastructural assets. That authorisation shall be for a limited period while the necessary conformity assessment procedures are being carried out, taking into account the exceptional reasons justifying the derogation. The completion of those procedures shall be undertaken without undue delay.


**E4**

#### document:1/enacting_terms:1/chapter:III/section:3/article:25/paragraph:1

Chunk ID `fd43710f79a64e05ab2ea4fc1864028f660499b78aedd023afe0b3e60aad7b8b` · CELEX `02024R1689-20260727` · 版本 `001.001.0`

XML `./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[3]/DIVISION[3]/ARTICLE[10]/PARAG[1]`

> 1.
> 
> Any distributor, importer, deployer or other third-party shall be considered to be a provider of a high-risk AI system for the purposes of this Regulation and shall be subject to the obligations of the provider under Article 16, in any of the following circumstances:
> 
> (a) they put their name or trademark on a high-risk AI system already placed on the market or put into service, without prejudice to contractual arrangements stipulating that the obligations are otherwise allocated;
> 
> (b) they make a substantial modification to a high-risk AI system that has already been placed on the market or has already been put into service in such a way that it remains a high-risk AI system pursuant to Article 6;
> 
> (c) they modify the intended purpose of an AI system, including a general-purpose AI system, which has not been classified as high-risk and has already been placed on the market or put into service in such a way that the AI system concerned becomes a high-risk AI system in accordance with Article 6.

