# 在本地运行 ReguLens

[首页与离线示例](../README.md) · [评测与回放](evaluations/README.md)

评测共用固定题集、Python 指标和语义量表。默认由 Codex 离线评审，也可显式运行 `regulens evaluate RUN --reviewer llm` 让指定模型评分。

先完成首页的 Python 3.11 环境安装并运行 `regulens validate`。这一步校验题集和法规快照的对应关系。若只需按条款读取原文，可以直接跳到[读取法规快照](#读取法规快照)。

## 准备推理环境

以下命令在仓库根目录、已激活的虚拟环境中执行。保留源码目录结构，程序会从仓库读取配置、语料与提示文件。

1. 根据本机驱动安装支持 CUDA 的 [PyTorch](https://pytorch.org/get-started/locally/)，再安装检索依赖。确认最后一条命令输出 `True`。

   ```powershell
   python -m pip install -e ".[retrieval,evaluation]"
   python -c "import torch; print(torch.cuda.is_available())"
   ```

2. 将完整模型目录放在下表所示位置，包括配置和分词器。可用环境变量指定其他目录。

   | 模型 | 默认目录 | 路径变量 |
   | --- | --- | --- |
   | [BAAI/bge-m3](https://huggingface.co/BAAI/bge-m3) | `models/bge-m3`，含 `pytorch_model.bin` | `REGULENS_EMBEDDING_PATH` |
   | [BAAI/bge-reranker-v2-m3](https://huggingface.co/BAAI/bge-reranker-v2-m3) | `models/bge-reranker-v2-m3`，含 `model.safetensors` | `REGULENS_RERANKER_PATH` |

3. 启动本地 Qdrant，默认地址为 `http://127.0.0.1:6333`。其他地址可通过 `REGULENS_QDRANT_URL` 指定。向量集合与本地 BM25 目录见[检索配置](../config/retrieval.toml)。
4. 启动 Ollama。若服务尚未运行，在另一终端执行 `ollama serve`。用 `ollama list` 确认本地已有 `qwen3.5:9b-q4_K_M`，缺少时执行 `ollama pull qwen3.5:9b-q4_K_M`。用 `regulens models` 查看可用模型。

## 构建并检查双索引

首次使用时分别构建原子索引和结构索引。若已有索引，先执行下方两条 `verify` 命令。需要保留旧索引时，为新索引同时指定新的 `REGULENS_QDRANT_COLLECTION` 和 `REGULENS_INDEX_DIR`。

```powershell
python scripts/retrieval.py build
python scripts/retrieval.py build --structural
python scripts/retrieval.py verify
python scripts/retrieval.py verify --structural
regulens check
regulens ask "What records must providers of high-risk AI systems keep?"
```

默认完整 Agent 使用 `bilingual-recovery` 和 `cross-reference`。该组合启用双语查询规划、结构检索和证据补检，检索语料始终为英文。[工作流配置](../src/regulens/workflow.py)限制改写次数、跨引用深度和生成重试次数。若要排查召回问题，可用 `python scripts/retrieval.py search "quality management system"` 单独查看检索结果。

## 读取法规快照

[知识库接口](../src/regulens/knowledge.py)通过 [current.json](../data/processed/current.json) 解析活动快照。批量读取时先固定数据库路径，以免中途切换版本。默认查询合并文本，读取序言时显式指定原始 CELEX。

```python
from regulens.knowledge import db_path, query

db = db_path()
for chunk in query(db, article=17, paragraph=1):
    print(chunk["structure_path"], chunk["text"])
    print(chunk["source_file"], chunk["source_xml_locator"])

recitals = query(db, celex="32024R1689")
```

`text` 适合阅读，`raw_text` 保留源文本。一个块可覆盖多个细项，引用时还应核对引导语和具体款项。通过 `source_node_id` 可调用 `get_node`、`get_children` 和 `get_references` 查看节点、子项及引用。对无法唯一解析或指向外部法规的引用，保留解析状态。

## 数据与隐私

默认配置使用本机服务。问题、模型输入、回答、执行轨迹和评审可能包含敏感内容，统一留在 Git 忽略的 `experiments/` 下。自定义问答写入 `experiments/runs/custom/`。不要强制添加该目录或将其打包发布。

本地模型和端点可在仓库根目录的 `.env` 中设置，变量名见 [配置示例](../.env.example)。密钥只放在本机环境或 `.env` 中。使用远端模型服务会将问题、证据和节点输入发送到所选端点，Git 忽略规则无法阻止这类传输。

## 开发检查

修改知识库构建逻辑后，先执行 `python scripts/build_knowledge.py` 生成并验证新快照，再检查索引是否匹配。若本机保留了历史运行，部分测试会重放证据选择，需要通过 `REGULENS_EMBEDDING_PATH` 指定原 BGE-M3 分词器所在目录。常规离线检查如下。

```powershell
regulens validate
python scripts/check_links.py
python -m unittest discover -s tests -v
```
