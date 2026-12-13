# x16-zh

完成基本权利影响评估后，部署者必须通知谁？

固定于 2026-07-27 整合快照。题内日期为该快照的条文所载日期。

人工审核状态 **Pending**

可选状态 `Pending` · `Approved` · `Needs Revision` · `Requires Adjudication`

审核者与日期由授权人员在完成时填写。

## 原始 Draft 标注

<details><summary>完整原始记录</summary>

```json
{
  "question_id": "x16-zh",
  "question_group_id": "x16",
  "upstream_question_id": "x16",
  "question": "完成基本权利影响评估后，部署者必须通知谁？",
  "query_language": "zh",
  "question_type": "deployer_obligation",
  "hop_type": "Single-hop",
  "split": "dev",
  "expected_subqueries": [
    {
      "subquery_id": "q1",
      "purpose": "部署者须向市场监督机构通知评估结果，并提交填好的模板；第 46 条第 1 款所述情形可免于通知。",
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
    "0ffbcc399b6b501f993ce2a532d805a2e683bc6e06231872140d67d6d8e29299"
  ],
  "expected_article_refs": [
    "art_27(3)"
  ],
  "expected_evidence_groups": [
    {
      "group_id": "g1",
      "role": "required",
      "reference": "art_27(3)",
      "alternatives": [
        [
          "0ffbcc399b6b501f993ce2a532d805a2e683bc6e06231872140d67d6d8e29299"
        ]
      ]
    }
  ],
  "expected_claims": [
    {
      "claim_id": "c1",
      "text": "部署者须向市场监督机构通知评估结果，并提交填好的模板；第 46 条第 1 款所述情形可免于通知。",
      "evidence_group_ids": [
        "g1"
      ]
    }
  ],
  "reference_answer": "部署者须向市场监督机构通知评估结果，并提交填好的模板；第 46 条第 1 款所述情形可免于通知。",
  "required_facts": [
    "部署者须向市场监督机构通知评估结果，并提交填好的模板；第 46 条第 1 款所述情形可免于通知。"
  ],
  "answerable": true,
  "refusal_reason": null,
  "source_url": "http://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0001.01/zip",
  "CELEX": "02024R1689-20260727",
  "document_version": "001.001.0",
  "temporal_scope": "固定于 2026-07-27 整合快照。题内日期为该快照的条文所载日期。",
  "verification_status": "Draft",
  "review": null,
  "confusion_notes": "第 27 条第 1 款列明评估义务主体，通知义务在第 3 款。",
  "source_evidence": [
    {
      "chunk_id": "0ffbcc399b6b501f993ce2a532d805a2e683bc6e06231872140d67d6d8e29299",
      "article": "27",
      "paragraph": "3",
      "annex": null,
      "point": null,
      "structure_path": "document:1/enacting_terms:1/chapter:III/section:3/article:27/paragraph:3",
      "source_xml_locator": "./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[3]/DIVISION[3]/ARTICLE[12]/PARAG[3]",
      "source_url": "http://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0001.01/zip",
      "celex": "02024R1689-20260727",
      "document_version": "001.001.0",
      "official_excerpt": "3.\n\nOnce the assessment referred to in paragraph 1 of this Article has been performed, the deployer shall notify the market surveillance authority of its results, submitting the filled-out template referred to in paragraph 5 of this Article as part of the notification. In the case referred to in Article 46(1), deployers may be exempt from that obligation to notify."
    }
  ],
  "diagnostic_tags": []
}
```

</details>

## AI 1 · Codex

- **问题与可答性**　题设是已经完成 Art. 27(1) 的评估，问通知谁。Art. 27(3) 可直接回答。
- **研究目标与依赖**　q1 无需重新判定评估适用范围，也无需前置依赖。
- **必要主张**　c1 的主体、受通知机构、内容、提交模板和可能豁免均准确。第 46(1) 款情形不自动免除通知。
- **证据组**　g1 足以支持题问及豁免提示。若答案展开何种例外适用，须结合 Art. 46(1)，其本身不证明一般通知义务。Art. 27(1) 已属 Locked Test 必需证据，仅用于核对题设。
- **参考答案**　保留原答案，通知接收方已明确。

## AI 2 · 独立盲审

- **question**　After completing the fundamental rights impact assessment, who must the deployer notify?
- **answerability**　true
- **objectives**　Identify the recipient of the notification and any exemptions.
- **dependencies**　E2 (Art. 27(3)) defines the obligation; E4 (Art. 46(1)) defines the exemption condition.
- **claims**　c1: Deployer must notify market surveillance authority with results and filled template; exempt if Art. 46(1) applies.
- **evidence**　E2 supports c1's main obligation; E4 supports c1's exemption clause.
- **answer**　The deployer must notify the market surveillance authority of the assessment results, submitting the filled-out template referred to in paragraph 5. However, deployers may be exempt from this obligation in cases referred to in Article 46(1).
- **open**　None; all conditions and exceptions are explicitly covered by the provided text.
- **decision**　retain

[原始响应与逐题 Prompt SHA-256](independent/x16-zh.json)

## 模型分歧

两轮同意通知市场监督机构。AI 2 的 claims 将 Art. 46(1) 概括为必然豁免，其答案写的是可能。Art. 27(3) 使用可能豁免的表述，Art. 46(1) 本身是临时上市或投入使用授权。保留原稿的可能豁免。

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

#### document:1/enacting_terms:1/chapter:III/section:3/article:27/paragraph:1

Chunk ID `0555c5b7cd0beed77cfd46af0c8527a37df5a4fbd131723e4299ee00c8c9641e` · CELEX `02024R1689-20260727` · 版本 `001.001.0`

XML `./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[3]/DIVISION[3]/ARTICLE[12]/PARAG[1]`

> 1.
> 
> Prior to deploying a high-risk AI system referred to in Article 6(2), with the exception of high-risk AI systems intended to be used in the area listed in point 2 of Annex III, deployers that are bodies governed by public law, or are private entities providing public services, and deployers of high-risk AI systems referred to in points 5 (b) and (c) of Annex III, shall perform an assessment of the impact on fundamental rights that the use of such system may produce. For that purpose, deployers shall perform an assessment consisting of:
> 
> (a) a description of the deployer’s processes in which the high-risk AI system will be used in line with its intended purpose;
> 
> (b) a description of the period of time within which, and the frequency with which, each high-risk AI system is intended to be used;
> 
> (c) the categories of natural persons and groups likely to be affected by its use in the specific context;
> 
> (d) the specific risks of harm likely to have an impact on the categories of natural persons or groups of persons identified pursuant to point (c) of this paragraph, taking into account the information given by the provider pursuant to Article 13;
> 
> (e) a description of the implementation of human oversight measures, according to the instructions for use;
> 
> (f) the measures to be taken in the case of the materialisation of those risks, including the arrangements for internal governance and complaint mechanisms.


**E2**

#### document:1/enacting_terms:1/chapter:III/section:3/article:27/paragraph:3

Chunk ID `0ffbcc399b6b501f993ce2a532d805a2e683bc6e06231872140d67d6d8e29299` · CELEX `02024R1689-20260727` · 版本 `001.001.0`

XML `./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[3]/DIVISION[3]/ARTICLE[12]/PARAG[3]`

> 3.
> 
> Once the assessment referred to in paragraph 1 of this Article has been performed, the deployer shall notify the market surveillance authority of its results, submitting the filled-out template referred to in paragraph 5 of this Article as part of the notification. In the case referred to in Article 46(1), deployers may be exempt from that obligation to notify.


**E4**

#### document:1/enacting_terms:1/chapter:III/section:5/article:46/paragraph:1

Chunk ID `62d52714cacfffbdf99532578754aa0bf01da940f709bfe278ba7958b0a884e3` · CELEX `02024R1689-20260727` · 版本 `001.001.0`

XML `./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[3]/DIVISION[5]/ARTICLE[7]/PARAG[1]`

> 1.
> 
> By way of derogation from Article 43 and upon a duly justified request, any market surveillance authority may authorise the placing on the market or the putting into service of specific high-risk AI systems within the territory of the Member State concerned, for exceptional reasons of public security or the protection of life and health of persons, environmental protection or the protection of key industrial and infrastructural assets. That authorisation shall be for a limited period while the necessary conformity assessment procedures are being carried out, taking into account the exceptional reasons justifying the derogation. The completion of those procedures shall be undertaken without undue delay.

