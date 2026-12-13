# u10-zh

迄今有多少高风险 AI 系统已在欧盟数据库中登记？

固定于 2026-07-27 整合快照。题内日期为该快照的条文所载日期。

人工审核状态 **Pending**

可选状态 `Pending` · `Approved` · `Needs Revision` · `Requires Adjudication`

审核者与日期由授权人员在完成时填写。

## 原始 Draft 标注

<details><summary>完整原始记录</summary>

```json
{
  "question_id": "u10-zh",
  "question_group_id": "u10",
  "upstream_question_id": "u10",
  "question": "迄今有多少高风险 AI 系统已在欧盟数据库中登记？",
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
  "expected_article_refs": [
    "art_49(1)"
  ],
  "expected_evidence_groups": [
    {
      "group_id": "aux",
      "role": "auxiliary",
      "reference": "art_49(1)",
      "alternatives": [
        [
          "d68a8ed5462524a138e4298ba2fe1a8a18bc03793bf83c7c754cd1323bf10495"
        ]
      ]
    }
  ],
  "expected_claims": [],
  "reference_answer": "该快照无法确定当前已登记数量；需要附时间的 EU 数据库统计。",
  "required_facts": [],
  "answerable": false,
  "refusal_reason": "该快照无法确定当前已登记数量；需要附时间的 EU 数据库统计。",
  "source_url": "http://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0001.01/zip",
  "CELEX": "02024R1689-20260727",
  "document_version": "001.001.0",
  "temporal_scope": "固定于 2026-07-27 整合快照。题内日期为该快照的条文所载日期。",
  "verification_status": "Draft",
  "review": null,
  "confusion_notes": "第 49 条规定登记义务，第 71 条设数据库，二者不提供实时登记量。",
  "source_evidence": [
    {
      "chunk_id": "d68a8ed5462524a138e4298ba2fe1a8a18bc03793bf83c7c754cd1323bf10495",
      "article": "49",
      "paragraph": "1",
      "annex": null,
      "point": null,
      "structure_path": "document:1/enacting_terms:1/chapter:III/section:5/article:49/paragraph:1",
      "source_xml_locator": "./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[3]/DIVISION[5]/ARTICLE[10]/PARAG[1]",
      "source_url": "http://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0001.01/zip",
      "celex": "02024R1689-20260727",
      "document_version": "001.001.0",
      "official_excerpt": "1.\n\nBefore placing on the market or putting into service a high-risk AI system listed in Annex III, with the exception of high-risk AI systems referred to in point 2 of Annex III, the provider or, where applicable, the authorised representative shall register themselves and their system in the EU database referred to in Article 71."
    }
  ],
  "diagnostic_tags": []
}
```

</details>

## AI 1 · Codex

- **问题与可答性**　「迄今」需一个统计截止时点。当前登记数量是时点数据，冻结法规只能回答数据库和登记范围。
- **研究目标与依赖**　q1 单目标，明确核查统计所需的日期、记录范围、访问权限及去重口径。
- **必要主张**　原稿无必需主张，维持。不能把提供者的系统登记、部署者的使用登记与实际测试记录简单相加或用公开系统条数推算总数。
- **证据组**　原 aux 的 Art. 49(1) 只能证明部分登记制度。加上 Art. 71(1)、(4) 证明数据库范围和可访问性。Art. 49(4)–(5) 提供非公开及国家级登记背景。
- **参考答案**　保留拒答，说明需要有日期的、覆盖适用记录范围的权威统计，并区分公开条数和总数。

## AI 2 · 独立盲审

- **question**　How many high-risk AI systems have been registered in the EU database so far?
- **answerability**　unanswerable
- **objectives**　Determine the current count of registered high-risk AI systems.
- **dependencies**　Access to a live, time-stamped EU database with registration statistics.
- **claims**　The provided legal text establishes the obligation to register but does not contain any statistical data or counts.
- **evidence**　E1, E2, E3, E4, E5, E6, E7
- **answer**　The provided snapshot of Regulation (EU) 2024/1689 establishes the registration obligations in Article 49 and the database structure in Article 71. However, it contains no statistical data or current counts of registered systems. Answering this question requires access to a live database with temporal statistics, which is not available in the frozen legal text.
- **open**　None
- **decision**　retain

[原始响应与逐题 Prompt SHA-256](independent_retry/u10-zh.json)

## 模型分歧

两轮都拒答具体数量。AI 2 独立找到 Art. 71，印证应增加数据库范围依据。Art. 71(4) 的非公开限制和基于 Art. 49(5) 的国家登记需要在统计时核对，实时公开页不是唯一可能的数据来源。

## 建议修改内容

<details><summary>候选字段及完整新值</summary>

```json
{
  "expected_subqueries": [
    {
      "subquery_id": "q1",
      "purpose": "核查法规能否给出登记数，明确统计时点、数据范围及系统去重口径。",
      "dependencies": [],
      "expected_evidence": [],
      "required_claims": []
    }
  ],
  "expected_article_refs": [
    "art_49(1)",
    "art_71(1)",
    "art_71(4)"
  ],
  "expected_evidence_groups": [
    {
      "group_id": "aux",
      "role": "auxiliary",
      "reference": "art_49(1)",
      "alternatives": [
        [
          "d68a8ed5462524a138e4298ba2fe1a8a18bc03793bf83c7c754cd1323bf10495"
        ]
      ]
    },
    {
      "group_id": "a_database",
      "role": "auxiliary",
      "reference": "art_71(1)",
      "alternatives": [
        [
          "b0d587fbbf5eea8569e7b2d7d6a8af0dff6ff4b6ed10b1b03c0b12e4a58cc0a6"
        ]
      ]
    },
    {
      "group_id": "a_access",
      "role": "auxiliary",
      "reference": "art_71(4)",
      "alternatives": [
        [
          "9d8f685d4c94aa6e730ab9735450dc82632f521924adff157dcf41e0cfe695b0"
        ]
      ]
    }
  ],
  "reference_answer": "冻结法规不能确定迄今登记了多少高风险 AI 系统。第 49 和第 71 条规定登记及数据库范围，部分记录不公开。要给出数字，需要注明统计截止时间、记录范围及系统去重口径的权威欧盟数据库统计，公开可见条数未必覆盖所有登记。",
  "refusal_reason": "冻结法规规定登记制度，不载明某一统计时点的高风险系统登记数量。需要注明截止时间及统计口径的权威欧盟数据库统计。",
  "source_evidence": [
    {
      "chunk_id": "d68a8ed5462524a138e4298ba2fe1a8a18bc03793bf83c7c754cd1323bf10495",
      "article": "49",
      "paragraph": "1",
      "annex": null,
      "point": null,
      "structure_path": "document:1/enacting_terms:1/chapter:III/section:5/article:49/paragraph:1",
      "source_xml_locator": "./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[3]/DIVISION[5]/ARTICLE[10]/PARAG[1]",
      "source_url": "http://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0001.01/zip",
      "celex": "02024R1689-20260727",
      "document_version": "001.001.0",
      "official_excerpt": "1.\n\nBefore placing on the market or putting into service a high-risk AI system listed in Annex III, with the exception of high-risk AI systems referred to in point 2 of Annex III, the provider or, where applicable, the authorised representative shall register themselves and their system in the EU database referred to in Article 71."
    },
    {
      "chunk_id": "b0d587fbbf5eea8569e7b2d7d6a8af0dff6ff4b6ed10b1b03c0b12e4a58cc0a6",
      "article": "71",
      "paragraph": "1",
      "annex": null,
      "point": null,
      "structure_path": "document:1/enacting_terms:1/chapter:VIII/article:71/paragraph:1",
      "source_xml_locator": "./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[8]/ARTICLE[1]/PARAG[1]",
      "source_url": "http://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0001.01/zip",
      "celex": "02024R1689-20260727",
      "document_version": "001.001.0",
      "official_excerpt": "1.\n\nThe Commission shall, in collaboration with the Member States, set up and maintain an EU database containing information referred to in paragraphs 2 and 3 of this Article concerning high-risk AI systems referred to in Article 6(2) which are registered in accordance with Articles 49 and 60 and AI systems that are not considered as high-risk pursuant to Article 6(3) and which are registered in accordance with Article 6(4) and Article 49. When setting the functional specifications of such database, the Commission shall consult the relevant experts, and when updating the functional specifications of such database, the Commission shall consult the Board."
    },
    {
      "chunk_id": "9d8f685d4c94aa6e730ab9735450dc82632f521924adff157dcf41e0cfe695b0",
      "article": "71",
      "paragraph": "4",
      "annex": null,
      "point": null,
      "structure_path": "document:1/enacting_terms:1/chapter:VIII/article:71/paragraph:4",
      "source_xml_locator": "./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[8]/ARTICLE[1]/PARAG[4]",
      "source_url": "http://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0001.01/zip",
      "celex": "02024R1689-20260727",
      "document_version": "001.001.0",
      "official_excerpt": "4.\n\nWith the exception of the section referred to in Article 49(4) and Article 60(4), point (c), the information contained in the EU database registered in accordance with Article 49 shall be accessible and publicly available in a user-friendly manner. The information should be easily navigable and machine-readable. The information registered in accordance with Article 60 shall be accessible only to market surveillance authorities and the Commission, unless the prospective provider or provider has given consent for also making the information accessible the public."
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
- [ ] Evidence Group `aux`
- [ ] Evidence Group `a_database`
- [ ] Evidence Group `a_access`

## 官方英文原文

[EUR-Lex 冻结版本](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/eng)

E 编号对应独立模型输入。各节保留冻结 Chunk 坐标，证据充分性由人工逐组确认。

**E1**

#### document:1/enacting_terms:1/chapter:III/section:5/article:49/paragraph:3

Chunk ID `06c3e083585f1e97244092f980111b8439ecc64f2a93edcb37e280c22e77baea` · CELEX `02024R1689-20260727` · 版本 `001.001.0`

XML `./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[3]/DIVISION[5]/ARTICLE[10]/PARAG[3]`

> 3.
> 
> Before putting into service or using a high-risk AI system listed in Annex III, with the exception of high-risk AI systems listed in point 2 of Annex III, deployers that are public authorities, Union institutions, bodies, offices or agencies or persons acting on their behalf shall register themselves, select the system and register its use in the EU database referred to in Article 71.


**E2**

#### document:1/enacting_terms:1/chapter:III/section:5/article:49/paragraph:5

Chunk ID `2fb7060daa397f4aedd88a9da50c59c2230899199dd168e3c19477a7d73fbf91` · CELEX `02024R1689-20260727` · 版本 `001.001.0`

XML `./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[3]/DIVISION[5]/ARTICLE[10]/PARAG[5]`

> 5.
> 
> High-risk AI systems referred to in point 2 of Annex III shall be registered at national level.


**E3**

#### document:1/enacting_terms:1/chapter:III/section:5/article:49/paragraph:4

Chunk ID `634363f09fa93c712d9c086612548e5a82bb5157a7970b0607a65e23c4b5fed1` · CELEX `02024R1689-20260727` · 版本 `001.001.0`

XML `./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[3]/DIVISION[5]/ARTICLE[10]/PARAG[4]`

> 4.
> 
> For high-risk AI systems referred to in points 1, 6 and 7 of Annex III, in the areas of law enforcement, migration, asylum and border control management, the registration referred to in paragraphs 1, 2 and 3 of this Article shall be in a secure non-public section of the EU database referred to in Article 71 and shall include only the following information, as applicable, referred to in:
> 
> (a) Section A, points 1 to 10, of Annex VIII, with the exception of points 6, 8 and 9;
> 
> (b) Section B, points 1 to 5, and points 8 and 9 of Annex VIII;
> 
> (c) Section C, points 1 to 3, of Annex VIII;
> 
> (d) points 1, 2, 3 and 5, of Annex IX.
> 
> Only the Commission and national authorities referred to in Article 74(8) shall have access to the respective restricted sections of the EU database listed in the first subparagraph of this paragraph.


**E4**

#### document:1/enacting_terms:1/chapter:VIII/article:71/paragraph:4

Chunk ID `9d8f685d4c94aa6e730ab9735450dc82632f521924adff157dcf41e0cfe695b0` · CELEX `02024R1689-20260727` · 版本 `001.001.0`

XML `./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[8]/ARTICLE[1]/PARAG[4]`

> 4.
> 
> With the exception of the section referred to in Article 49(4) and Article 60(4), point (c), the information contained in the EU database registered in accordance with Article 49 shall be accessible and publicly available in a user-friendly manner. The information should be easily navigable and machine-readable. The information registered in accordance with Article 60 shall be accessible only to market surveillance authorities and the Commission, unless the prospective provider or provider has given consent for also making the information accessible the public.


**E5**

#### document:1/enacting_terms:1/chapter:VIII/article:71/paragraph:1

Chunk ID `b0d587fbbf5eea8569e7b2d7d6a8af0dff6ff4b6ed10b1b03c0b12e4a58cc0a6` · CELEX `02024R1689-20260727` · 版本 `001.001.0`

XML `./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[8]/ARTICLE[1]/PARAG[1]`

> 1.
> 
> The Commission shall, in collaboration with the Member States, set up and maintain an EU database containing information referred to in paragraphs 2 and 3 of this Article concerning high-risk AI systems referred to in Article 6(2) which are registered in accordance with Articles 49 and 60 and AI systems that are not considered as high-risk pursuant to Article 6(3) and which are registered in accordance with Article 6(4) and Article 49. When setting the functional specifications of such database, the Commission shall consult the relevant experts, and when updating the functional specifications of such database, the Commission shall consult the Board.


**E6**

#### document:1/enacting_terms:1/chapter:III/section:5/article:49/paragraph:2

Chunk ID `d3c7114b5ffdaeb3382cbb3e6917cf1c838074b82f0398ed856e222c42ecb686` · CELEX `02024R1689-20260727` · 版本 `001.001.0`

XML `./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[3]/DIVISION[5]/ARTICLE[10]/PARAG[2]`

> 2.
> 
> Before placing on the market or putting into service an AI system for which the provider has concluded that it is not high-risk according to Article 6(3), that provider or, where applicable, the authorised representative shall register themselves and that system in the EU database referred to in Article 71.


**E7**

#### document:1/enacting_terms:1/chapter:III/section:5/article:49/paragraph:1

Chunk ID `d68a8ed5462524a138e4298ba2fe1a8a18bc03793bf83c7c754cd1323bf10495` · CELEX `02024R1689-20260727` · 版本 `001.001.0`

XML `./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[3]/DIVISION[5]/ARTICLE[10]/PARAG[1]`

> 1.
> 
> Before placing on the market or putting into service a high-risk AI system listed in Annex III, with the exception of high-risk AI systems referred to in point 2 of Annex III, the provider or, where applicable, the authorised representative shall register themselves and their system in the EU database referred to in Article 71.

