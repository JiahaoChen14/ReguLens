# s05-en

Does the Regulation apply to AI systems used exclusively for military, defence or national security purposes?

固定于 2026-07-27 整合快照。题内日期为该快照的条文所载日期。

人工审核状态 **Pending**

可选状态 `Pending` · `Approved` · `Needs Revision` · `Requires Adjudication`

审核者与日期由授权人员在完成时填写。

## 原始 Draft 标注

<details><summary>完整原始记录</summary>

```json
{
  "question_id": "s05-en",
  "question_group_id": "s05",
  "upstream_question_id": "s05",
  "question": "Does the Regulation apply to AI systems used exclusively for military, defence or national security purposes?",
  "query_language": "en",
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

- **question**　Does the Regulation apply to AI systems used exclusively for military, defence or national security purposes?
- **answerability**　true
- **objectives**　Determine applicability based on Article 2(3) exclusions.
- **dependencies**　E1
- **claims**　c1: The Regulation does not apply to AI systems placed on the market, put into service, or used exclusively for military, defence or national security purposes, regardless of the entity type.
- **evidence**　g1 (E1)
- **answer**　The Regulation does not apply to AI systems where and in so far they are placed on the market, put into service, or used with or without modification exclusively for military, defence or national security purposes, regardless of the type of entity carrying out those activities. It also excludes systems not placed on the market in the Union if their output is used there exclusively for such purposes.
- **open**　None
- **decision**　retain

[原始响应与逐题 Prompt SHA-256](independent/s05-en.json)

## 模型分歧

核心排除一致。AI 2 追加的跨境句只说未在欧盟投放市场，遗漏第三段并列的未在欧盟投入使用。AI 1 保留聚焦题设的原答案。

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

