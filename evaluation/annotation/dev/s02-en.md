# s02-en

From what date does the EU AI Act generally apply?

固定于 2026-07-27 整合快照。题内日期为该快照的条文所载日期。

人工审核状态 **Pending**

可选状态 `Pending` · `Approved` · `Needs Revision` · `Requires Adjudication`

审核者与日期由授权人员在完成时填写。

## 原始 Draft 标注

<details><summary>完整原始记录</summary>

```json
{
  "question_id": "s02-en",
  "question_group_id": "s02",
  "upstream_question_id": "s02",
  "question": "From what date does the EU AI Act generally apply?",
  "query_language": "en",
  "question_type": "temporal",
  "hop_type": "Single-hop",
  "split": "dev",
  "expected_subqueries": [
    {
      "subquery_id": "q1",
      "purpose": "适用的一般日期为 2026 年 8 月 2 日，分阶段适用的例外见同条后续规定。",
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
    "0bf4e9a21a30327da860493cf94311cd285b9812a3cdb20aa54510cb2100a1e3"
  ],
  "expected_article_refs": [
    "art_113"
  ],
  "expected_evidence_groups": [
    {
      "group_id": "g1",
      "role": "required",
      "reference": "art_113",
      "alternatives": [
        [
          "0bf4e9a21a30327da860493cf94311cd285b9812a3cdb20aa54510cb2100a1e3"
        ]
      ]
    }
  ],
  "expected_claims": [
    {
      "claim_id": "c1",
      "text": "适用的一般日期为 2026 年 8 月 2 日，分阶段适用的例外见同条后续规定。",
      "evidence_group_ids": [
        "g1"
      ]
    }
  ],
  "reference_answer": "适用的一般日期为 2026 年 8 月 2 日，分阶段适用的例外见同条后续规定。",
  "required_facts": [
    "适用的一般日期为 2026 年 8 月 2 日，分阶段适用的例外见同条后续规定。"
  ],
  "answerable": true,
  "refusal_reason": null,
  "source_url": "http://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0001.01/zip",
  "CELEX": "02024R1689-20260727",
  "document_version": "001.001.0",
  "temporal_scope": "固定于 2026-07-27 整合快照。题内日期为该快照的条文所载日期。",
  "verification_status": "Draft",
  "review": null,
  "confusion_notes": "区分生效日期（公布后第二十日）和一般适用日期。",
  "source_evidence": [
    {
      "chunk_id": "0bf4e9a21a30327da860493cf94311cd285b9812a3cdb20aa54510cb2100a1e3",
      "article": "113",
      "paragraph": null,
      "annex": null,
      "point": null,
      "structure_path": "document:1/enacting_terms:1/chapter:XIII/article:113/subparagraph:2",
      "source_xml_locator": "./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[13]/ARTICLE[12]/ALINEA[2]",
      "source_url": "http://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0001.01/zip",
      "celex": "02024R1689-20260727",
      "document_version": "001.001.0",
      "official_excerpt": "It shall apply from 2 August 2026."
    }
  ],
  "diagnostic_tags": []
}
```

</details>

## AI 1 · Codex

- **问题与可答性**　一般适用日明确。题目可由冻结法条直接回答。生效日及分阶段日期属于不同概念。
- **研究目标与依赖**　q1 覆盖唯一目标，无前置依赖。
- **必要主张**　c1 的一般日期正确。例外提示可保留为背景，不将整张时间表计为必答。
- **证据组**　g1 的 Art. 113 第二无编号段足以支持一般日期。第三无编号段支持例外提示，作为审核背景。序言或生效日段不能作为等价替代。
- **参考答案**　参考答案足够。若人工要求逐一列出例外，需改变题目范围，并处理例外 Chunk 已属 Locked Test 必需证据的问题。

## AI 2 · 独立盲审

- **question**　From what date does the EU AI Act generally apply?
- **answerability**　true
- **objectives**　Identify the general application date and note phased exceptions.
- **dependencies**　E1, E2, E3
- **claims**　c1: General application is 2 August 2026; phased exceptions exist in same article.
- **evidence**　g1: [E1, E2, E3]
- **answer**　The EU AI Act generally applies from 2 August 2026. Phased exceptions apply to specific chapters and articles as detailed in Article 113 (e.g., Chapters I & II from 2 February 2025; other chapters from 2 August 2025 or later dates).
- **open**　None.
- **decision**　retain

[原始响应与逐题 Prompt SHA-256](independent/s02-en.json)

## 模型分歧

AI 2 建议将 E1–E3 都列给 g1。AI 1 仅保留 E1 为必需依据，E2 证明生效日机制，E3 证明分阶段例外。一般适用日仅需 E1，且 E3 已用于 Locked Test 的必需证据。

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

#### document:1/enacting_terms:1/chapter:XIII/article:113/subparagraph:2

Chunk ID `0bf4e9a21a30327da860493cf94311cd285b9812a3cdb20aa54510cb2100a1e3` · CELEX `02024R1689-20260727` · 版本 `001.001.0`

XML `./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[13]/ARTICLE[12]/ALINEA[2]`

> It shall apply from 2 August 2026.


**E2**

#### document:1/enacting_terms:1/chapter:XIII/article:113/subparagraph:1

Chunk ID `438decacb00ebb313b7dc991cb22be5f41c7fe5e59eef71a0c2d40b77aefd4de` · CELEX `02024R1689-20260727` · 版本 `001.001.0`

XML `./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[13]/ARTICLE[12]/ALINEA[1]`

> This Regulation shall enter into force on the twentieth day following that of its publication in the Official Journal of the European Union.


**E3**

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

