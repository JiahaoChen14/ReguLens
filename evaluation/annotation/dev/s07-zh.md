# s07-zh

严重事件造成人员死亡时，报告期限是多久？

固定于 2026-07-27 整合快照。题内日期为该快照的条文所载日期。

人工审核状态 **Requires Adjudication**

可选状态 `Pending` · `Approved` · `Needs Revision` · `Requires Adjudication`

审核者与日期由授权人员在完成时填写。

## 原始 Draft 标注

<details><summary>完整原始记录</summary>

```json
{
  "question_id": "s07-zh",
  "question_group_id": "s07",
  "upstream_question_id": "s07",
  "question": "严重事件造成人员死亡时，报告期限是多久？",
  "query_language": "zh",
  "question_type": "incident_deadline",
  "hop_type": "Single-hop",
  "split": "dev",
  "expected_subqueries": [
    {
      "subquery_id": "q1",
      "purpose": "人员死亡时，在确定或怀疑高风险系统与严重事件存在因果关系后立即报告，最迟为提供者或适用时部署者知悉事件后 10 天。",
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
    "f1db56ed641cab37aa148f82774a06fb633ef55fa8675b23218eafd259de6ef0"
  ],
  "expected_article_refs": [
    "art_73(4)"
  ],
  "expected_evidence_groups": [
    {
      "group_id": "g1",
      "role": "required",
      "reference": "art_73(4)",
      "alternatives": [
        [
          "f1db56ed641cab37aa148f82774a06fb633ef55fa8675b23218eafd259de6ef0"
        ]
      ]
    }
  ],
  "expected_claims": [
    {
      "claim_id": "c1",
      "text": "人员死亡时，在确定或怀疑高风险系统与严重事件存在因果关系后立即报告，最迟为提供者或适用时部署者知悉事件后 10 天。",
      "evidence_group_ids": [
        "g1"
      ]
    }
  ],
  "reference_answer": "人员死亡时，在确定或怀疑高风险系统与严重事件存在因果关系后立即报告，最迟为提供者或适用时部署者知悉事件后 10 天。",
  "required_facts": [
    "人员死亡时，在确定或怀疑高风险系统与严重事件存在因果关系后立即报告，最迟为提供者或适用时部署者知悉事件后 10 天。"
  ],
  "answerable": true,
  "refusal_reason": null,
  "source_url": "http://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0001.01/zip",
  "CELEX": "02024R1689-20260727",
  "document_version": "001.001.0",
  "temporal_scope": "固定于 2026-07-27 整合快照。题内日期为该快照的条文所载日期。",
  "verification_status": "Draft",
  "review": null,
  "confusion_notes": "第 73 条第 2 款的一般十五天规则不能代替死亡事件专款。",
  "source_evidence": [
    {
      "chunk_id": "f1db56ed641cab37aa148f82774a06fb633ef55fa8675b23218eafd259de6ef0",
      "article": "73",
      "paragraph": "4",
      "annex": null,
      "point": null,
      "structure_path": "document:1/enacting_terms:1/chapter:IX/section:2/article:73/paragraph:4",
      "source_xml_locator": "./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[9]/DIVISION[2]/ARTICLE[1]/PARAG[4]",
      "source_url": "http://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0001.01/zip",
      "celex": "02024R1689-20260727",
      "document_version": "001.001.0",
      "official_excerpt": "4.\n\nNotwithstanding paragraph 2, in the event of the death of a person, the report shall be provided immediately after the provider or the deployer has established, or as soon as it suspects, a causal relationship between the high-risk AI system and the serious incident, but not later than 10 days after the date on which the provider or, where applicable, the deployer becomes aware of the serious incident."
    }
  ],
  "diagnostic_tags": []
}
```

</details>

## AI 1 · Codex

- **问题与可答性**　通常死亡报告规则可答。假如同一事件也符合更短时限或属特定行业范围，题面事实不足以裁定。
- **研究目标与依赖**　q1 保持单目标。知悉时间和确定或怀疑因果关系是同一报告规则中的不同时间节点。
- **必要主张**　c1 的 10 天正确。补明触发方是提供者或部署者，并用 Art. 73(4) 限定回答。
- **证据组**　g1 直接支持死亡情形。Art. 73(3) 独立规定两天且两款均以第 (2) 款为其例外，不能将任一款视作另一款的等价替代。Art. 3(49)(a) 界定死亡所涉严重事件。
- **参考答案**　给出独立适用第 (4) 款的答案，保留交叉情形供人审。

## AI 2 · 独立盲审

- **question**　严重事件造成人员死亡时，报告期限是多久？
- **answerability**　true
- **objectives**　确定人员死亡情形下的 AI 系统严重事件报告截止日期。
- **dependencies**　需确认事件是否涉及人员死亡（E6）及高风险系统定义（隐含）。
- **claims**　c1: 人员死亡时，报告最迟为知悉后 10 天。
- **evidence**　g1 (E7): Art. 73(4) 明确排除第 2 款的 15 天规则，设定 10 天上限；E6 定义人员死亡为严重事件；E5 提供一般 15 天规则作为对比背景。
- **answer**　当发生人员死亡时，提供者或部署者应在确定或怀疑高风险系统与严重事件存在因果关系后立即报告，且最迟不得晚于知悉该严重事件之日起 10 天内。此规定优先于第 2 款的一般 15 天规则（E7）。
- **open**　无未决法律解释问题。
- **decision**　retain

[原始响应与逐题 Prompt SHA-256](independent/s07-zh.json)

## 模型分歧

两轮同意 Art. 73(4) 单独适用时的 10 天上限。AI 2 认为没有未决点。AI 1 保留同一事件同时满足 Art. 73(3) 及行业限缩 Art. 73(9)–(10) 的仲裁项。第 (3)、(4) 款各自都以第 (2) 款为例外对象。

## 建议修改内容

<details><summary>候选字段及完整新值</summary>

```json
{
  "expected_subqueries": [
    {
      "subquery_id": "q1",
      "purpose": "核实死亡严重事件的报告触发条件及最长时限",
      "dependencies": [],
      "expected_evidence": [
        "g1"
      ],
      "required_claims": [
        "c1"
      ]
    }
  ],
  "expected_claims": [
    {
      "claim_id": "c1",
      "text": "依第 73(4) 款，提供者或部署者确定或怀疑高风险 AI 系统与死亡严重事件有因果关系时应立即报告。最迟在提供者或适用时部署者知悉严重事件后 10 天。",
      "evidence_group_ids": [
        "g1"
      ]
    }
  ],
  "reference_answer": "依第 73(4) 款，提供者或部署者确定或怀疑高风险 AI 系统与死亡严重事件有因果关系时应立即报告。最迟在提供者或适用时部署者知悉严重事件后 10 天。",
  "required_facts": [
    "依第 73(4) 款，提供者或部署者确定或怀疑高风险 AI 系统与死亡严重事件有因果关系时应立即报告。最迟在提供者或适用时部署者知悉严重事件后 10 天。"
  ]
}
```

</details>

## 未解决问题

若死亡同时符合 Art. 73(3) 或受 Art. 73(9)–(10) 限制，需法律专业人员确认双重触发的评测口径。题面无相应事实。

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

#### document:1/enacting_terms:1/chapter:IX/section:2/article:73/paragraph:9

Chunk ID `02f2b77c5b969839e8ce1a1ff50b2d79f531d3729192097c6418683079182ac6` · CELEX `02024R1689-20260727` · 版本 `001.001.0`

XML `./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[9]/DIVISION[2]/ARTICLE[1]/PARAG[9]`

> 9.
> 
> For high-risk AI systems referred to in Annex III that are placed on the market or put into service by providers that are subject to Union legislative instruments laying down reporting obligations equivalent to those set out in this Regulation, the notification of serious incidents shall be limited to those referred to in Article 3, point (49)(c).


**E3**

#### document:1/enacting_terms:1/chapter:IX/section:2/article:73/paragraph:10

Chunk ID `102a4a601ef761b882a1860e8d8fe35f4aec3791a0b8391f83b9892600fe38ac` · CELEX `02024R1689-20260727` · 版本 `001.001.0`

XML `./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[9]/DIVISION[2]/ARTICLE[1]/PARAG[10]`

> 10.
> 
> For high-risk AI systems which are safety components of devices, or are themselves devices, covered by Regulations (EU) 2017/745 and (EU) 2017/746, the notification of serious incidents shall be limited to those referred to in Article 3, point (49)(c) of this Regulation, and shall be made to the national competent authority chosen for that purpose by the Member States where the incident occurred.


**E4**

#### document:1/enacting_terms:1/chapter:IX/section:2/article:73/paragraph:3

Chunk ID `b00daba5b9bdee878655d409c1d22ce0e361a6afc2eceeb959727da899e1ae7a` · CELEX `02024R1689-20260727` · 版本 `001.001.0`

XML `./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[9]/DIVISION[2]/ARTICLE[1]/PARAG[3]`

> 3.
> 
> Notwithstanding paragraph 2 of this Article, in the event of a widespread infringement or a serious incident as defined in Article 3, point (49)(b), the report referred to in paragraph 1 of this Article shall be provided immediately, and not later than two days after the provider or, where applicable, the deployer becomes aware of that incident.


**E5**

#### document:1/enacting_terms:1/chapter:IX/section:2/article:73/paragraph:2

Chunk ID `b5e29a53550f59eeba68042960cc172acbe0de5251eaabeecde8364e8a7e5493` · CELEX `02024R1689-20260727` · 版本 `001.001.0`

XML `./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[9]/DIVISION[2]/ARTICLE[1]/PARAG[2]`

> 2.
> 
> The report referred to in paragraph 1 shall be made immediately after the provider has established a causal link between the AI system and the serious incident or the reasonable likelihood of such a link, and, in any event, not later than 15 days after the provider or, where applicable, the deployer, becomes aware of the serious incident.
> 
> The period for the reporting referred to in the first subparagraph shall take account of the severity of the serious incident.


**E6**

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


**E7**

#### document:1/enacting_terms:1/chapter:IX/section:2/article:73/paragraph:4

Chunk ID `f1db56ed641cab37aa148f82774a06fb633ef55fa8675b23218eafd259de6ef0` · CELEX `02024R1689-20260727` · 版本 `001.001.0`

XML `./CONS.DOC[1]/ENACTING.TERMS[1]/DIVISION[9]/DIVISION[2]/ARTICLE[1]/PARAG[4]`

> 4.
> 
> Notwithstanding paragraph 2, in the event of the death of a person, the report shall be provided immediately after the provider or the deployer has established, or as soon as it suspects, a causal relationship between the high-risk AI system and the serious incident, but not later than 10 days after the date on which the provider or, where applicable, the deployer becomes aware of the serious incident.

