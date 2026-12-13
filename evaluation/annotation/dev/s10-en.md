# s10-en

What must providers of AI systems that generate synthetic audio, image, video or text ensure about the outputs?

固定于 2026-07-27 整合快照。题内日期为该快照的条文所载日期。

人工审核状态 **Pending**

可选状态 `Pending` · `Approved` · `Needs Revision` · `Requires Adjudication`

审核者与日期由授权人员在完成时填写。

## 原始 Draft 标注

<details><summary>完整原始记录</summary>

```json
{
  "question_id": "s10-en",
  "question_group_id": "s10",
  "upstream_question_id": "s10",
  "question": "What must providers of AI systems that generate synthetic audio, image, video or text ensure about the outputs?",
  "query_language": "en",
  "question_type": "provider_obligation",
  "hop_type": "Single-hop",
  "split": "dev",
  "expected_subqueries": [
    {
      "subquery_id": "q1",
      "purpose": "须使合成输出具有机器可读标记，并可检测为人工生成或操纵。",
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
    "b95e7b284a61b152ebc943a85f884cb2c1d90836ed4320cd6ecc8a972405a7cf"
  ],
  "expected_article_refs": [
    "art_50(2)"
  ],
  "expected_evidence_groups": [
    {
      "group_id": "g1",
      "role": "required",
      "reference": "art_50(2)",
      "alternatives": [
        [
          "b95e7b284a61b152ebc943a85f884cb2c1d90836ed4320cd6ecc8a972405a7cf"
        ]
      ]
    }
  ],
  "expected_claims": [
    {
      "claim_id": "c1",
      "text": "须使合成输出具有机器可读标记，并可检测为人工生成或操纵。",
      "evidence_group_ids": [
        "g1"
      ]
    }
  ],
  "reference_answer": "须使合成输出具有机器可读标记，并可检测为人工生成或操纵。",
  "required_facts": [
    "须使合成输出具有机器可读标记，并可检测为人工生成或操纵。"
  ],
  "answerable": true,
  "refusal_reason": null,
  "source_url": "http://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0001.01/zip",
  "CELEX": "02024R1689-20260727",
  "document_version": "001.001.0",
  "temporal_scope": "固定于 2026-07-27 整合快照。题内日期为该快照的条文所载日期。",
  "verification_status": "Draft",
  "review": null,
  "confusion_notes": "第 50 条第 4 款的部署者披露义务与此处对提供者的技术标记义务不同。",
  "source_evidence": [
    {
      "chunk_id": "b95e7b284a61b152ebc943a85f884cb2c1d90836ed4320cd6ecc8a972405a7cf",
      "article": "50",
      "paragraph": "2",
      "annex": null,
      "point": null,
      "structure_path": "document:1/enacting_terms:1/chapter:IV/article:50/paragraph:2",
      "source_xml_locator": "./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[4]/ARTICLE[1]/PARAG[2]",
      "source_url": "http://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0001.01/zip",
      "celex": "02024R1689-20260727",
      "document_version": "001.001.0",
      "official_excerpt": "2.\n\nProviders of AI systems, including general-purpose AI systems, generating synthetic audio, image, video or text content, shall ensure that the outputs of the AI system are marked in a machine-readable format and detectable as artificially generated or manipulated. Providers shall ensure their technical solutions are effective, interoperable, robust and reliable as far as this is technically feasible, taking into account the specificities and limitations of various types of content, the costs of implementation and the generally acknowledged state of the art, as may be reflected in relevant technical standards. This obligation shall not apply to the extent the AI systems perform an assistive function for standard editing or do not substantially alter the input data provided by the deployer or the semantics thereof, or where authorised by law to detect, prevent, investigate or prosecute criminal offences."
    }
  ],
  "diagnostic_tags": []
}
```

</details>

## AI 1 · Codex

- **问题与可答性**　题面明确问输出要求，可由 Art. 50(2) 回答。合成内容的技术实现要求是补充，例外会改变是否有该义务。
- **研究目标与依赖**　q1 保持单目标，保留同款条件，不增加依赖。
- **必要主张**　c1 的两个并列要求构成同一输出义务。将含通用目的 AI 系统的范围及标准编辑辅助、未实质改变输入或其语义、依法打击犯罪的例外纳入评分。
- **证据组**　g1 含三个法律句子，可同时证明义务及例外。Art. 50(5) 或针对部署者的透明义务均不等价。
- **参考答案**　补充义务例外。技术方案的可行性、稳健性等可选答，原问聚焦输出。

## AI 2 · 独立盲审

- **question**　What must providers of AI systems that generate synthetic audio, image, video or text ensure about the outputs?
- **answerability**　true
- **objectives**　Identify mandatory marking obligations for synthetic content outputs under Article 50(2).
- **dependencies**　None.
- **claims**　Providers must ensure outputs are machine-readable marked and detectable as artificially generated or manipulated. Exceptions apply for assistive editing functions, non-substantial alterations of input data/semantics, or lawful authorization for criminal offence detection/prevention/investigation/prosecution.
- **evidence**　E2 (Article 50(2)) provides the primary obligation and exceptions. E1 (Article 50(5)) is irrelevant to output marking but relevant to information timing.
- **answer**　Providers must ensure outputs are marked in a machine-readable format and detectable as artificially generated or manipulated, provided technical solutions are effective/interoperable/robust/reliable where feasible. Exceptions apply for assistive editing functions, non-substantial alterations of input data/semantics, or lawful authorization for criminal offences.
- **open**　None.
- **decision**　retain

[原始响应与逐题 Prompt SHA-256](independent/s10-en.json)

## 模型分歧

两轮都补例外。AI 2 用 provided 将技术解决方案的可行性要求接到输出标记义务上，容易误读为一般标记义务以技术可行为前提。Art. 50(2) 第二句把技术可行性限定放在技术解决方案的性能要求上，第三句另列义务例外。

## 建议修改内容

<details><summary>候选字段及完整新值</summary>

```json
{
  "expected_subqueries": [
    {
      "subquery_id": "q1",
      "purpose": "核实合成内容输出的机器可读标记、可检测性与例外",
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
  "expected_claims": [
    {
      "claim_id": "c1",
      "text": "生成合成音频、图像、视频或文本的 AI 系统（含通用目的 AI 系统）的提供者须使输出带有机器可读格式的标记，并可检测为人工生成或操纵。",
      "evidence_group_ids": [
        "g1"
      ]
    },
    {
      "claim_id": "c2",
      "text": "在系统用于标准编辑辅助，或未实质改变部署者提供的输入数据或其语义的范围内，该义务不适用。系统依法获准侦查、预防、调查或起诉刑事犯罪时亦不适用。",
      "evidence_group_ids": [
        "g1"
      ]
    }
  ],
  "reference_answer": "生成合成音频、图像、视频或文本的 AI 系统（含通用目的 AI 系统）的提供者须使输出带有机器可读格式的标记，并可检测为人工生成或操纵。 在系统用于标准编辑辅助，或未实质改变部署者提供的输入数据或其语义的范围内，该义务不适用。系统依法获准侦查、预防、调查或起诉刑事犯罪时亦不适用。",
  "required_facts": [
    "生成合成音频、图像、视频或文本的 AI 系统（含通用目的 AI 系统）的提供者须使输出带有机器可读格式的标记，并可检测为人工生成或操纵。",
    "在系统用于标准编辑辅助，或未实质改变部署者提供的输入数据或其语义的范围内，该义务不适用。系统依法获准侦查、预防、调查或起诉刑事犯罪时亦不适用。"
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

## 官方英文原文

[EUR-Lex 冻结版本](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/eng)

E 编号对应独立模型输入。各节保留冻结 Chunk 坐标，证据充分性由人工逐组确认。

**E1**

#### document:1/enacting_terms:1/chapter:IV/article:50/paragraph:5

Chunk ID `27da388c58f98d11e0c778f4128dac5851abe47ab4b6715f48405111ffa9a4e8` · CELEX `02024R1689-20260727` · 版本 `001.001.0`

XML `./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[4]/ARTICLE[1]/PARAG[5]`

> 5.
> 
> The information referred to in paragraphs 1 to 4 shall be provided to the natural persons concerned in a clear and distinguishable manner at the latest at the time of the first interaction or exposure. The information shall conform to the applicable accessibility requirements.


**E2**

#### document:1/enacting_terms:1/chapter:IV/article:50/paragraph:2

Chunk ID `b95e7b284a61b152ebc943a85f884cb2c1d90836ed4320cd6ecc8a972405a7cf` · CELEX `02024R1689-20260727` · 版本 `001.001.0`

XML `./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[4]/ARTICLE[1]/PARAG[2]`

> 2.
> 
> Providers of AI systems, including general-purpose AI systems, generating synthetic audio, image, video or text content, shall ensure that the outputs of the AI system are marked in a machine-readable format and detectable as artificially generated or manipulated. Providers shall ensure their technical solutions are effective, interoperable, robust and reliable as far as this is technically feasible, taking into account the specificities and limitations of various types of content, the costs of implementation and the generally acknowledged state of the art, as may be reflected in relevant technical standards. This obligation shall not apply to the extent the AI systems perform an assistive function for standard editing or do not substantially alter the input data provided by the deployer or the semantics thereof, or where authorised by law to detect, prevent, investigate or prosecute criminal offences.

