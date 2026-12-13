# 在本地运行 ReguLens

[首页与离线校验](../README.md) · [评测与回放](evaluations/README.md)

## 准备 Python 环境

在 Windows 11 上安装 [Git](https://git-scm.com/download/win) 和带有 `py` 启动器的 [Python 3.11.x](https://www.python.org/downloads/windows/)，打开 PowerShell。若已完成首页的离线校验，在原虚拟环境中从安装完整依赖开始。若只需按条款读取原文，完成离线校验后即可跳到[读取法规快照](#读取法规快照)。

```powershell
git clone https://github.com/JiahaoChen14/ReguLens.git
Set-Location ReguLens
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python --version
```

以下命令均在仓库根目录、已激活的虚拟环境中执行。`requirements.txt` 只启用 `evaluation` 扩展。完整 Agent 还需要 `retrieval` 和单独安装的 CUDA 版 PyTorch。

```powershell
python -m pip install -e ".[retrieval,evaluation]"
regulens validate
nvidia-smi
```

根据 NVIDIA 驱动支持的 CUDA 版本，在 [PyTorch 安装页](https://pytorch.org/get-started/locally/)选择 Windows、Pip、Python 和兼容的 CUDA 版本。以下以 CUDA 12.8 为例。若驱动不支持，请替换安装命令。确认最后一条命令输出 `True` 后再继续。

```powershell
python -m pip install torch --index-url https://download.pytorch.org/whl/cu128
python -c "import torch; print(torch.cuda.is_available())"
```

## 下载检索模型

使用 [Hugging Face CLI](https://huggingface.co/docs/huggingface_hub/guides/cli) 下载完整模型目录，保留配置和分词器文件，包括 `config.json`、`tokenizer.json` 和 `tokenizer_config.json`。

```powershell
python -m pip install huggingface_hub
hf download BAAI/bge-m3 --local-dir models/bge-m3
hf download BAAI/bge-reranker-v2-m3 --local-dir models/bge-reranker-v2-m3
```

| 模型 | 默认目录 | 路径变量 |
| --- | --- | --- |
| [BAAI/bge-m3](https://huggingface.co/BAAI/bge-m3) | `models/bge-m3`，含 `pytorch_model.bin` | `REGULENS_EMBEDDING_PATH` |
| [BAAI/bge-reranker-v2-m3](https://huggingface.co/BAAI/bge-reranker-v2-m3) | `models/bge-reranker-v2-m3`，含 `model.safetensors` | `REGULENS_RERANKER_PATH` |

## 启动 Qdrant 和 Ollama

安装并启动 [Docker Desktop for Windows](https://docs.docker.com/desktop/setup/install/windows-install/)，使用 Linux 容器。首次运行以下命令，将 [Qdrant](https://qdrant.tech/documentation/quickstart/) 的 6333 端口映射到本机回环地址，用命名卷持久化向量数据。

```powershell
docker volume create regulens-qdrant-data
docker run -d --name regulens-qdrant -p 127.0.0.1:6333:6333 -v regulens-qdrant-data:/qdrant/storage qdrant/qdrant
Invoke-RestMethod http://127.0.0.1:6333/collections
```

响应中的 `status` 应为 `ok`，首次建索引前集合可以为空。容器停止后用 `docker start regulens-qdrant` 重新启动。

安装并打开 [Ollama for Windows](https://ollama.com/download/windows)。若服务未运行，在另一终端执行 `ollama serve` 并保持窗口打开。回到原终端检查服务并下载默认模型。

```powershell
Invoke-RestMethod http://localhost:11434/api/tags
ollama pull qwen3.5:9b-q4_K_M
ollama list
regulens models
```

确认 `ollama list` 列出该模型。`regulens models` 查看 ReguLens 当前连接的 Ollama 服务中的本地模型。

## 配置服务和路径

若仓库根目录尚无 `.env`，从[配置示例](../.env.example)创建。进程环境变量优先于 `.env`。

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

默认使用本机 Ollama，无需 API Key。可修改 `OLLAMA_BASE_URL` 和 `OLLAMA_MODEL`。Qdrant 地址由 `REGULENS_QDRANT_URL` 指定。模型目录与上表不同时，修改对应路径变量。相对路径从仓库根目录解析。

使用外部模型时，在 `.env` 中填写[对应 Provider](../config/settings.toml) 的变量，并在下方的 `regulens check` 和 `regulens ask` 命令中都加上对应参数。仅填写变量不会切换默认 Provider。

| 命令参数 | 配置变量 |
| --- | --- |
| `--provider openai_compatible` | `OPENAI_BASE_URL`、`OPENAI_MODEL`，按服务要求填写 `OPENAI_API_KEY` |
| `--provider deepseek` | `DEEPSEEK_BASE_URL` 保持官方地址，填写 `DEEPSEEK_MODEL` 和 `DEEPSEEK_API_KEY` |

## 构建并检查双索引

首次使用时先构建 Atomic Index，再构建 Structural Index。两个索引都验证通过后，检查模型和索引配置，最后提问。若已有索引，先执行下方两条 `verify` 命令。需要保留旧索引时，为新索引同时指定新的 `REGULENS_QDRANT_COLLECTION` 和 `REGULENS_INDEX_DIR`。

```powershell
python scripts/retrieval.py build
python scripts/retrieval.py build --structural
python scripts/retrieval.py verify
python scripts/retrieval.py verify --structural
regulens check
regulens ask "What records must providers of high-risk AI systems keep?"
```

[基础检索配置](../config/retrieval.toml)中 `structural.enabled` 和 `evidence.recovery` 均为 `false`。完整 Agent 默认使用 `bilingual-recovery` Profile，启用双语查询规划、结构检索和证据补检，并采用 `cross-reference` 策略。检索语料始终为英文。[工作流配置](../src/regulens/workflow.py)限制改写次数、跨引用深度和生成重试次数。若要排查召回问题，可用 `python scripts/retrieval.py search "quality management system"` 单独查看检索结果。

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

密钥只放在本机环境或 `.env` 中。使用远端模型服务会将问题、证据和节点输入发送到所选端点，Git 忽略规则无法阻止这类传输。

## 开发检查

修改知识库构建逻辑后，先执行 `python scripts/build_knowledge.py` 生成并验证新快照，再检查索引是否匹配。若本机保留了历史运行，部分测试会重放证据选择，需要通过 `REGULENS_EMBEDDING_PATH` 指定原 BGE-M3 分词器所在目录。常规离线检查如下。

```powershell
regulens validate
python scripts/check_links.py
# 测试脚本仅保存在本机，有 tests/local/ 时执行以下命令。
python -m unittest discover -s tests/local -v
```
