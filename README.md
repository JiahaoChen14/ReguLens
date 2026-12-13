# ReguLens

**面向 EU AI Act 的法规研究 Agent：支持中英文提问，通过检索与证据核验，为法律主张提供可追溯的英文法源依据。**

ReguLens 是一个可在本地运行的法规研究 Agent，面向 AI 产品进入欧盟市场的法规研究场景。用户可以使用中文或英文提出问题，系统通过混合检索和多阶段 Agent 工作流定位相关条款、追踪跨条款引用，并生成带有英文原文引证的中文回答。

当现有证据不足以支持可靠结论时，系统会指出缺失的证据或必要信息，而不是强行生成答案。

[离线试用](#离线试用) · [运行完整 Agent](docs/guide.md) · [评测方法](docs/evaluations/README.md)

评测共用固定题集、Python 指标和语义量表。默认由 Codex 离线评审，也可显式运行 `regulens evaluate RUN --reviewer llm` 让指定模型评分。

## 从义务条款追到具体要求

**示例问题：** 高风险 AI 系统提供者需要建立什么管理体系？具体要求见哪一条？

EU AI Act 在不同条款之间存在明确的引用关系。以质量管理体系为例：

| 法规位置 | 英文原文节选 | 在证据链中的作用 |
|---|---|---|
| Article 16(c) | "have a quality management system in place which complies with Article 17" | 明确提供者必须建立符合 Article 17 的质量管理体系。 |
| Article 17(1) | "That system shall be documented in a systematic and orderly manner" | 进一步展开质量管理体系的具体要求，包括文件化要求及该款列出的其他事项。 |

这两个条款展示了从义务定位到具体要求的引用关系。只找到 Article 16(c) 并不足以解释质量管理体系的具体要求，还需要继续追踪 Article 17 并获取相应证据。

**ReguLens 的目标**是自动识别这类跨条款引用，补充检索证据，并在最终回答中保留可核对的英文原文和法律坐标。


## 从检索到可复核的回答

```mermaid
flowchart LR
    Q[中英文问题] --> P[拆解检索目标]
    P --> R[混合检索与重排]
    R --> C{证据覆盖目标？}
    C -->|存在缺口且可补检| F[改写查询或沿引用展开]
    F --> R
    C -->|充分| V[生成主张并核验引文]
    V -->|通过| A[中文回答与英文出处]
    C -->|无法补齐| N[说明缺口或请求澄清]
    V -->|重试后仍未通过| U[停止发布]
```

- **同时保留上下文和引用精度。** [结构索引](src/regulens/structural_chunks.py)把引导语与列表项组织成法律单元，原子索引保留细粒度证据。两者共享来源映射，便于从检索结果回到 XML 原文。
- **兼顾术语匹配和语义匹配。** [双索引检索器](src/regulens/dual_retrieval.py)结合 BGE-M3 向量检索与 BM25，通过 RRF 融合排名，再用交叉编码器重排候选。
- **区分找到法条和证明主张。** [LangGraph 工作流](src/regulens/agent.py)按目标检查缺口，在预算内补检。[核验器](src/regulens/agent_verifier.py)检查引用位置、原文及其对主张的支持。评测还会单独检查哪些证据实际进入了生成上下文。

## 离线试用

在仓库根目录使用 Python 3.11。安装依赖后，以下验证和查询均无需 GPU、模型服务或 API 密钥。

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
regulens validate
```

在 Python 中运行下面的代码，即可复核上面的两段引文。一个文本块可能包含多个列表项，因此这里从返回的块中选出第 (c) 项。

```python
from regulens.knowledge import db_path, query

db = db_path()
article = query(db, article=16, point="c")[0]
print(next(line for line in article["text"].splitlines() if line.startswith("(c)")))
print(query(db, article=17, paragraph=1)[0]["text"])
print(article["celex"], article["source_xml_locator"])
```

## 让 Agent 回答问题

按[本地部署指南](docs/guide.md)准备 CUDA、检索模型、Qdrant 双索引和 Ollama。默认由 Qwen3.5-9B 执行规划、生成和内部核验。

```powershell
regulens check
regulens ask "高风险 AI 系统提供者的质量管理体系需要涵盖哪些事项？请列出英文依据。"
```

## 适用范围

法源限定为 EUR-Lex 英文版 Regulation (EU) 2024/1689。仓库固定使用 [2026-07-27 合并文本](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:02024R1689-20260727)，另收录[原始公布文本](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32024R1689)的 180 条序言。提问语言不改变法源。快照不会自动追踪修法，也不覆盖成员国法律或其他法规。

回答供研究和人工复核使用。作出合规判断前，请核对适用版本、条款上下文和具体事实。
