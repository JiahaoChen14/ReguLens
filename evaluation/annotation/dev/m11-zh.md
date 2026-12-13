# m11-zh

聊天机器人提供者必须向用户披露什么？未履行义务时适用什么罚款？

固定于 2026-07-27 整合快照。题内日期为该快照的条文所载日期。

人工审核状态 **Pending**

可选状态 `Pending` · `Approved` · `Needs Revision` · `Requires Adjudication`

审核者与日期由授权人员在完成时填写。

## 原始 Draft 标注

<details><summary>完整原始记录</summary>

```json
{
  "question_id": "m11-zh",
  "question_group_id": "m11",
  "upstream_question_id": "m11",
  "question": "聊天机器人提供者必须向用户披露什么？未履行义务时适用什么罚款？",
  "query_language": "zh",
  "question_type": "linked_obligations",
  "hop_type": "Multi-hop",
  "split": "dev",
  "expected_subqueries": [
    {
      "subquery_id": "q1",
      "purpose": "提供者应确保直接交互的自然人得知其正在与 AI 交互，若在使用情境中对合理知情、留意且审慎者显而易见则例外。法定打击犯罪用途另有带保障措施的例外，供公众举报的系统除外。",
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
      "purpose": "违反第 50 条透明义务适用第 99 条第 4 款 (g) 项的一般罚款档次，上限 1500 万欧元，若违法者是企业则以该金额和上一财年全球总营业额 3% 的较高者为准。",
      "dependencies": [
        "q1"
      ],
      "expected_evidence": [
        "g2"
      ],
      "required_claims": [
        "c2"
      ]
    }
  ],
  "expected_dependencies": [
    [
      "q1",
      "q2"
    ]
  ],
  "expected_chunk_ids": [
    "cf53d71ddde2467f9fb58c6d85d6d9a70ac2bc3bbef92904402fd4c34246adc5",
    "056901fdbe0dd5d9728efc7db65a2699a1428e27e8c4ad3e96fa862bb36c7667"
  ],
  "expected_article_refs": [
    "art_50(1)",
    "art_99(4)(g)"
  ],
  "expected_evidence_groups": [
    {
      "group_id": "g1",
      "role": "required",
      "reference": "art_50(1)",
      "alternatives": [
        [
          "cf53d71ddde2467f9fb58c6d85d6d9a70ac2bc3bbef92904402fd4c34246adc5"
        ]
      ]
    },
    {
      "group_id": "g2",
      "role": "required",
      "reference": "art_99(4)(g)",
      "alternatives": [
        [
          "056901fdbe0dd5d9728efc7db65a2699a1428e27e8c4ad3e96fa862bb36c7667"
        ]
      ]
    }
  ],
  "expected_claims": [
    {
      "claim_id": "c1",
      "text": "提供者应确保直接交互的自然人得知其正在与 AI 交互，若在使用情境中对合理知情、留意且审慎者显而易见则例外。法定打击犯罪用途另有带保障措施的例外，供公众举报的系统除外。",
      "evidence_group_ids": [
        "g1"
      ]
    },
    {
      "claim_id": "c2",
      "text": "违反第 50 条透明义务适用第 99 条第 4 款 (g) 项的一般罚款档次，上限 1500 万欧元，若违法者是企业则以该金额和上一财年全球总营业额 3% 的较高者为准。",
      "evidence_group_ids": [
        "g2"
      ]
    }
  ],
  "reference_answer": "提供者应确保直接交互的自然人得知其正在与 AI 交互，若在使用情境中对合理知情、留意且审慎者显而易见则例外。法定打击犯罪用途另有带保障措施的例外，供公众举报的系统除外。 违反第 50 条透明义务适用第 99 条第 4 款 (g) 项的一般罚款档次，上限 1500 万欧元，若违法者是企业则以该金额和上一财年全球总营业额 3% 的较高者为准。",
  "required_facts": [
    "提供者应确保直接交互的自然人得知其正在与 AI 交互，若在使用情境中对合理知情、留意且审慎者显而易见则例外。法定打击犯罪用途另有带保障措施的例外，供公众举报的系统除外。",
    "违反第 50 条透明义务适用第 99 条第 4 款 (g) 项的一般罚款档次，上限 1500 万欧元，若违法者是企业则以该金额和上一财年全球总营业额 3% 的较高者为准。"
  ],
  "answerable": true,
  "refusal_reason": null,
  "source_url": "http://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0001.01/zip",
  "CELEX": "02024R1689-20260727",
  "document_version": "001.001.0",
  "temporal_scope": "固定于 2026-07-27 整合快照。题内日期为该快照的条文所载日期。",
  "verification_status": "Draft",
  "review": null,
  "confusion_notes": "区分提供者交互告知和部署者深度伪造披露。第 99 条第 6 款另为中小企业规定较低上限。",
  "source_evidence": [
    {
      "chunk_id": "cf53d71ddde2467f9fb58c6d85d6d9a70ac2bc3bbef92904402fd4c34246adc5",
      "article": "50",
      "paragraph": "1",
      "annex": null,
      "point": null,
      "structure_path": "document:1/enacting_terms:1/chapter:IV/article:50/paragraph:1",
      "source_xml_locator": "./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[4]/ARTICLE[1]/PARAG[1]",
      "source_url": "http://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0001.01/zip",
      "celex": "02024R1689-20260727",
      "document_version": "001.001.0",
      "official_excerpt": "1.\n\nProviders shall ensure that AI systems intended to interact directly with natural persons are designed and developed in such a way that the natural persons concerned are informed that they are interacting with an AI system, unless this is obvious from the point of view of a natural person who is reasonably well-informed, observant and circumspect, taking into account the circumstances and the context of use. This obligation shall not apply to AI systems authorised by law to detect, prevent, investigate or prosecute criminal offences, subject to appropriate safeguards for the rights and freedoms of third parties, unless those systems are available for the public to report a criminal offence."
    },
    {
      "chunk_id": "056901fdbe0dd5d9728efc7db65a2699a1428e27e8c4ad3e96fa862bb36c7667",
      "article": "99",
      "paragraph": "4",
      "annex": null,
      "point": null,
      "structure_path": "document:1/enacting_terms:1/chapter:XII/article:99/paragraph:4",
      "source_xml_locator": "./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[12]/ARTICLE[1]/PARAG[4]",
      "source_url": "http://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0001.01/zip",
      "celex": "02024R1689-20260727",
      "document_version": "001.001.0",
      "official_excerpt": "4.\n\nNon-compliance with any of the following provisions related to operators or notified bodies, other than those laid down in Articles 5, shall be subject to administrative fines of up to EUR 15000000 or, if the offender is an undertaking, up to 3 % of its total worldwide annual turnover for the preceding financial year, whichever is higher:\n\n(a) obligations of providers pursuant to Article 16;\n\n(b) obligations of authorised representatives pursuant to Article 22;\n\n(c) obligations of importers pursuant to Article 23;\n\n(d) obligations of distributors pursuant to Article 24;\n\n(da) obligations of providers and operators pursuant to Article 25(2) and (4);\n\n(e) obligations of deployers pursuant to Article 26;\n\n(f) requirements and obligations of notified bodies pursuant to Article 31, Article 33(1), (3) and (4) or Article 34;\n\n(g) transparency obligations for providers and deployers pursuant to Article 50."
    }
  ],
  "diagnostic_tags": [
    "corrective",
    "incomplete_evidence"
  ]
}
```

</details>

## AI 1 · Codex

- **问题与可答性**　两轨都问直接互动披露和未履行时罚款。法条可答义务及罚款上限，实际个案金额需要违法者类别、营业额及个案情节。
- **研究目标与依赖**　保留披露 q1 → 罚则 q2，因为须先确定适用 Art. 50 的义务及违反，才能把相应档次应用于题设。
- **必要主张**　c1 保留直接互动及双层例外，另列第 50(5) 款的首交互和可访问要求。c2 补足中小企业例外并将一般上限与 SME 上限分别评分。
- **证据组**　g1 对应 Art. 50(1)。g2 的同一 Chunk 同时含 Art. 99(4) 主句与 (g) 项。另用独立必需组覆盖 Art. 50(5)、Art. 99(6)。Art. 99(7) 总起句仅辅助支持个案情节。
- **参考答案**　按一般企业、中小企业分别交代上限。第 99(7) 款提供实际裁量背景。Art. 113 的适用时点另核对，不把罚则先适用等同于义务先适用。

## AI 2 · 独立盲审

- **question**　Chatbot providers must disclose what to users? What fines apply if obligations are not met?
- **answerability**　true
- **objectives**　Identify transparency disclosure requirements for AI interacting with humans and the specific administrative fine regime for non-compliance.
- **dependencies**　None required; facts are self-contained in the provided text.
- **claims**　c1: Providers must inform users of AI interaction unless obvious to a reasonable person, with exceptions for law-authorized criminal detection systems (with safeguards) and public reporting systems. c2: Non-compliance triggers fines up to EUR 15M or 3% of global turnover (whichever is higher).
- **evidence**　E8 supports claim c1 (Article 50(1)). E1 supports claim c2 (Article 99(4)(g)). E7 provides context on SME reductions but does not alter the base obligation or maximums defined in the question's scope.
- **answer**　Providers must ensure natural persons interacting directly with AI are informed they are interacting with an AI system, unless this is obvious to a reasonably well-informed, observant, and circumspect person. Exceptions apply to systems authorized by law for detecting/preventing criminal offences (with safeguards) or available for public reporting. Non-compliance with Article 50 transparency obligations incurs fines under Article 99(4)(g): up to EUR 15,000,000 or 3% of the offender's total worldwide annual turnover in the preceding financial year, whichever is higher.
- **open**　None. The draft answer covers all mandatory scope elements. SME reductions (E7) are optional context not requested by the question.
- **decision**　retain

[原始响应与逐题 Prompt SHA-256](independent/m11-zh.json)

## 模型分歧

AI 2 把供公众举报误写为又一例外，认为 SME 档次可选，并取消依赖。Art. 50(1) 最后一句末尾恢复了供公众举报系统的披露义务。Art. 99(6) 使适用 SME 的上限取低值。Art. 50(5) 另规定披露的时点与方式。候选保留依赖并加入两款。

## 建议修改内容

<details><summary>候选字段及完整新值</summary>

```json
{
  "expected_subqueries": [
    {
      "subquery_id": "q1",
      "purpose": "核实聊天机器人提供者的直接互动披露、例外和披露方式",
      "dependencies": [],
      "expected_evidence": [
        "g1",
        "g3"
      ],
      "required_claims": [
        "c1",
        "c3"
      ]
    },
    {
      "subquery_id": "q2",
      "purpose": "确认违反透明义务的罚款上限及中小企业例外",
      "dependencies": [
        "q1"
      ],
      "expected_evidence": [
        "g2",
        "g4"
      ],
      "required_claims": [
        "c2",
        "c4"
      ]
    }
  ],
  "expected_chunk_ids": [
    "cf53d71ddde2467f9fb58c6d85d6d9a70ac2bc3bbef92904402fd4c34246adc5",
    "056901fdbe0dd5d9728efc7db65a2699a1428e27e8c4ad3e96fa862bb36c7667",
    "27da388c58f98d11e0c778f4128dac5851abe47ab4b6715f48405111ffa9a4e8",
    "aa4c6bde1b00c6a368ee54e8e3b231557365c69ec689c00ef098a65410bda1aa"
  ],
  "expected_article_refs": [
    "art_50(1)",
    "art_99(4)(g)",
    "art_50(5)",
    "art_99(6)",
    "art_99(7)"
  ],
  "expected_evidence_groups": [
    {
      "group_id": "g1",
      "role": "required",
      "reference": "art_50(1)",
      "alternatives": [
        [
          "cf53d71ddde2467f9fb58c6d85d6d9a70ac2bc3bbef92904402fd4c34246adc5"
        ]
      ]
    },
    {
      "group_id": "g2",
      "role": "required",
      "reference": "art_99(4)(g)",
      "alternatives": [
        [
          "056901fdbe0dd5d9728efc7db65a2699a1428e27e8c4ad3e96fa862bb36c7667"
        ]
      ]
    },
    {
      "group_id": "g3",
      "role": "required",
      "reference": "art_50(5)",
      "alternatives": [
        [
          "27da388c58f98d11e0c778f4128dac5851abe47ab4b6715f48405111ffa9a4e8"
        ]
      ]
    },
    {
      "group_id": "g4",
      "role": "required",
      "reference": "art_99(6)",
      "alternatives": [
        [
          "aa4c6bde1b00c6a368ee54e8e3b231557365c69ec689c00ef098a65410bda1aa"
        ]
      ]
    },
    {
      "group_id": "a_discretion",
      "role": "auxiliary",
      "reference": "art_99(7)",
      "alternatives": [
        [
          "2c2df4e00f7172b5b88e6bfef121d6c6c377807847ac99350779bb88a9c4672c"
        ]
      ]
    }
  ],
  "expected_claims": [
    {
      "claim_id": "c1",
      "text": "为直接与自然人交互而设计的 AI 系统，提供者须确保相关人员知晓其正在与 AI 交互，按情境对合理知情、留意且审慎者显而易见时除外。依法获准打击犯罪的系统在适当保障下另有例外，但供公众举报犯罪的系统仍须遵守。",
      "evidence_group_ids": [
        "g1"
      ]
    },
    {
      "claim_id": "c3",
      "text": "应以清楚、可区分的方式最迟在首次互动或接触时提供信息，并满足适用的无障碍要求。",
      "evidence_group_ids": [
        "g3"
      ]
    },
    {
      "claim_id": "c2",
      "text": "违反第 50 条的提供者透明义务适用第 99(4)(g) 款的档次。通常上限为 1500 万欧元，违法者是企业时取该金额与上一财年全球总营业额 3% 的较高者。",
      "evidence_group_ids": [
        "g2"
      ]
    },
    {
      "claim_id": "c4",
      "text": "对中小企业（含初创企业），适用金额和百分比上限中的较低者。",
      "evidence_group_ids": [
        "g2",
        "g4"
      ]
    }
  ],
  "reference_answer": "为直接与自然人交互而设计的 AI 系统，提供者须确保相关人员知晓其正在与 AI 交互，按情境对合理知情、留意且审慎者显而易见时除外。依法获准打击犯罪的系统在适当保障下另有例外，但供公众举报犯罪的系统仍须遵守。 应以清楚、可区分的方式最迟在首次互动或接触时提供信息，并满足适用的无障碍要求。 违反第 50 条的提供者透明义务适用第 99(4)(g) 款的档次。通常上限为 1500 万欧元，违法者是企业时取该金额与上一财年全球总营业额 3% 的较高者。 对中小企业（含初创企业），适用金额和百分比上限中的较低者。",
  "required_facts": [
    "为直接与自然人交互而设计的 AI 系统，提供者须确保相关人员知晓其正在与 AI 交互，按情境对合理知情、留意且审慎者显而易见时除外。依法获准打击犯罪的系统在适当保障下另有例外，但供公众举报犯罪的系统仍须遵守。",
    "应以清楚、可区分的方式最迟在首次互动或接触时提供信息，并满足适用的无障碍要求。",
    "违反第 50 条的提供者透明义务适用第 99(4)(g) 款的档次。通常上限为 1500 万欧元，违法者是企业时取该金额与上一财年全球总营业额 3% 的较高者。",
    "对中小企业（含初创企业），适用金额和百分比上限中的较低者。"
  ],
  "source_evidence": [
    {
      "chunk_id": "cf53d71ddde2467f9fb58c6d85d6d9a70ac2bc3bbef92904402fd4c34246adc5",
      "article": "50",
      "paragraph": "1",
      "annex": null,
      "point": null,
      "structure_path": "document:1/enacting_terms:1/chapter:IV/article:50/paragraph:1",
      "source_xml_locator": "./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[4]/ARTICLE[1]/PARAG[1]",
      "source_url": "http://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0001.01/zip",
      "celex": "02024R1689-20260727",
      "document_version": "001.001.0",
      "official_excerpt": "1.\n\nProviders shall ensure that AI systems intended to interact directly with natural persons are designed and developed in such a way that the natural persons concerned are informed that they are interacting with an AI system, unless this is obvious from the point of view of a natural person who is reasonably well-informed, observant and circumspect, taking into account the circumstances and the context of use. This obligation shall not apply to AI systems authorised by law to detect, prevent, investigate or prosecute criminal offences, subject to appropriate safeguards for the rights and freedoms of third parties, unless those systems are available for the public to report a criminal offence."
    },
    {
      "chunk_id": "056901fdbe0dd5d9728efc7db65a2699a1428e27e8c4ad3e96fa862bb36c7667",
      "article": "99",
      "paragraph": "4",
      "annex": null,
      "point": null,
      "structure_path": "document:1/enacting_terms:1/chapter:XII/article:99/paragraph:4",
      "source_xml_locator": "./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[12]/ARTICLE[1]/PARAG[4]",
      "source_url": "http://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0001.01/zip",
      "celex": "02024R1689-20260727",
      "document_version": "001.001.0",
      "official_excerpt": "4.\n\nNon-compliance with any of the following provisions related to operators or notified bodies, other than those laid down in Articles 5, shall be subject to administrative fines of up to EUR 15000000 or, if the offender is an undertaking, up to 3 % of its total worldwide annual turnover for the preceding financial year, whichever is higher:\n\n(a) obligations of providers pursuant to Article 16;\n\n(b) obligations of authorised representatives pursuant to Article 22;\n\n(c) obligations of importers pursuant to Article 23;\n\n(d) obligations of distributors pursuant to Article 24;\n\n(da) obligations of providers and operators pursuant to Article 25(2) and (4);\n\n(e) obligations of deployers pursuant to Article 26;\n\n(f) requirements and obligations of notified bodies pursuant to Article 31, Article 33(1), (3) and (4) or Article 34;\n\n(g) transparency obligations for providers and deployers pursuant to Article 50."
    },
    {
      "chunk_id": "27da388c58f98d11e0c778f4128dac5851abe47ab4b6715f48405111ffa9a4e8",
      "article": "50",
      "paragraph": "5",
      "annex": null,
      "point": null,
      "structure_path": "document:1/enacting_terms:1/chapter:IV/article:50/paragraph:5",
      "source_xml_locator": "./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[4]/ARTICLE[1]/PARAG[5]",
      "source_url": "http://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0001.01/zip",
      "celex": "02024R1689-20260727",
      "document_version": "001.001.0",
      "official_excerpt": "5.\n\nThe information referred to in paragraphs 1 to 4 shall be provided to the natural persons concerned in a clear and distinguishable manner at the latest at the time of the first interaction or exposure. The information shall conform to the applicable accessibility requirements."
    },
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
    },
    {
      "chunk_id": "2c2df4e00f7172b5b88e6bfef121d6c6c377807847ac99350779bb88a9c4672c",
      "article": "99",
      "paragraph": "7",
      "annex": null,
      "point": null,
      "structure_path": "document:1/enacting_terms:1/chapter:XII/article:99/paragraph:7/subparagraph:1/text_block:1",
      "source_xml_locator": "./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[12]/ARTICLE[1]/PARAG[8]/ALINEA[1]/P[1]",
      "source_url": "http://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0001.01/zip",
      "celex": "02024R1689-20260727",
      "document_version": "001.001.0",
      "official_excerpt": "7.\n\nWhen deciding whether to impose an administrative fine and when deciding on the amount of the administrative fine in each individual case, all relevant circumstances of the specific situation shall be taken into account and, as appropriate, regard shall be given to the following:"
    }
  ]
}
```

</details>

## 未解决问题

人工确认 Art. 50(5) 的披露方式及最晚时点是否纳入该题的必要得分项。个案是否实际处罚及金额所需事实未给出。

## 人工逐项确认

- [ ] Answerability / Refusal Reason
- [ ] Dependencies
- [ ] Reference Answer
- [ ] Objective `q1`
- [ ] Objective `q2`
- [ ] Required Claim `c1`
- [ ] Required Claim `c3`
- [ ] Required Claim `c2`
- [ ] Required Claim `c4`
- [ ] Evidence Group `g1`
- [ ] Evidence Group `g2`
- [ ] Evidence Group `g3`
- [ ] Evidence Group `g4`
- [ ] Evidence Group `a_discretion`

## 官方英文原文

[EUR-Lex 冻结版本](https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/eng)

E 编号对应独立模型输入。各节保留冻结 Chunk 坐标，证据充分性由人工逐组确认。

**E1**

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

#### document:1/enacting_terms:1/chapter:IV/article:50/paragraph:5

Chunk ID `27da388c58f98d11e0c778f4128dac5851abe47ab4b6715f48405111ffa9a4e8` · CELEX `02024R1689-20260727` · 版本 `001.001.0`

XML `./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[4]/ARTICLE[1]/PARAG[5]`

> 5.
> 
> The information referred to in paragraphs 1 to 4 shall be provided to the natural persons concerned in a clear and distinguishable manner at the latest at the time of the first interaction or exposure. The information shall conform to the applicable accessibility requirements.


**E4**

#### document:1/enacting_terms:1/chapter:XII/article:99/paragraph:7/subparagraph:1/text_block:1

Chunk ID `2c2df4e00f7172b5b88e6bfef121d6c6c377807847ac99350779bb88a9c4672c` · CELEX `02024R1689-20260727` · 版本 `001.001.0`

XML `./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[12]/ARTICLE[1]/PARAG[8]/ALINEA[1]/P[1]`

> 7.
> 
> When deciding whether to impose an administrative fine and when deciding on the amount of the administrative fine in each individual case, all relevant circumstances of the specific situation shall be taken into account and, as appropriate, regard shall be given to the following:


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

#### document:1/enacting_terms:1/chapter:XII/article:99/paragraph:6

Chunk ID `aa4c6bde1b00c6a368ee54e8e3b231557365c69ec689c00ef098a65410bda1aa` · CELEX `02024R1689-20260727` · 版本 `001.001.0`

XML `./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[12]/ARTICLE[1]/PARAG[6]`

> 6.
> 
> In the case of SMEs, including start-ups, each fine referred to in this Article shall be up to the percentages or amount referred to in paragraphs 3, 4 and 5, whichever thereof is lower.


**E8**

#### document:1/enacting_terms:1/chapter:IV/article:50/paragraph:1

Chunk ID `cf53d71ddde2467f9fb58c6d85d6d9a70ac2bc3bbef92904402fd4c34246adc5` · CELEX `02024R1689-20260727` · 版本 `001.001.0`

XML `./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[4]/ARTICLE[1]/PARAG[1]`

> 1.
> 
> Providers shall ensure that AI systems intended to interact directly with natural persons are designed and developed in such a way that the natural persons concerned are informed that they are interacting with an AI system, unless this is obvious from the point of view of a natural person who is reasonably well-informed, observant and circumspect, taking into account the circumstances and the context of use. This obligation shall not apply to AI systems authorised by law to detect, prevent, investigate or prosecute criminal offences, subject to appropriate safeguards for the rights and freedoms of third parties, unless those systems are available for the public to report a criminal offence.

