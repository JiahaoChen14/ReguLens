> 历史记录。本文的德语、双语方案、测试结果及后续开发建议均属于当时的实现。当前约定见 [README](../../README.md)、[AGENTS.md](../../AGENTS.md) 和 [英文知识库报告](stage_02_english_only.md)。

> **Historical** · 新评测遵循 [Evaluation Framework V2](../evaluations/README.md)。

# ReguLens — Stage 01 Handoff

**阶段名称：** 环境部署、项目初始化与官方法规资料获取  
**交接文档版本：** 1.0  
**执行与验收日期：** 2026-12-09  
**本地项目根目录：** `G:\AI\ReguLens\ReguLens_stage01_starter`  
**Conda 环境：** `G:\AI\envs\regulens`  
**Git 初始提交：** `c0d6620` — `Initialize ReguLens Stage 01`

> 本文记录截至 2026-12-09 用户实际提供的终端输出和项目总设定。已实际运行的检查标记为 PASS；没有在本阶段日志中看到的结果明确标记为“未核实”，不将其推断为已完成。

---

## 1. 项目背景与产品边界

ReguLens 是一个面向 AI 产品出海欧盟场景的法规检索与合规研究辅助 Agent。

### 1.1 第一版业务范围

- 只处理 **Regulation (EU) 2024/1689（EU AI Act）**。
- 法规原始资料只使用 EUR-Lex / Publications Office CELLAR 官方来源。
- 法规语料使用官方德语（DE）和英语（EN）文本。
- 用户可以使用中文提问，系统最终以中文提供分析。
- 第一版暂不加入 GDPR、BDSG、DIN 标准或其他法规。
- 产品定位是法规研究辅助工具，不提供正式法律意见。
- 只能依据已获取、校验并可追溯的官方法规资料作答；资料不足时必须明确说明依据不足或拒答。
- 不得使用 Tavily 等互联网搜索结果作为法律结论的兜底来源。

### 1.2 工程目标

最终形成可公开展示、可复现、具有真实评测结果的 Agent 工程项目。重点不是单纯调用 LLM，而是建立可靠的法律数据处理、双语检索、引用溯源、迭代纠错和跨条款分析流程。

---

## 2. 本阶段交付范围与状态

| 任务 | 本阶段结果 | 状态 |
|---|---|---|
| Windows / Conda / Python / NVIDIA 环境检查 | 已实际执行 | PASS |
| 独立 `regulens` Conda 环境 | Python 3.11.18，未复用其他环境 | PASS |
| PyTorch CUDA 与 GPU 计算 | `torch.cuda.is_available() == True`，矩阵计算通过 | PASS |
| 项目目录与基础配置 | 已建立 | PASS |
| `.gitignore` / `.env.example` / README / requirements | 已存在并提交 | PASS |
| 多 LLM Provider 配置 | `openai_compatible`、`ollama` | PASS（配置加载测试通过） |
| EUR-Lex 官方来源与法规身份 | 已记录官方 CELEX、语言及整合信息 | PASS |
| DE / EN 官方 Formex 下载 | 两份 ZIP 均 HTTP 200，成功解压 | PASS |
| SHA256 / Manifest | 下载脚本生成 Manifest，验证脚本通过 | PASS |
| 单元测试 | 9 项全部通过 | PASS |
| 本地 Stage 01 验收 | `Stage 01 validation: PASS` | PASS |
| Git 初始化及首次提交 | root commit `c0d6620` | PASS |
| 提交后的工作区是否干净 | 未见提交后 `git status --short` 输出 | 未核实 |
| `requirements.txt` 每一项的精确版本 | 本交接记录未包含文件全文或 `pip freeze` | 未核实 |
| Manifest 内 `validation.xml_file_count` 最终值 | 下载脚本输出 `XML files: 2`，但未见最终 Manifest 全文复核 | 建议第二阶段开始前核对 |

本阶段核心技术目标已经完成。上述“未核实”项不阻塞第二阶段的数据结构研究，但第二阶段开始时应先做只读检查。

---

## 3. 本地开发环境

### 3.1 硬件与操作系统

| 项目 | 实际记录 |
|---|---|
| 操作系统 | Windows 11 Pro，Build 26300 |
| CPU | Intel Core i5-13600KF |
| 内存 | 约 32 GB（系统显示 31.8 GB） |
| GPU | NVIDIA GeForce RTX 4070 |
| 显存 | 12 GB（PyTorch 报告总量 11.99 GiB） |
| NVIDIA Driver | 617.14 |
| `nvidia-smi` CUDA UMD | 13.4 |

### 3.2 Conda / Python

```powershell
conda activate G:\AI\envs\regulens
# 在仓库根目录执行

python --version
# Python 3.11.18

where.exe python
# G:\AI\envs\regulens\python.exe
# D:\anaconda3\python.exe

$env:CONDA_PREFIX
# G:\AI\envs\regulens
```

`where.exe python` 同时列出 base Python 不代表环境切换失败；当前实际执行路径和 `CONDA_PREFIX` 均指向 `G:\AI\envs\regulens`。

不要使用或修改以下已有环境来运行 ReguLens：

- `base`
- `cvml`
- `pytorch_env`
- `whisper_de`
- `comfyui`
- `llm_agent`

### 3.3 PyTorch / CUDA

| 项目 | 实际结果 |
|---|---|
| PyTorch | `2.11.0+cu128` |
| PyTorch CUDA build | `12.8` |
| NumPy | `2.4.6` |
| `torch.cuda.is_available()` | `True` |
| GPU 识别 | `NVIDIA GeForce RTX 4070` |
| PyTorch 报告总显存 | `11.99 GiB` |
| 测试时可用显存 | `10.85 GiB` |
| 1024 × 1024 GPU 矩阵计算 | PASS |
| 结果有限值检查 | PASS |

实际安装命令：

```powershell
python -m pip install torch --index-url https://download.pytorch.org/whl/cu128
python -m pip install numpy
```

以上是本阶段实际记录过的安装命令。不要在第二阶段重复安装或升级 PyTorch，除非先确认存在兼容性或功能问题。

**显存约束：** RTX 4070 只有 12 GB 显存。不要默认加载大型本地 LLM；Embedding 和 Reranker 应控制 batch size、最大 token 长度和模型驻留策略。优先考虑 API LLM；如使用本地模型，应先做显存预算。

### 3.4 依赖清单说明

已在日志中明确确认的关键依赖：

| 依赖 | 版本 | 用途 | 证据状态 |
|---|---|---|---|
| Python | 3.11.18 | 运行环境 | 实际检查 |
| PyTorch | 2.11.0+cu128 | CUDA / GPU 计算 | 实际检查 |
| NumPy | 2.4.6 | 数值计算及 PyTorch 配套 | `pip show numpy` |
| Python 标准库 | Python 3.11 | XML、HTML、HTTP、ZIP、JSON、TOML、SHA256、单元测试 | 运行验证 |

项目根目录存在 `requirements.txt`，但本阶段可见记录没有包含其完整内容，也没有保存 `pip freeze`。因此不要在本交接文档中臆造其余依赖的版本。第二阶段开始时可执行：

```powershell
Get-Content .\requirements.txt
python -m pip list
python -m pip check
```

通用 Python 依赖通过 `requirements.txt` 管理；CUDA 版 PyTorch 单独安装，以避免通用依赖安装覆盖 CUDA 构建。

本阶段没有安装 LangGraph 全套依赖，没有建立向量索引，也没有下载或加载 Embedding / Reranker 模型。

---

## 4. 项目目录与 Git

### 4.1 已确认的项目结构

```text
ReguLens_stage01_starter/
├── config/
│   └── settings.toml
├── data/
│   ├── raw/
│   │   ├── de/
│   │   │   ├── .gitkeep
│   │   │   ├── Regulation_EU_2024_1689_DE_..._001.002.fmx4.zip
│   │   │   └── formex/
│   │   │       ├── CL2024R1689DE0010020.0001.doc.xml
│   │   │       └── CL2024R1689DE0010020.0001.xml
│   │   ├── en/
│   │   │   ├── .gitkeep
│   │   │   ├── Regulation_EU_2024_1689_EN_..._001.001.fmx4.zip
│   │   │   └── formex/
│   │   │       ├── CL2024R1689EN0010010.0001.doc.xml
│   │   │       └── CL2024R1689EN0010010.0001.xml
│   │   └── manifest.json
│   └── staging/                  # 临时探测数据，应被 Git 忽略
├── docs/
│   ├── handoffs/
│   │   └── stage_01.md
│   └── handoffs/stage_01.md
├── scripts/
│   ├── check_environment.py
│   ├── download_sources.py
│   └── validate_stage01.py
├── src/
│   └── regulens/
│       ├── __init__.py
│       └── config.py
├── tests/
│   └── test_stage01.py
├── .env.example
├── .gitignore
├── README.md
├── README_CELLAR_ADDENDUM.md
└── requirements.txt
```

以上目录和文件名依据本阶段用户提供的 `Get-ChildItem`、`git add -n .` 输出及下载记录整理。实际法规 ZIP/XML 文件名以 `data/raw/manifest.json` 为准。

### 4.2 配置与密钥

- `config/settings.toml`：项目及 LLM Provider 配置。
- `.env.example`：环境变量模板。
- `.env`：本地密钥文件，不得提交。
- 已测试配置可加载，当前 Provider 解析结果为 `openai_compatible`。
- `API key configured: False` 是本阶段预期状态，不是错误；第一阶段不需要实际调用 LLM。

配置至少支持：

- `openai_compatible`：通过 Base URL、模型名称和环境变量 API Key 连接兼容接口。
- `ollama`：通过本地服务地址和模型名称连接。

禁止将 API Key 硬编码进 Python、TOML、README 或 Git。

### 4.3 Git 与忽略规则

实际执行：

```powershell
git init
git add .
git commit -m "Initialize ReguLens Stage 01"
```

提交结果：

```text
[master (root-commit) c0d6620] Initialize ReguLens Stage 01
17 files changed, 1284 insertions(+)
```

`.gitignore` 已包含以下关键规则：

- `.env`、`.env.*`，但保留 `.env.example`
- Python cache / bytecode
- 虚拟环境目录
- `models/`、`weights/`、`checkpoints/`
- `data/raw/**`，但保留目录 `.gitkeep` 和 `data/raw/manifest.json`
- `_backup_stage01_*/`
- `data/staging/`
- `APPLY_PATCH.txt`

`git add -n .` 的预览结果确认只会添加源码、配置、文档、测试和 Manifest；法规 ZIP/XML 未加入提交。

已经实际验证：
- `data/raw/de/test.zip`、`data/raw/en/test.zip` 被忽略。
- `data/raw/manifest.json` 不被忽略。
- `_backup_stage01_...` 被忽略。
- `data/staging/` 被忽略。

Git 首次提交后是否完全 clean 尚未提供终端证据。第二阶段开始时先运行：

```powershell
git status --short
git log -1 --oneline
git ls-files data/raw
```

预期 `git ls-files data/raw` 只包含两个 `.gitkeep` 和 `manifest.json`，不应包含原始 ZIP/XML。

---

## 5. 官方法规来源与版本

### 5.1 法规身份

| 字段 | 值 |
|---|---|
| 法规名称 | Regulation (EU) 2024/1689 |
| 法规主题 | Harmonised rules on artificial intelligence (AI Act) |
| 原始 CELEX | `32024R1689` |
| 本项目固定整合 CELEX | `02024R1689-20260727` |
| 整合版本起始日期 | 2026-07-27 |
| 法规签署日期 | 2024-06-13 |
| 官方公报发布日期 | 2024-07-12 |
| 官方来源 | EUR-Lex / Publications Office CELLAR |
| 下载格式 | FMX4 ZIP，内含 Formex XML |

本阶段记录的 2026-12-09 官方页面核验结果：项目使用的最新可用整合标识为 `02024R1689-20260727`。未来刷新法规数据时必须重新检查 EUR-Lex 官方页面，不得把当前固定版本永久视为最新版本。

官方页面：

- DE：<https://eur-lex.europa.eu/legal-content/DE/TXT/?uri=CELEX%3A02024R1689-20260727>
- EN：<https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A02024R1689-20260727>
- CELLAR 统一内容协商入口：<https://publications.europa.eu/resource/celex/02024R1689-20260727>

### 5.2 下载方法

EUR-Lex 的 `/legal-content/{LANG}/TXT/XML/` 请求在本机环境中返回 HTTP 202 且响应体为空，因此不把它作为当前自动下载路径。

成功使用的官方 CELLAR 请求：

```text
GET https://publications.europa.eu/resource/celex/02024R1689-20260727

Accept: application/zip;mtype=fmx4
Accept-Language: deu   # 德语
Accept-Language: eng   # 英语
```

共同请求入口会根据 `Accept-Language` 返回对应语言的 Formex ZIP。成功响应为 HTTP 200，Content-Type 为 `application/zip;charset=UTF-8`。

实际最终 URL：

- DE：`http://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0003.01/zip`
- EN：`http://publications.europa.eu/resource/cellar/b1730fb2-8f1c-11f1-9262-01aa75ed71a1.0001.01/zip`

EUR-Lex XML Notice 请求失败不代表法规不可下载；CELLAR 的上述 FMX4 路径已实际成功。

### 5.3 语言版本元数据

以下值来自各语言 `CONS.ACT` XML 的根级 `INFO.CONSLEG` 属性，必须保留语言差异：

| 字段 | DE | EN |
|---|---|---|
| `LG.DOC` | `DE` | `EN` |
| `CONSLEG.REF` | `2024R1689` | `2024R1689` |
| `PROD.SEQ` | `001.002.0` | `001.001.0` |
| Manifest `language_version` | `001.002` | `001.001` |
| `CONSLEG.DATE` | `20260929` | `20260715` |
| `DATE.LAST.MOD` | `20260929` | `20260724` |
| `START.DATE` | `20260727` | `20260727` |

Manifest 的版本说明记录：DE 语言版本包含 2026-09-29 的德语勘误，EN 语言版本不涉及该勘误。因此，不能因为两个版本标签不同就自行修改或统一它们。解析与对齐必须保留各自的语言版本元数据。

### 5.4 文件大小与 SHA256

| 项目 | DE | EN |
|---|---:|---:|
| HTTP 状态 | 200 | 200 |
| ZIP 大小 | 123,115 bytes | 107,868 bytes |
| ZIP SHA256 | `3e7d21321a07183326a3c77365488f714c02f767eaaca9e775d8480515dee657` | `655c4c6c957d1484426e1eb859a4fc65ad58978c1edd4d3a936fee87e4bf153b` |
| ZIP 完整性 | PASS | PASS |
| XML 成员数 | 2 | 2 |
| 主文档根节点 | `CONS.ACT` | `CONS.ACT` |

ZIP 内文件：

**DE**
- `CL2024R1689DE0010020.0001.doc.xml` — 1,560 bytes
- `CL2024R1689DE0010020.0001.xml` — 579,623 bytes

**EN**
- `CL2024R1689EN0010010.0001.doc.xml` — 1,496 bytes
- `CL2024R1689EN0010010.0001.xml` — 530,289 bytes

每个 ZIP 内两个 XML 均已通过 XML 解析。主法律文本 XML 的根节点为 `CONS.ACT`。

---

## 6. 下载脚本与 Manifest

### 6.1 主要脚本

```text
scripts/download_sources.py
```

本阶段已实际运行：

```powershell
python scripts/download_sources.py
```

最近一次成功输出的关键结果：

```text
DE:
HTTP: 200
ZIP bytes: 123115
Formex version: 001.002.0
CONSLEG.DATE: 20260929
DATE.LAST.MOD: 20260929
START.DATE: 20260727
XML files: 2
[de] SUCCESS: verified official Formex archive

EN:
HTTP: 200
ZIP bytes: 107868
Formex version: 001.001.0
CONSLEG.DATE: 20260715
DATE.LAST.MOD: 20260724
START.DATE: 20260727
XML files: 2
[en] SUCCESS: verified official Formex archive

Both languages downloaded, validated, extracted, and recorded.
```

脚本应保持可重复运行，并在内容一致时复用已有文件；不要为普通验证而删除原始法规资料或强制覆盖。

### 6.2 Manifest

位置：

```text
data/raw/manifest.json
```

Manifest 包含或应包含：

- `schema_version`
- `project`
- `target_celex`
- `source_policy`
- `pinned_version`
- 每个语言文档的 `celex`、`original_celex`、`regulation`
- `language`、`accept_language`、`language_version`
- `consolidation_start_date`
- `formex_consleg_date`
- `formex_last_modified_date`
- `formex_prod_seq`
- `publication_date`
- `downloaded_at_utc`
- `request_url`、`source_url`
- `http_status`、`content_type`、`retrieval_method`、`format`
- ZIP 和提取 XML 文件的相对路径、大小、SHA256
- 校验结果及下载失败记录

**注意：** 早期 Manifest 曾出现 `validation.xml_file_count: 0`，但 ZIP 实际包含两个 XML。之后已更新下载脚本并再次成功下载，终端输出 `XML files: 2`。不过本阶段没有看到最终 Manifest 全文，无法独立确认这个字段最终是否也更新为 `2`。第二阶段开始前请只读检查：

```powershell
python -c "import json; from pathlib import Path; p=Path('data/raw/manifest.json'); d=json.loads(p.read_text(encoding='utf-8')); [print(x['language'], x.get('validation',{}).get('xml_file_count'), x.get('formex_prod_seq')) for x in d['documents']]"
```

如果仍显示 `0`，先修复 Manifest 统计值或重新运行下载脚本；不要因此重新设计法规数据源。

### 6.3 下载失败的人工处理原则

如果 CELLAR 请求失败：

1. 不得把 HTTP 202 空响应、错误 HTML 或空文件记录为下载成功。
2. 保留失败状态和错误原因。
3. 用户可打开对应 EUR-Lex 官方 DE / EN 页面，选择官方提供的下载格式；优先尝试 CELLAR FMX4 ZIP。
4. 将人工下载文件放入相应 `data/raw/de` 或 `data/raw/en` 目录。
5. 对人工文件执行 ZIP 完整性、XML 解析、语言、CELEX、Formex 元数据和 SHA256 验证。
6. 验证通过后才允许写入成功 Manifest 记录。

不要从 Hugging Face 或其他第三方数据集获取法律原始文本。

---

## 7. 本阶段验证记录

### 7.1 环境检查

```powershell
python scripts/check_environment.py
```

关键结果：

```text
System: Windows 11 (build 26300)
Python: 3.11.18
Executable: G:\AI\envs\regulens\python.exe
PyTorch: 2.11.0+cu128
PyTorch CUDA build: 12.8
torch.cuda.is_available(): True
GPU: NVIDIA GeForce RTX 4070
VRAM total: 11.99 GiB
VRAM free: 10.85 GiB
GPU matrix test: PASS; shape=(1024, 1024)
GPU result finite: True
```

### 7.2 依赖检查

```powershell
python -m pip check
```

结果：

```text
No broken requirements found.
```

### 7.3 单元测试

```powershell
python -m unittest discover -s tests -v
```

结果：

```text
test_config ... ok
test_de_formex_metadata ... ok
test_en_formex_metadata ... ok
test_formex_xml_classification ... ok
test_formex_zip_classification ... ok
test_html ... ok
test_html_classification ... ok
test_sha256 ... ok
test_xml ... ok

Ran 9 tests
OK
```

### 7.4 Stage 01 验收脚本

```powershell
python scripts/validate_stage01.py
```

结果：

```text
Config: ReguLens openai_compatible
API key configured: False
Manifest: PASS
Official Formex DE: PASS
Official Formex EN: PASS
Network: not re-requested; official CELLAR source URLs are preserved in manifest.
Environment/GPU checker exit code: 0

Stage 01 validation: PASS
```

该验收脚本主要对已下载的本地官方资料、Manifest、文件哈希、ZIP/XML 和 GPU 环境做验证；它不会重新请求旧的 EUR-Lex XML Notice 接口。

---

## 8. Stage 02 的输入约定与工作要求

Stage 02 建议命名：

**Legal Document Parsing & Bilingual Alignment**

### 8.1 输入文件

只从以下位置读取法规原始资料：

```text
data/raw/de/formex/CL2024R1689DE0010020.0001.xml
data/raw/de/formex/CL2024R1689DE0010020.0001.doc.xml

data/raw/en/formex/CL2024R1689EN0010010.0001.xml
data/raw/en/formex/CL2024R1689EN0010010.0001.doc.xml

data/raw/manifest.json
```

其中：

- `CONS.ACT` 主 XML 是整合后的法律正文解析入口。
- `DOC` 文件提供官方公报出版信息和正文文件关联元数据，应作为来源证据保留，但不要把它误当成整合正文。
- ZIP 文件保留为原始下载归档，不应被解析后的文件替代。

### 8.2 Stage 02 推荐任务

1. **结构勘察**：读取 DE / EN 的 `CONS.ACT`，统计实际 XML 标签、属性、嵌套关系及文本节点；先理解真实 Formex 结构，再设计解析器。
2. **结构化解析**：恢复法规的法律层级，至少识别 Article、Paragraph、Point、subpoint、Annex，以及实际 XML 中存在的 Title、Chapter、Section 等层级。
3. **稳定 ID**：为解析出的法律单元生成确定性 ID；同一输入重复解析时 ID 应稳定。
4. **双语对齐**：先根据 Article 编号、Annex 编号及结构路径建立候选对应关系，再检查 DE / EN 是否存在层级或内容差异；不要只按文本相似度强行对齐。
5. **数据模型**：每个法律单元保留 CELEX、法规名称、语言、语言版本、整合日期、Formex `PROD.SEQ`、Article / Paragraph / Point 编号、结构路径、原文、来源文件及 XML 定位信息。
6. **来源溯源**：每个结构化条款都必须能够回溯到原始 XML 文件及其节点/属性；后续检索结果和 Agent 引用必须保留该溯源信息。
7. **质量检查**：检查 Article / Annex 数量、空文本、重复 ID、层级缺失、双语未匹配项及解析前后文本覆盖情况。
8. **版本安全**：解析开始前读取 Manifest 并校验原始文件 SHA256；如哈希不匹配，应停止解析并报告，不得静默继续。

### 8.3 推荐的结构化法律单元字段

这是 Stage 02 的建议数据契约，不代表这些字段已经在 Stage 01 实现：

```json
{
  "chunk_id": "stable-deterministic-id",
  "celex": "02024R1689-20260727",
  "original_celex": "32024R1689",
  "regulation": "Regulation (EU) 2024/1689",
  "language": "en",
  "language_version": "001.001",
  "formex_prod_seq": "001.001.0",
  "consolidation_date": "2026-07-27",
  "unit_type": "paragraph",
  "article_number": "6",
  "paragraph_number": "1",
  "point_number": null,
  "annex_number": null,
  "structural_path": ["TITLE_I", "CHAPTER_II", "ARTICLE_6", "PARAGRAPH_1"],
  "text": "Original legal text...",
  "source_file": "data/raw/en/formex/CL2024R1689EN0010010.0001.xml",
  "source_xml_locator": "record actual XML node path / identifiers",
  "paired_chunk_id": null
}
```

字段可在 Stage 02 根据真实 Formex 结构调整。不要为了符合示例而虚构 XML 中不存在的编号或属性。`source_xml_locator` 必须记录真实可复现的节点定位方式。

### 8.4 双语对齐原则

- DE 和 EN 是同一法规的两个官方语言文本，但 Manifest 显示它们的语言版本生产元数据并不相同。
- 不得把 `001.002` 和 `001.001` 合并成一个虚构的共同版本号。
- 对齐键优先使用法规身份、Article / Annex 编号和结构路径。
- 对齐失败、结构不同或条款缺失时，保留未匹配状态；不要自动复制另一语言文本填补。
- 后续引用必须明确标注使用的是 DE 还是 EN 原文。

---

## 9. 技术方向与尚未实施的部分

以下是项目总设定中的后续方向，不属于 Stage 01 已完成内容：

| 模块 | 规划方向 | Stage 01 状态 |
|---|---|---|
| Agent orchestration | LangGraph | 未安装 / 未实现 |
| LangChain | 仅在确有价值时使用 | 未安装 / 未实现 |
| Dense embedding | `BAAI/bge-m3` | 未下载 / 未实现 |
| Sparse retrieval | BM25 | 未实现 |
| Fusion | RRF | 未实现 |
| Reranker | `BAAI/bge-reranker-v2-m3` | 未下载 / 未实现 |
| Vector index | 优先评估 FAISS CPU | 未安装 / 未实现 |
| LLM | 可配置 API 或 Ollama | 配置骨架已建立，尚未验证实际推理 |
| Web UI | 最终展示界面 | 未实现 |
| Evaluation | 真实检索 / 引用评测集 | 未实现 |
| Docker | 最终部署阶段 | 暂不使用 |

Windows 原生开发优先。若后续依赖在 Windows 上不兼容，先说明具体问题，再提出替代方案；不要直接要求迁移到 Docker 或 WSL。

---

## 10. 第二阶段开始时的操作清单

第二阶段对话或开发 Agent 应先检查仓库，不要直接重写 Stage 01：

```powershell
conda activate G:\AI\envs\regulens
# 在仓库根目录执行

git status --short
git log -1 --oneline
git ls-files data/raw

Get-Content .\requirements.txt
Get-Content .\data\raw\manifest.json

python -m pip check
python -m unittest discover -s tests -v
python scripts/validate_stage01.py
```

然后：

1. 只读检查 DE / EN 主 XML 的实际结构。
2. 生成 XML 标签和层级勘察报告。
3. 提出解析器设计和数据契约。
4. 用户确认后再实现 Stage 02。
5. 不擅自重构 `config/`、Stage 01 下载脚本或环境检查脚本。
6. 新增解析器、测试和数据输出时，使用独立模块和目录。
7. 每项测试必须实际运行；未运行的测试明确标记为未验证。
8. Stage 02 完成后输出 `docs/handoffs/stage_02.md`。

---

## 11. Stage 01 最终结论

截至 2026-12-09，ReguLens 已完成独立 Python / Conda 环境、RTX 4070 CUDA 验证、项目基础结构、LLM Provider 配置骨架、EUR-Lex / CELLAR 官方 DE 与 EN Formex 数据获取、SHA256 Manifest、9 项单元测试、本地验收脚本以及 Git 首次提交。

**Stage 01 核心技术验收：PASS。**

后续开始 Stage 02 时，应将本文件和 `data/raw/manifest.json` 作为交接依据。所有法规处理必须保留官方来源、语言版本和结构溯源；不得把尚未实现的检索、Agent、Reranker 或评测功能描述为已完成。
