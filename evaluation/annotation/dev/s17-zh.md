# s17-zh

对中小企业，行政罚款上限按营业额比例还是按固定金额确定？

固定于 2026-07-27 整合快照。题内日期为该快照的条文所载日期。

人工审核状态 **Pending**

可选状态 `Pending` · `Approved` · `Needs Revision` · `Requires Adjudication`

审核者与日期由授权人员在完成时填写。

## 原始 Draft 标注

<details><summary>完整原始记录</summary>

```json
{
  "question_id": "s17-zh",
  "question_group_id": "s17",
  "upstream_question_id": "s17",
  "question": "对中小企业，行政罚款上限按营业额比例还是按固定金额确定？",
  "query_language": "zh",
  "question_type": "penalty",
  "hop_type": "Single-hop",
  "split": "dev",
  "expected_subqueries": [
    {
      "subquery_id": "q1",
      "purpose": "第 99 条第 3 至 5 款下，对中小企业（含初创企业）的每项罚款取适用百分比金额和定额上限中的较低者。",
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
    "aa4c6bde1b00c6a368ee54e8e3b231557365c69ec689c00ef098a65410bda1aa"
  ],
  "expected_article_refs": [
    "art_99(6)"
  ],
  "expected_evidence_groups": [
    {
      "group_id": "g1",
      "role": "required",
      "reference": "art_99(6)",
      "alternatives": [
        [
          "aa4c6bde1b00c6a368ee54e8e3b231557365c69ec689c00ef098a65410bda1aa"
        ]
      ]
    }
  ],
  "expected_claims": [
    {
      "claim_id": "c1",
      "text": "第 99 条第 3 至 5 款下，对中小企业（含初创企业）的每项罚款取适用百分比金额和定额上限中的较低者。",
      "evidence_group_ids": [
        "g1"
      ]
    }
  ],
  "reference_answer": "第 99 条第 3 至 5 款下，对中小企业（含初创企业）的每项罚款取适用百分比金额和定额上限中的较低者。",
  "required_facts": [
    "第 99 条第 3 至 5 款下，对中小企业（含初创企业）的每项罚款取适用百分比金额和定额上限中的较低者。"
  ],
  "answerable": true,
  "refusal_reason": null,
  "source_url": "http://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0001.01/zip",
  "CELEX": "02024R1689-20260727",
  "document_version": "001.001.0",
  "temporal_scope": "固定于 2026-07-27 整合快照。题内日期为该快照的条文所载日期。",
  "verification_status": "Draft",
  "review": null,
  "confusion_notes": "总则中的较高者不能覆盖第 99 条第 6 款的专门规则。",
  "source_evidence": [
    {
      "chunk_id": "aa4c6bde1b00c6a368ee54e8e3b231557365c69ec689c00ef098a65410bda1aa",
      "article": "99",
      "paragraph": "6",
      "annex": null,
      "point": null,
      "structure_path": "document:1/enacting_terms:1/chapter:XII/article:99/paragraph:6",
      "source_xml_locator": "./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[12]/ARTICLE[1]/PARAG[6]",
      "source_url": "http://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0001.01/zip",
      "celex": "02024R1689-20260727",
      "document_version": "001.001.0",
      "official_excerpt": "6.\n\nIn the case of SMEs, including start-ups, each fine referred to in this Article shall be up to the percentages or amount referred to in paragraphs 3, 4 and 5, whichever thereof is lower."
    }
  ],
  "diagnostic_tags": []
}
```

</details>

## AI 1 · Codex

- **问题与可答性**　题目只问取两个适用上限中的哪一个。冻结 Art. 99(6) 足以回答；个案金额还需要具体档次和事实。
- **研究目标与依赖**　q1 单目标，给出第 3 至 5 款所涉档次的共同规则，无前置依赖。
- **必要主张**　c1 正确覆盖中小企业含初创企业及较低者规则。注意是上限。
- **证据组**　g1 直接支持所求比较规则。第 3–5 款各档次金额供背景，其中一般企业取较高者的文本不能替代 g1。
- **参考答案**　保留当前答案。

## AI 2 · 独立盲审

- **question**　For SMEs, including start-ups, are administrative fines capped by a percentage of turnover or a fixed amount?
- **answerability**　true
- **objectives**　Determine the specific calculation method (percentage vs. fixed amount) for SME fines under Article 99.
- **dependencies**　None.
- **claims**　c1: For SMEs, each fine is capped at the lower of the percentages/amounts in paragraphs 3-5 and a fixed limit.
- **evidence**　E3 (Article 99(6)) explicitly states fines for SMEs are 'up to the percentages or amount referred to in paragraphs 3, 4 and 5, whichever thereof is lower.'
- **answer**　For SMEs, including start-ups, each fine is capped at the lower of the applicable percentage of turnover (from paragraphs 3-5) and the fixed monetary amount specified in those same paragraphs.
- **open**　None.
- **decision**　retain

[原始响应与逐题 Prompt SHA-256](independent/s17-zh.json)

## 模型分歧

两轮同意继续使用 Art. 99(6) 的较低上限。第 (3)–(5) 款分别给档次，原问题不要求计算个案金额。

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

#### document:1/enacting_terms:1/chapter:XII/article:99/paragraph:5

Chunk ID `01373f5722fb3447a00e2c041a81e4dd13f94a90d0509f678197f2a8c73bdab0` · CELEX `02024R1689-20260727` · 版本 `001.001.0`

XML `./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[12]/ARTICLE[1]/PARAG[5]`

> 5.
> 
> The supply of incorrect, incomplete or misleading information to notified bodies or national competent authorities in reply to a request shall be subject to administrative fines of up to EUR 7500000 or, if the offender is an undertaking, up to 1 % of its total worldwide annual turnover for the preceding financial year, whichever is higher.


**E2**

#### document:1/enacting_terms:1/chapter:XII/article:99/paragraph:4

Chunk ID `056901fdbe0dd5d9728efc7db65a2699a1428e27e8c4ad3e96fa862bb36c7667` · CELEX `02024R1689-20260727` · 版本 `001.001.0`

XML `./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[12]/ARTICLE[1]/PARAG[4]`

> 4.
> 
> Non-compliance with any of the following provisions related to operators or notified bodies, other than those laid down in Articles 5, shall be subject to administrative fines of up to EUR 15000000 or, if the offender is an undertaking, up to 3 % of its total worldwide annual turnover for the preceding financial year, whichever is higher:
> 
> (a) obligations of providers pursuant to Article 16;
> 
> (b) obligations of authorised representatives pursuant to Article 22;
> 
> (c) obligations of importers pursuant to Article 23;
> 
> (d) obligations of distributors pursuant to Article 24;
> 
> (da) obligations of providers and operators pursuant to Article 25(2) and (4);
> 
> (e) obligations of deployers pursuant to Article 26;
> 
> (f) requirements and obligations of notified bodies pursuant to Article 31, Article 33(1), (3) and (4) or Article 34;
> 
> (g) transparency obligations for providers and deployers pursuant to Article 50.


**E3**

#### document:1/enacting_terms:1/chapter:XII/article:99/paragraph:6

Chunk ID `aa4c6bde1b00c6a368ee54e8e3b231557365c69ec689c00ef098a65410bda1aa` · CELEX `02024R1689-20260727` · 版本 `001.001.0`

XML `./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[12]/ARTICLE[1]/PARAG[6]`

> 6.
> 
> In the case of SMEs, including start-ups, each fine referred to in this Article shall be up to the percentages or amount referred to in paragraphs 3, 4 and 5, whichever thereof is lower.


**E4**

#### document:1/enacting_terms:1/chapter:XII/article:99/paragraph:3

Chunk ID `dcbebfb7ffcb73aec907ed8059225a558ee0e0bee4343664c9f0df60447d3f2e` · CELEX `02024R1689-20260727` · 版本 `001.001.0`

XML `./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[12]/ARTICLE[1]/PARAG[3]`

> 3.
> 
> Non-compliance with the prohibition of the AI practices referred to in Article 5 shall be subject to administrative fines of up to EUR 35000000 or, if the offender is an undertaking, up to 7 % of its total worldwide annual turnover for the preceding financial year, whichever is higher.

