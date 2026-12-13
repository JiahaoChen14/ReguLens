# s05-zh

该条例是否适用于专门用于军事、国防或国家安全目的的 AI 系统？

固定于 2026-07-27 整合快照。题内日期为该快照的条文所载日期。

人工审核状态 **Pending**

可选状态 `Pending` · `Approved` · `Needs Revision` · `Requires Adjudication`

审核者与日期由授权人员在完成时填写。

## 原始 Draft 标注

<details><summary>完整原始记录</summary>

```json
{
  "question_id": "s05-zh",
  "question_group_id": "s05",
  "upstream_question_id": "s05",
  "question": "该条例是否适用于专门用于军事、国防或国家安全目的的 AI 系统？",
  "query_language": "zh",
  "question_type": "scope",
  "hop_type": "Single-hop",
  "split": "dev",
  "expected_subqueries": [
    {
      "subquery_id": "q1",
      "purpose": "在投放市场、投入使用或使用的范围内，专用于军事、国防或国家安全的 AI 系统不适用本条例，无论从事这些活动的实体为何。",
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
    "2ec45700f549fb240c727941f5f428377fb09316467ba3e3d7dbbbc67e178a40"
  ],
  "expected_article_refs": [
    "art_2(3)"
  ],
  "expected_evidence_groups": [
    {
      "group_id": "g1",
      "role": "required",
      "reference": "art_2(3)",
      "alternatives": [
        [
          "2ec45700f549fb240c727941f5f428377fb09316467ba3e3d7dbbbc67e178a40"
        ]
      ]
    }
  ],
  "expected_claims": [
    {
      "claim_id": "c1",
      "text": "在投放市场、投入使用或使用的范围内，专用于军事、国防或国家安全的 AI 系统不适用本条例，无论从事这些活动的实体为何。",
      "evidence_group_ids": [
        "g1"
      ]
    }
  ],
  "reference_answer": "在投放市场、投入使用或使用的范围内，专用于军事、国防或国家安全的 AI 系统不适用本条例，无论从事这些活动的实体为何。",
  "required_facts": [
    "在投放市场、投入使用或使用的范围内，专用于军事、国防或国家安全的 AI 系统不适用本条例，无论从事这些活动的实体为何。"
  ],
  "answerable": true,
  "refusal_reason": null,
  "source_url": "http://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0001.01/zip",
  "CELEX": "02024R1689-20260727",
  "document_version": "001.001.0",
  "temporal_scope": "固定于 2026-07-27 整合快照。题内日期为该快照的条文所载日期。",
  "verification_status": "Draft",
  "review": null,
  "confusion_notes": "混合用途不能直接套用专用目的排除。",
  "source_evidence": [
    {
      "chunk_id": "2ec45700f549fb240c727941f5f428377fb09316467ba3e3d7dbbbc67e178a40",
      "article": "2",
      "paragraph": "3",
      "annex": null,
      "point": null,
      "structure_path": "document:1/enacting_terms:1/chapter:I/article:2/paragraph:3",
      "source_xml_locator": "./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[1]/ARTICLE[2]/PARAG[3]",
      "source_url": "http://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0001.01/zip",
      "celex": "02024R1689-20260727",
      "document_version": "001.001.0",
      "official_excerpt": "3.\n\nThis Regulation does not apply to areas outside the scope of Union law, and shall not, in any event, affect the competences of the Member States concerning national security, regardless of the type of entity entrusted by the Member States with carrying out tasks in relation to those competences.\n\nThis Regulation does not apply to AI systems where and in so far they are placed on the market, put into service, or used with or without modification exclusively for military, defence or national security purposes, regardless of the type of entity carrying out those activities.\n\nThis Regulation does not apply to AI systems which are not placed on the market or put into service in the Union, where the output is used in the Union exclusively for military, defence or national security purposes, regardless of the type of entity carrying out those activities."
    }
  ],
  "diagnostic_tags": []
}
```

</details>

## AI 1 · Codex

- **问题与可答性**　两轨均问专用系统，冻结 Art. 2(3) 可直接回答。
- **研究目标与依赖**　q1 无需依赖，主体和适用范围在同一条款核实。
- **必要主张**　c1 正确反映专用程度及实体类型不影响排除。仅在专用使用范围内排除。境外系统的输出专用于这些目的另有一段。
- **证据组**　g1 已含三个无编号分段，法律结论直接来自第二分段。缩短摘录以突出第二分段可选，原 Chunk 足够。
- **参考答案**　原答案覆盖题意。一般国家安全权限和境外输出可作为补充范围说明。

## AI 2 · 独立盲审

- **question**　该条例是否适用于专门用于军事、国防或国家安全目的的 AI 系统？
- **answerability**　true
- **objectives**　确定欧盟 AI 法案对专用于军事/国防/国家安全目的系统的排除范围。
- **dependencies**　无外部依赖，仅依赖法条原文。
- **claims**　c1: 在投放市场、投入使用或使用的范围内，专用于军事、国防或国家安全的 AI 系统不适用本条例，无论从事这些活动的实体为何。
- **evidence**　E1 (art_2(3)) 明确列出三种排除情形：(a) 在欧盟投放市场/投入使用/使用且 exclusively for military/defence/national security；(b) 未在欧盟投放市场/投入使用但输出在欧盟 exclusively for military/defence/national security。
- **answer**　是，但仅限于‘专用于’（exclusively）军事、国防或国家安全目的的系统，无论其是否由成员国实体操作或在何处部署。若系统具有混合用途或非专用于上述目的，则不适用排除条款。
- **open**　无未决事实问题；答案完全可由 E1 支持。
- **decision**　retain

[原始响应与逐题 Prompt SHA-256](independent_retry/s05-zh.json)

## 模型分歧

AI 2 的 c1 正确表明排除，但其参考答案以「是」回答是否适用，并将排除概括为不论部署地点。保留候选原答案。Art. 2(3) 第二段规定专用活动的排除，第三段另外明定境外系统输出在欧盟专用的情形。

## 建议修改内容

保留原标注。

## 未解决问题

交由人工确认下列各项。

## 人工逐项确认

- [ ] Answerability / Refusal Reason
- [ ] Dependencies
- [ ] Reference Answer
- [ ] Objective `q1`
- [ ] Required Claim `c1`
- [ ] Evidence Group `g1`

## 官方英文原文

[EUR-Lex 冻结版本](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/eng)

E 编号对应独立模型输入。各节保留冻结 Chunk 坐标，证据充分性由人工逐组确认。

**E1**

#### document:1/enacting_terms:1/chapter:I/article:2/paragraph:3

Chunk ID `2ec45700f549fb240c727941f5f428377fb09316467ba3e3d7dbbbc67e178a40` · CELEX `02024R1689-20260727` · 版本 `001.001.0`

XML `./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[1]/ARTICLE[2]/PARAG[3]`

> 3.
> 
> This Regulation does not apply to areas outside the scope of Union law, and shall not, in any event, affect the competences of the Member States concerning national security, regardless of the type of entity entrusted by the Member States with carrying out tasks in relation to those competences.
> 
> This Regulation does not apply to AI systems where and in so far they are placed on the market, put into service, or used with or without modification exclusively for military, defence or national security purposes, regardless of the type of entity carrying out those activities.
> 
> This Regulation does not apply to AI systems which are not placed on the market or put into service in the Union, where the output is used in the Union exclusively for military, defence or national security purposes, regardless of the type of entity carrying out those activities.

