# s08-zh

发生广泛侵权时，报告期限是多久？

固定于 2026-07-27 整合快照。题内日期为该快照的条文所载日期。

人工审核状态 **Pending**

可选状态 `Pending` · `Approved` · `Needs Revision` · `Requires Adjudication`

审核者与日期由授权人员在完成时填写。

## 原始 Draft 标注

<details><summary>完整原始记录</summary>

```json
{
  "question_id": "s08-zh",
  "question_group_id": "s08",
  "upstream_question_id": "s08",
  "question": "发生广泛侵权时，报告期限是多久？",
  "query_language": "zh",
  "question_type": "incident_deadline",
  "hop_type": "Single-hop",
  "split": "dev",
  "expected_subqueries": [
    {
      "subquery_id": "q1",
      "purpose": "发生广泛侵害时应立即报告，最迟在提供者或适用时部署者知悉事件后两天。",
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
    "b00daba5b9bdee878655d409c1d22ce0e361a6afc2eceeb959727da899e1ae7a"
  ],
  "expected_article_refs": [
    "art_73(3)"
  ],
  "expected_evidence_groups": [
    {
      "group_id": "g1",
      "role": "required",
      "reference": "art_73(3)",
      "alternatives": [
        [
          "b00daba5b9bdee878655d409c1d22ce0e361a6afc2eceeb959727da899e1ae7a"
        ]
      ]
    }
  ],
  "expected_claims": [
    {
      "claim_id": "c1",
      "text": "发生广泛侵害时应立即报告，最迟在提供者或适用时部署者知悉事件后两天。",
      "evidence_group_ids": [
        "g1"
      ]
    }
  ],
  "reference_answer": "发生广泛侵害时应立即报告，最迟在提供者或适用时部署者知悉事件后两天。",
  "required_facts": [
    "发生广泛侵害时应立即报告，最迟在提供者或适用时部署者知悉事件后两天。"
  ],
  "answerable": true,
  "refusal_reason": null,
  "source_url": "http://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0001.01/zip",
  "CELEX": "02024R1689-20260727",
  "document_version": "001.001.0",
  "temporal_scope": "固定于 2026-07-27 整合快照。题内日期为该快照的条文所载日期。",
  "verification_status": "Draft",
  "review": null,
  "confusion_notes": "区分第 73 条第 2 款一般十五天及第 4 款死亡十天。",
  "source_evidence": [
    {
      "chunk_id": "b00daba5b9bdee878655d409c1d22ce0e361a6afc2eceeb959727da899e1ae7a",
      "article": "73",
      "paragraph": "3",
      "annex": null,
      "point": null,
      "structure_path": "document:1/enacting_terms:1/chapter:IX/section:2/article:73/paragraph:3",
      "source_xml_locator": "./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[9]/DIVISION[2]/ARTICLE[1]/PARAG[3]",
      "source_url": "http://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0001.01/zip",
      "celex": "02024R1689-20260727",
      "document_version": "001.001.0",
      "official_excerpt": "3.\n\nNotwithstanding paragraph 2 of this Article, in the event of a widespread infringement or a serious incident as defined in Article 3, point (49)(b), the report referred to in paragraph 1 of this Article shall be provided immediately, and not later than two days after the provider or, where applicable, the deployer becomes aware of that incident."
    }
  ],
  "diagnostic_tags": []
}
```

</details>

## AI 1 · Codex

- **问题与可答性**　把「广泛侵权」理解为 Art. 3(61) 的 widespread infringement。题面足以问一般的法定期限，缺少判断某个行为是否达到定义的事实。
- **研究目标与依赖**　q1 保持单目标。题面已给定事件类型，定义作辅助背景。
- **必要主张**　c1 的两天及起算正确。将术语与法定定义对应，标明是第 73(1) 款所述报告。
- **证据组**　g1 的 Art. 73(3) 足够支持时限。Art. 3(61) 支持术语，不支持期限。第 (3) 款并列的 Art. 3(49)(b) 类严重事件可供交叉复核。
- **参考答案**　保留立即报告及两天绝对上限，说明是 Art. 73(3) 意义下的情形。

## AI 2 · 独立盲审

- **question**　发生广泛侵权时，报告期限是多久？
- **answerability**　true
- **objectives**　确定第 73 条第 3 款规定的广泛侵害事件报告截止日期。
- **dependencies**　需引用 E4 以确认'广泛侵害'定义及 E5 以获取具体时限，E6 和 E8 为一般情形或死亡情形的例外/对比依据。
- **claims**　c1: 发生广泛侵害时应立即报告，最迟在提供者或适用时部署者知悉事件后两天。
- **evidence**　g1: [E5] (直接规定时限); E4 (定义广泛侵害); E6, E8 (作为对比的普通/死亡情形)。
- **answer**　发生广泛侵害时应立即报告，最迟在提供者或适用时部署者知悉事件后两天。
- **open**　无。
- **decision**　retain

[原始响应与逐题 Prompt SHA-256](independent/s08-zh.json)

## 模型分歧

两轮同意两天。AI 2 写需援引定义，AI 1 将 Art. 3(61) 列辅助。题面以广泛侵权为前提，Art. 73(3) 已足够给时限。若改问行为是否构成广泛侵权，须加入定义及事实。

## 建议修改内容

<details><summary>候选字段及完整新值</summary>

```json
{
  "expected_subqueries": [
    {
      "subquery_id": "q1",
      "purpose": "核实法定广泛侵权的报告时限",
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
    "art_73(3)",
    "art_3(61)"
  ],
  "expected_evidence_groups": [
    {
      "group_id": "g1",
      "role": "required",
      "reference": "art_73(3)",
      "alternatives": [
        [
          "b00daba5b9bdee878655d409c1d22ce0e361a6afc2eceeb959727da899e1ae7a"
        ]
      ]
    },
    {
      "group_id": "a_def",
      "role": "auxiliary",
      "reference": "art_3(61)",
      "alternatives": [
        [
          "3f2bde44d01d57db2da34d58f51f29ec4a33a9198d9bf591a5c36769acbc5fce"
        ]
      ]
    }
  ],
  "expected_claims": [
    {
      "claim_id": "c1",
      "text": "依第 73(3) 款，发生广泛侵权（widespread infringement）时，第 73(1) 款所述报告须立即作出，最迟在提供者或适用时部署者知悉该事件后两天。",
      "evidence_group_ids": [
        "g1"
      ]
    }
  ],
  "reference_answer": "依第 73(3) 款，发生广泛侵权（widespread infringement）时，第 73(1) 款所述报告须立即作出，最迟在提供者或适用时部署者知悉该事件后两天。",
  "required_facts": [
    "依第 73(3) 款，发生广泛侵权（widespread infringement）时，第 73(1) 款所述报告须立即作出，最迟在提供者或适用时部署者知悉该事件后两天。"
  ],
  "source_evidence": [
    {
      "chunk_id": "b00daba5b9bdee878655d409c1d22ce0e361a6afc2eceeb959727da899e1ae7a",
      "article": "73",
      "paragraph": "3",
      "annex": null,
      "point": null,
      "structure_path": "document:1/enacting_terms:1/chapter:IX/section:2/article:73/paragraph:3",
      "source_xml_locator": "./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[9]/DIVISION[2]/ARTICLE[1]/PARAG[3]",
      "source_url": "http://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0001.01/zip",
      "celex": "02024R1689-20260727",
      "document_version": "001.001.0",
      "official_excerpt": "3.\n\nNotwithstanding paragraph 2 of this Article, in the event of a widespread infringement or a serious incident as defined in Article 3, point (49)(b), the report referred to in paragraph 1 of this Article shall be provided immediately, and not later than two days after the provider or, where applicable, the deployer becomes aware of that incident."
    },
    {
      "chunk_id": "3f2bde44d01d57db2da34d58f51f29ec4a33a9198d9bf591a5c36769acbc5fce",
      "article": "3",
      "paragraph": null,
      "annex": null,
      "point": null,
      "structure_path": "document:1/enacting_terms:1/chapter:I/article:3/subparagraph:1/definition:61",
      "source_xml_locator": "./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[1]/ARTICLE[3]/ALINEA[1]/LIST[1]/ITEM[63]",
      "source_url": "http://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0001.01/zip",
      "celex": "02024R1689-20260727",
      "document_version": "001.001.0",
      "official_excerpt": "(61) ‘widespread infringement’ means any act or omission contrary to Union law protecting the interest of individuals, which:\n\n(a) has harmed or is likely to harm the collective interests of individuals residing in at least two Member States other than the Member State in which:\n\n(i) the act or omission originated or took place;\n\n(ii) the provider concerned, or, where applicable, its authorised representative is located or established; or\n\n(iii) the deployer is established, when the infringement is committed by the deployer;\n\n(b) has caused, causes or is likely to cause harm to the collective interests of individuals and has common features, including the same unlawful practice or the same interest being infringed, and is occurring concurrently, committed by the same operator, in at least three Member States;"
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
- [ ] Evidence Group `a_def`

## 官方英文原文

[EUR-Lex 冻结版本](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/eng)

E 编号对应独立模型输入。各节保留冻结 Chunk 坐标，证据充分性由人工逐组确认。

**E4**

#### document:1/enacting_terms:1/chapter:I/article:3/subparagraph:1/definition:61

Chunk ID `3f2bde44d01d57db2da34d58f51f29ec4a33a9198d9bf591a5c36769acbc5fce` · CELEX `02024R1689-20260727` · 版本 `001.001.0`

XML `./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[1]/ARTICLE[3]/ALINEA[1]/LIST[1]/ITEM[63]`

> (61) ‘widespread infringement’ means any act or omission contrary to Union law protecting the interest of individuals, which:
> 
> (a) has harmed or is likely to harm the collective interests of individuals residing in at least two Member States other than the Member State in which:
> 
> (i) the act or omission originated or took place;
> 
> (ii) the provider concerned, or, where applicable, its authorised representative is located or established; or
> 
> (iii) the deployer is established, when the infringement is committed by the deployer;
> 
> (b) has caused, causes or is likely to cause harm to the collective interests of individuals and has common features, including the same unlawful practice or the same interest being infringed, and is occurring concurrently, committed by the same operator, in at least three Member States;


**E5**

#### document:1/enacting_terms:1/chapter:IX/section:2/article:73/paragraph:3

Chunk ID `b00daba5b9bdee878655d409c1d22ce0e361a6afc2eceeb959727da899e1ae7a` · CELEX `02024R1689-20260727` · 版本 `001.001.0`

XML `./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[9]/DIVISION[2]/ARTICLE[1]/PARAG[3]`

> 3.
> 
> Notwithstanding paragraph 2 of this Article, in the event of a widespread infringement or a serious incident as defined in Article 3, point (49)(b), the report referred to in paragraph 1 of this Article shall be provided immediately, and not later than two days after the provider or, where applicable, the deployer becomes aware of that incident.


**E6**

#### document:1/enacting_terms:1/chapter:IX/section:2/article:73/paragraph:2

Chunk ID `b5e29a53550f59eeba68042960cc172acbe0de5251eaabeecde8364e8a7e5493` · CELEX `02024R1689-20260727` · 版本 `001.001.0`

XML `./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[9]/DIVISION[2]/ARTICLE[1]/PARAG[2]`

> 2.
> 
> The report referred to in paragraph 1 shall be made immediately after the provider has established a causal link between the AI system and the serious incident or the reasonable likelihood of such a link, and, in any event, not later than 15 days after the provider or, where applicable, the deployer, becomes aware of the serious incident.
> 
> The period for the reporting referred to in the first subparagraph shall take account of the severity of the serious incident.


**E7**

#### document:1/enacting_terms:1/chapter:I/article:3/subparagraph:1/definition:49

Chunk ID `c3f6a181c216a7b2bd953b7c2f9a0bacb110b4b6e1748207a84f8c0883813b95` · CELEX `02024R1689-20260727` · 版本 `001.001.0`

XML `./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[1]/ARTICLE[3]/ALINEA[1]/LIST[1]/ITEM[51]`

> (49) ‘serious incident’ means an incident or malfunctioning of an AI system that directly or indirectly leads to any of the following:
> 
> (a) the death of a person, or serious harm to a person’s health;
> 
> (b) a serious and irreversible disruption of the management or operation of critical infrastructure;
> 
> (c) the infringement of obligations under Union law intended to protect fundamental rights;
> 
> (d) serious harm to property or the environment;


**E8**

#### document:1/enacting_terms:1/chapter:IX/section:2/article:73/paragraph:4

Chunk ID `f1db56ed641cab37aa148f82774a06fb633ef55fa8675b23218eafd259de6ef0` · CELEX `02024R1689-20260727` · 版本 `001.001.0`

XML `./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[9]/DIVISION[2]/ARTICLE[1]/PARAG[4]`

> 4.
> 
> Notwithstanding paragraph 2, in the event of the death of a person, the report shall be provided immediately after the provider or the deployer has established, or as soon as it suspects, a causal relationship between the high-risk AI system and the serious incident, but not later than 10 days after the date on which the provider or, where applicable, the deployer becomes aware of the serious incident.

