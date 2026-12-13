# Stage 03 · Qdrant 混合检索交接

> **Historical** · 新评测遵循 [Evaluation Framework V2](../evaluations/README.md)。

Windows 11 本机验收于 2026-12-09。Qdrant 1.20.3 已持久化 **1,135 条英文 Chunk**，四种检索模式完成 **88 次真实查询**。两个本地模型均已在 RTX 4070 上推理。初测中 Dense、Hybrid 和 Hybrid + Reranker 均达到 12/12 Top‑5 命中，Hybrid 的 Top‑1 为 10/12，重排后为 7/12。逐次结果包含实际查询、全文、Chunk ID、法条位置、排名、分数、耗时和显存。 [联测原始记录](../evaluations/stage_03_retrieval.json)

## 架构与数据契约

```text
Stage 02 current.json → 固定快照 → 对照 chunks.jsonl 和 SQLite
                                    ├─ BGE-M3 → Qdrant Dense Collection
                                    └─ 法规术语分词 → 本地 BM25 倒排索引

dense_query  → BGE-M3 → Qdrant Cosine Top-K ─┐
sparse_query → BM25 Top-K ───────────────────┴→ RRF → 可选 Cross-Encoder → Top-K
                                                                  ↑
                                                             rerank_query
```

- 活动快照 `4d1dcc6a4601f5403d203578ae3ea6d4d1926620a7d8746d2e9f6374cd7c6afb` 包含 955 条整合版 `02024R1689-20260727` Chunk 和 180 条原始版 `32024R1689` Recitals。只索引 `language=en` 且 `retrievable=true` 的记录。JSONL SHA-256 为 `92a8623a222e64cf716628c2a940f42c8c69286974f5e65d1a1ee893b7866424`。 [Stage 02 英文数据契约](stage_02_english_only.md)
- Dense 使用 BGE-M3 的 CLS 向量，转换为 FP32 后做 L2 归一化。文档模型输入由结构位置、标题和 Stage 02 原文组成。模型输入上下文与结果中的原始 `text` 分开保存。
- BM25 使用 Unicode NFKC、大小写归一化、单词和连字符复合词。法律引用包含 `article:6:2`、`annex:iii`、`eu:2024/1689` 等规范化词项。专用短语词项覆盖 `high-risk AI system` 和 `conformity assessment`。使用 `k1=1.2`、`b=0.75`，过滤前的全局语料统计用于计算 IDF。索引保存分词规则版本、语料 hash、词频和文档长度。
- RRF 按 `sum(1 / (rrf_k + channel_rank))` 融合，独立保留两路原始分数和从 1 开始的排名。默认两路各取 20 条，`rrf_k=60`，最终返回 5 条。候选按 Chunk ID 合并，RRF 同分按 Chunk ID 排序。可选重排用原始 Cross-Encoder logit 处理整个候选并集，logit 同分沿用 RRF 排名。四个排名参数在 `config/retrieval.toml` 中可调。

### Qdrant Collection

| 项目 | 实际值 |
|---|---|
| REST 地址 | `http://127.0.0.1:6333`，直接连接，`trust_env=False` |
| 配置名 | `regulens_eu_ai_act`，用作本地目录及物理名的前缀 |
| 本次物理名 | `regulens_eu_ai_act__4d1dcc6a4601_b9a84d73c66c` |
| 向量 | 单个匿名 Dense 向量，实测 1,024 维，Cosine |
| Point ID | UUIDv5，以 `urn:regulens:chunk:<chunk_id>` 为唯一输入，使用 URL namespace |
| Payload | 全部 Stage 02 字段，包括 `text`、`chunk_id`、`celex`、`article`、`paragraph`、`language`、`document_version`、来源文件、XML 定位和原始哈希 |
| 补充字段 | `source` 映射原 `source_url`，`CELEX` 映射 `celex`，`regulation_version` 映射 `document_version`，`chunk_hash` 为原始 `text` 的 UTF‑8 SHA‑256 |
| Keyword 索引 | `article`、`paragraph`、`celex`、`language`、`annex`、`recital`、`point`、`subpoint`、`definition`、`chapter`、`section`、`document_version`、`unit_type`、`chunk_id`、`chunk_hash`、`source`、`source_file` |

本地 `data/retrieval/<配置名>/manifest.json` 记录物理 Collection 名、构建时间、语料版本和文件哈希、条目数、向量维度、模型名、模型文件指纹及推理配置。Collection metadata 保存同一份记录。模型指纹由权重、模型配置和实际 tokenizer 文件的 SHA‑256 组合而成。 [Qdrant Collection metadata](https://qdrant.tech/documentation/manage-data/collections/#collection-metadata)

相同输入重新构建时校验并复用现有索引。数据文件、活动快照或 Embedding 配置变化时，新进程报告索引过期。显式构建会创建新的物理 Collection，完整校验后原子替换本地 Manifest。BM25 使用带语料与分词配置指纹的文件。已打开的 Retriever 继续使用它固定的快照和索引句柄。新代只包含当前有效 Chunk，历史 Collection 保留供旧 Reader 和回滚使用。同一数据目录的维护由一个写入者负责，发布后重建长生命周期的 Retriever。

实测 Qdrant 精确计数为 1,135，逐页核对了全部 Point UUID、向量维度与单位范数及完整 Payload。BM25 持久化 Payload 与活动快照逐条一致。重复 `build` 时 Dense 和 BM25 均报告 `reused=true`，`verify` 通过。

## 环境和本地模型

| 组件 | 实际环境 |
|---|---|
| Python | `G:\AI\envs\regulens\python.exe`，3.11.18 |
| PyTorch / CUDA | `2.11.0+cu128` / CUDA 12.8，RTX 4070 12 GB |
| Qdrant | Server 1.20.3，现有 `qdrant-client==1.20.0` |
| 新增 Python 依赖 | `transformers==5.27.0`、`safetensors==0.8.0` 及其传递依赖 |
| BGE-M3 | `G:\AI\models\ReguLens\bge-m3`，`pytorch_model.bin`，FP16、batch 8、最多 1,024 token |
| BGE-Reranker | `G:\AI\models\ReguLens\bge-reranker-v2-m3`，`model.safetensors`，FP16、batch 4、每个 query–passage 对最多 1,024 token |

使用 `local_files_only=True` 从现有目录加载模型和 tokenizer。每个长生命周期的 Retriever 复用已加载的权重，切换阶段时先把前一个模型移回 CPU，再将下一个模型移入 GPU。`close()` 释放模型和连接。 [Transformers 本地加载参数](https://huggingface.co/docs/transformers/model_doc/auto)

| RTX 4070 实测 | 本地加载及移入 GPU | PyTorch 峰值分配 / 预留 | 输出 |
|---|---:|---:|---|
| BGE-M3 独立 smoke | 6.44 s | 1,092.31 / 1,110 MiB | `[1, 1024]`，有限值，L2 范数 1 |
| BGE-Reranker 独立 smoke | 3.40 s | 1,092.46 / 1,112 MiB | `[1, 1]`，测试对 logit 为 9.828125 |
| Dense 全量首建 | 3.03 s 加载 + 0.26 s 移入 GPU | 1,276.31 / 1,342 MiB | 1,135 条向量推理 7.06 s，首建含入库验证 24.33 s |
| 联测 Embedding | 2.89 s 加载 + 0.25 s 首次移入 GPU | 1,092.85 / 1,112 MiB | 单次数据见原始记录 |
| 联测 Reranker | 2.72 s 加载 + 0.23 s 首次移入 GPU | 1,177.68 / 1,256 MiB | 单次数据见原始记录 |

新机器在现有 CUDA PyTorch 的 `regulens` 环境中安装 Stage 03 依赖。已安装的指定版本可由 pip 复用。

```powershell
# 在仓库根目录执行
$py = 'G:\AI\envs\regulens\python.exe'
& $py -m pip install --no-user -r requirements-stage03.txt
```

Qdrant 已运行时，直接检查 REST 版本。服务停机时，在独立 PowerShell 中按现有工作目录启动原生二进制，沿用服务自己的存储路径。

```powershell
# 只在现有服务停机时，在独立 PowerShell 窗口运行
Set-Location G:\AI\Qdrant
.\qdrant.exe
```

```powershell
Invoke-RestMethod http://127.0.0.1:6333/
```

Codex 的受限执行环境对 localhost 返回 `WinError 10013`，在 Windows 主机上以授权方式执行后连接正常。Python 检查使用 `G:\AI\envs\regulens\python.exe` 和 `httpx.get(url, trust_env=False)`，目标为 `http://127.0.0.1:6333/`。该问题发生在打开套接字时。

## 构建和检索命令

```powershell
# 在仓库根目录执行
$py = 'G:\AI\envs\regulens\python.exe'
& $py scripts/retrieval.py build
& $py scripts/retrieval.py verify

& $py scripts/retrieval.py search '谁需要帮助员工提升人工智能素养？' --mode dense
& $py scripts/retrieval.py search 'Article 6(2)' --mode bm25 --article 6 --metadata '{"paragraph":2}'
& $py scripts/retrieval.py search 'Annex III education vocational training' --mode hybrid
& $py scripts/retrieval.py search '谁需要帮助员工提升人工智能素养？' --mode hybrid_rerank --sparse-query 'AI literacy providers deployers staff' --top-k 5

& $py -m unittest discover -s tests -v
& $py scripts/evaluate_retrieval.py --output data/retrieval/evaluation.json
```

可用 `build --only dense` 或 `build --only bm25` 分别构建。配置由 `config/retrieval.toml` 加载。通过 `REGULENS_QDRANT_URL`、`REGULENS_QDRANT_COLLECTION`、`REGULENS_INDEX_DIR`、`REGULENS_EMBEDDING_PATH`、`REGULENS_RERANKER_PATH` 或项目 `.env` 覆盖相关路径及连接参数。CLI 支持将 `--config` 放在子命令前来选择其他 TOML。

CLI 输出保留 `celex` 和 `CELEX` 两个字段。在 PowerShell 7 中解析该 JSON 时，使用 `ConvertFrom-Json -AsHashtable` 保留大小写不同的键。

## Stage 04 调用

在阶段入口将项目的 `src` 加入 Python 模块路径，复用同一个 `Retriever`。Agent 状态中保存原始用户问题和英文关键词查询。只传入 `query` 时，当前模式用到的各路查询均回退到该文本。单独提供的 `dense_query`、`sparse_query` 和 `rerank_query` 优先于通用字符串。

```python
from regulens.retrieval import Retriever

question = "用 AI 生成的深度伪造视频，需要披露是人工生成的吗？"
telemetry = {}
with Retriever() as retriever:
    hits = retriever.retrieve(
        question,
        dense_query=question,
        sparse_query="deep fake generated video deployer disclose",
        rerank_query=question,
        retrieval_mode="hybrid_rerank",
        top_k=5,
        article_filter=50,
        metadata_filter={"paragraph": 4, "language": "en"},
        metrics=telemetry,
    )
```

| 参数 | 约定 |
|---|---|
| `query` | 可选通用查询，允许中文或英文 |
| `dense_query` / `sparse_query` / `rerank_query` | 可分路覆盖。模式用到的每一路必须能解析成非空字符串 |
| `retrieval_mode` | `dense`、`bm25`、`hybrid`、`hybrid_rerank`，默认最后一种 |
| `top_k` | 正整数，默认 5。候选数量不足时返回较少结果 |
| `article_filter` | `6` 或 `"6"` 等编号 |
| `metadata_filter` | 上述 Keyword 字段的精确匹配字典，多个条件做 AND。支持 `CELEX`、`regulation_version` 别名，Annex 可用正整数或罗马数字 |
| `metrics` | 可选输出字典，每次成功调用填充原始 query、实际分路查询、归一化过滤、各阶段耗时和适用的 GPU 指标 |

返回 `list[dict]`，每条包含原始 Stage 02 Payload、补充字段、最终 `rank`、`retrieval_method` 和 `retrieval_score`。`dense_rank`、`bm25_rank`、`rrf_rank` 保留各阶段原始排名。无对应通道的字段值为 `None`。从固定快照调用 `regulens.knowledge.get_chunk(retriever.corpus.path, hit["chunk_id"])` 可重新核对来源。

| 模式 | 对应 `retrieval_score` | 原始字段 |
|---|---|---|
| `dense` | Qdrant Cosine 相似度，越大越相关 | `dense_score` |
| `bm25` | BM25 词项匹配分，越大越相关 | `bm25_score` |
| `hybrid` | RRF 分，越大表示各路排名更靠前 | `dense_score`、`bm25_score`、`rrf_score` |
| `hybrid_rerank` | Cross-Encoder 原始 logit，可能为负，越大越相关 | 以上各分及 `reranker_score` |

各算法的分数刻度不同。空列表表示当前语料和过滤条件下无候选，纯中文 BM25 可能产生空列表。参数或过滤非法时抛出 `ValueError`。捕获 `regulens.retrieval_data.IndexStateError` 后应进行索引维护并创建新 Retriever。捕获 `regulens.dense.VectorStoreError` 后按连接异常处理。捕获 `regulens.retrieval_models.ModelInferenceError` 后检查本地模型目录、依赖和 CUDA。上层应区分正常空结果与基础设施错误。

## 初步联测

测试集的 12 条问题均已查阅本地官方 Formex 派生快照，逐条定位唯一目标英文 Chunk，并保存支持判断的原文短语。包括 4 条中文直查，以及英文语义、Article 编号、Annex 和专业术语查询。每条执行四种检索模式。4 条中文题另外运行纯英文改写和中文 Dense/Reranker 加人工英文 BM25。2 条问题额外验证 Article + Paragraph + Language 和 Annex + CELEX 的复合过滤。 [问题和目标定位](../../tests/fixtures/stage_03_questions.json)

| 12 条原问题 | Top‑1 | Top‑5 | 总耗时中位数，排除模型冷加载 |
|---|---:|---:|---:|
| Dense | 10/12 | 12/12 | 330.33 ms |
| BM25 | 6/12 | 8/12 | 2.54 ms |
| Hybrid | 10/12 | 12/12 | 27.34 ms |
| Hybrid + Reranker | 7/12 | 12/12 | 540.74 ms |

| 4 条配对中文题 | 中文直查 Top‑1 / Top‑5 | 人工英文改写 Top‑1 / Top‑5 | 中文 Dense/Reranker + 英文 BM25 Top‑1 / Top‑5 |
|---|---:|---:|---:|
| Dense | 4/4 · 4/4 | 3/4 · 4/4 | 4/4 · 4/4 |
| BM25 | 0/4 · 0/4 | 3/4 · 4/4 | 3/4 · 4/4 |
| Hybrid | 3/4 · 4/4 | 3/4 · 4/4 | 4/4 · 4/4 |
| Hybrid + Reranker | 2/4 · 4/4 | 3/4 · 4/4 | 2/4 · 4/4 |

两个复合过滤场景在四种模式下均 Top‑1 命中，所有返回结果都符合过滤条件。88 次调用共返回 419 个名次记录，整轮运行 30.83 s。Dense 模式 Qdrant 请求中位数为 7.82 ms。模式按 Dense → BM25 → Hybrid → Hybrid + Reranker 的顺序运行，因此多数 Dense 请求承担了把 Embedding 从 CPU 移回 GPU 的开销，紧随其后的 Hybrid 可复用 GPU 驻留模型。逐次 GPU transfer、推理和 Qdrant 延迟均已保存，这组总耗时反映本次混合负载。 [完整结果与逐次显存和耗时](../evaluations/stage_03_retrieval.json)

实际观察到重排将 Article 6(2) 目标从混合第 2 位移到第 3 位，并将 Article 9(2)、14(1)、27(1) 的目标从第 1 位移到第 2 位。当前 12 条为功能验证样本。更大规模检索质量、多进程 GPU 并发、服务重启后的恢复及历史 Collection 清理流程未验证。模型输入会截断到配置的 token 上限，返回的原文仍完整。全环境 `pip check` 报告 `isoduration` 缺少 `arrow`，它未参与 Stage 03 运行。

`python -m unittest discover -s tests -v` 共 25 项通过，Stage 01 本地验证也通过。正式 CLI 的 `build`、`verify` 和检索入口均已在 Windows 执行。模型文件与独立服务的配置由当前 Windows 环境持有。

## 项目结构及本阶段文件

```text
ReguLens_stage01_starter/
├── .env.example / .gitignore / AGENTS.md
├── README.md / README_CELLAR_ADDENDUM.md
├── requirements.txt / requirements-stage03.txt
├── config/
│   ├── settings.toml
│   └── retrieval.toml
├── data/
│   ├── raw/                     # 原始 Formex 和来源 Manifest
│   ├── processed/
│   │   ├── current.json
│   │   ├── chunks.jsonl / knowledge.sqlite3
│   │   └── snapshots/<id>/     # JSONL、SQLite 和快照构建报告
│   └── retrieval/<配置名>/     # 本地生成，Git 忽略
│       ├── manifest.json
│       └── bm25-<sha256>.json
├── docs/
│   ├── evaluations/stage_03_retrieval.json
│   └── handoffs/
│       ├── stage_01.md
│       ├── stage_02.md / stage_02.1.md / stage_02_english_only.md
│       └── stage_03.md
├── scripts/
│   ├── build_knowledge.py / check_environment.py / download_sources.py
│   ├── import_original.py / validate_stage01.py
│   └── retrieval.py / evaluate_retrieval.py
├── src/regulens/
│   ├── __init__.py / config.py / knowledge.py / knowledge_build.py
│   ├── legal_chunks.py / legal_references.py / legal_structure.py / text_renderer.py
│   ├── retrieval_config.py / retrieval_data.py / retrieval_models.py
│   └── dense.py / bm25.py / rrf.py / reranker.py / retrieval.py
└── tests/
    ├── test_stage01.py / test_knowledge.py / test_retrieval.py
    └── fixtures/stage_03_questions.json
```

本阶段修改了 `.gitignore` 以排除生成的索引文件，新增 Stage 03 依赖清单、检索配置及八个检索模块、两个 CLI 脚本、检索测试和问题、联测记录及本交接。
