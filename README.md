# ReguLens

**ReguLens 支持中英文提问，仅检索 EU AI Act 英文法源，默认用中文回答并引用英文原文。**

ReguLens 是一个可在本地运行的法规研究 Agent，面向 AI 产品进入欧盟市场的法规研究场景。系统通过混合检索和多阶段 Agent 工作流定位相关条款、追踪跨条款引用。

当现有证据不足以支持可靠结论时，系统会指出缺失的证据或必要信息，而不是强行生成答案。

[离线校验](#离线校验) · [运行完整 Agent](docs/guide.md) · [评测方法](docs/evaluations/README.md)

## 从义务条款追到具体要求

**示例问题：** 高风险 AI 系统提供者需要建立什么管理体系？具体要求见哪一条？

下表用法规原文静态演示跨条款引用，不代表一次实际的 Agent 运行。

| 法规位置 | 英文原文节选 | 在证据链中的作用 |
|---|---|---|
| Article 16(c) | "have a quality management system in place which complies with Article 17" | 明确提供者必须建立符合 Article 17 的质量管理体系。 |
| Article 17(1) | "That system shall be documented in a systematic and orderly manner" | 进一步展开质量管理体系的具体要求，包括文件化要求及该款列出的其他事项。 |

这两个条款展示了从义务定位到具体要求的引用关系。只找到 Article 16(c) 并不足以解释质量管理体系的具体要求，还需要继续追踪 Article 17 并获取相应证据。

**ReguLens 的目标**是自动识别这类跨条款引用，补充检索证据，并在最终回答中保留可核对的英文原文和法律坐标。

## 从检索到可复核的回答

```mermaid
flowchart LR
    Q[中英文问题] --> P[理解问题并拆解目标]
    P --> R[混合检索与重排]
    R --> C{评估证据与目标覆盖}
    C -->|沿引用展开| X[获取关联条款]
    X --> C
    C -->|扩展或改写查询| R
    C -->|充分| G[生成主张]
    G --> V{核验主张与引文}
    V -->|修订| G
    V -->|需要补检| R
    V -->|通过| A[中文回答与英文出处]
    P -->|问题不明确| N[请求澄清或说明缺口]
    C -->|无法补齐| N
    V -->|重试后仍未通过| U[停止发布]
```

- **同时保留上下文和引用精度。** Atomic Index 保留细粒度的原子证据，[Structural Index](src/regulens/structural_chunks.py) 按法规层级将原子证据聚合为结构块，并保留到原子证据的映射。
- **兼顾术语匹配和语义匹配。** [双索引检索器](src/regulens/dual_retrieval.py)在两种检索视图中分别运行 BGE-M3 Dense Retrieval 和 BM25，用 RRF 融合各视图内的排名，再汇集候选，由 Cross-Encoder 重排。
- **区分找到法条和证明主张。** [LangGraph 工作流](src/regulens/agent.py)按目标检查缺口，在预算内补检。[核验器](src/regulens/agent_verifier.py)用程序核对引用位置和逐字引文，由模型判断证据在语义上是否支持主张。

## 离线校验

在 Windows PowerShell 中使用 Git 和 Python 3.11.x。安装完成后，`regulens validate` 可离线校验题集及其与法规快照的对应关系，无需 GPU、模型服务或 API 密钥。

```powershell
git clone https://github.com/JiahaoChen14/ReguLens.git
Set-Location ReguLens
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
regulens validate
```

## 让 Agent 回答问题

按[本地部署指南](docs/guide.md)准备 CUDA、检索模型、Qdrant 双索引和 Ollama。默认由 Ollama 的 `qwen3.5:9b-q4_K_M` 执行规划、生成和内部核验，可通过 `OLLAMA_MODEL` 更换模型。

```powershell
regulens check
regulens ask "高风险 AI 系统提供者的质量管理体系需要涵盖哪些事项？请列出英文依据。"
```

## 适用范围

法源限定为 EUR-Lex 英文版 Regulation (EU) 2024/1689。仓库固定使用 [2026-07-27 合并文本](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:02024R1689-20260727)，另收录[原始公布文本](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32024R1689)的 180 条序言。提问语言不改变法源。快照不会自动追踪修法，也不覆盖成员国法律或其他法规。

回答供研究和人工复核使用。作出合规判断前，请核对适用版本、条款上下文和具体事实。
