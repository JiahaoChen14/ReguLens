# 当前架构

## 法规入库与证据

```mermaid
flowchart LR
    F["EUR-Lex / CELLAR 英文 FORMEX"] --> P["校验来源与版本，解析法律节点、原文段和引用"]
    P --> S["固定知识快照 · SQLite / JSONL"]
    S --> A["Atomic · 原子证据及法律坐标"]
    S --> T["Structural · 法律单元打包"]
    A --> T
    A --> AI["Atomic Qdrant + BM25"]
    T --> TI["独立 Structural Qdrant + BM25"]
    T --> M["原子 ID、源段及 XML 区间映射"]
```

`current.json` 指向活动快照。解析输出包含条、款、点、附件和序言，以及可解析的内部引用。Atomic Index 从可检索英文原子块构建，Stage 10 固定为 1,135 条。Structural Index 从同一原子语料和法律节点派生，按法律单元打包，在已有原子边界拆分长列表，保留可包含的引导语及原文区间。Stage 10 使用 768 token 的结构打包目标和 920 个结构块。两套索引各有向量集合和 BM25 文件。代码见 [知识入口](../src/regulens/knowledge.py)、[构建入口](../scripts/build_knowledge.py)、[结构块](../src/regulens/structural_chunks.py)。

## 在线检索与 Agent

```mermaid
flowchart TD
    Q["中文或英文问题"] --> U["理解 → 目标分解 → 查询扩写"]
    U --> R["Dense BGE-M3 + BM25"]
    R --> F["标准 RRF 与候选汇合"]
    F --> C["Cross-Encoder 重排"]
    C --> X["Agent 合并与证据选择"]
    X --> G["相关性与目标覆盖审核"]
    G -->|可改写| Z["改写目标查询"]
    Z --> R
    G -->|可扩展内部引用| H["沿已解析引用补入证据"]
    H --> X
    G -->|证据充分| A["用原子证据片段形成可引用主张"]
    G -->|证据不足且无法继续| N["返回缺口或澄清请求"]
    U -->|范围外或需澄清| N
    A --> V["核对引文原文、法律坐标及主张支持"]
    V -->|通过| O["中文回答和英文原文引用"]
    V -->|尚可重试| A
    V -->|超出尝试上限| N
```

- **查询。** Legacy Agent 通过结构化模型理解和分解问题，使用原题语义及英文扩写。开启 Bilingual Planner 时，形成可独立检索的法律目标，保留原语表达，初轮 Dense、BM25 和 CE 使用英文目标。无有效双语计划时回退到原题 Global CE。
- **召回。** BGE-M3 提供语义向量，BM25 匹配法律词项、数字和坐标。同一索引内使用标准 RRF 合并两路排名。启用 Structural 后，在两套索引上检索并轮转至共享候选池，把含有同源原子的结构块与原子命中去重。
- **重排。** BGE-Reranker-v2-m3 将查询和正文一同编码。共享池内每个目标分别排序，再轮转合并。直接调用 Retriever 的规则式拆分入口与在线 Agent 的模型计划入口各自独立。默认 Legacy + Atomic 的逐目标检索使用现有 Agent 轮转及 Article Cap。
- **证据。** Evidence Recovery 对有效双语计划规范化目标表达，在轮转 CE 前 20 里按局部名次、目标覆盖、法律单元和新增原子选择最终证据。超过剩余正文预算的块可跳过，已覆盖的原子不重复交付。该路径最多 10 块、4096 正文 token。Evidence Coverage 审核是随后按研究目标判断证据是否充分的 LangGraph 节点。
- **引文。** 结构命中在回答阶段投影回原子证据。生成器选择已有片段，程序核对原文和法律坐标，再单独调用模型检查主张是否得到支持。该步骤属于 Agent 内部核验。运行结束后由 Codex 独立离线评分。

代码见 [Agent 图与回退](../src/regulens/agent.py)、[双语目标](../src/regulens/retrieval_targets.py)、[检索入口](../src/regulens/retrieval.py)、[共享候选与选择](../src/regulens/dual_retrieval.py)、[引文验证](../src/regulens/agent_verifier.py)。开关及两种评测口径见 [环境与使用](setup_and_usage.md) 和 [实验历程](experiments.md)。

> **Active** · 新评测遵循 [Evaluation Framework V2](evaluations/README.md)。
