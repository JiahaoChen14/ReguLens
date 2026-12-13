"""Local Stage 10 C console. Run from the project root with python -m evaluation.cli."""
from contextlib import closing
from datetime import datetime
from time import perf_counter

import httpx

from . import baseline as base
from .efficiency import per_case
from regulens.structural_chunks import structural_index_config

RUNS = base.ROOT / "evaluation/runs"


def available_models():
    with httpx.Client(base_url=base.OLLAMA, trust_env=False, timeout=15) as client:
        tags = client.get("/api/tags").raise_for_status().json()["models"]
        names = []
        for tag in tags:
            name = tag["name"]
            if "deepseek" in name.lower() or tag.get("remote_host"):
                continue
            info = client.post("/api/show", json={"model": name}).raise_for_status().json()
            if "completion" in info.get("capabilities", []) and not info.get("remote_host"):
                names.append(name)
        return sorted(names, key=lambda name: (name != base.MODEL, name))


def profiles():
    print("正在检查模型指纹与双索引…", flush=True)
    directory = base.ROOT / "config"
    for path in [directory / "retrieval.toml", *sorted((directory / "profiles").glob("*.toml"))]:
        try:
            config = base.stage10_c(base.load_retrieval_config(path))
            with base.Retriever(config) as retriever:
                indexes = retriever.validate_indexes()
            print(path.stem, *indexes)
            yield path.stem, config
        except Exception as exc:
            print(f"{path.name} 不可用，检查模型、快照和 Qdrant 索引。{exc}")


def choose(options):
    if not options:
        print("没有可用选项。")
        return None
    for i, name in enumerate(options, 1):
        print(f"  {i}. {name}")
    key = input("选择编号（回车取消）> ").strip()
    if key in map(str, range(1, len(options) + 1)):
        return options[int(key) - 1]


def display(row):
    state = row.get("agent") or {}
    usage = state.get("token_usage", {})
    latency = row.get("agent_wall_ms")
    elapsed = f"{latency / 1000:.2f} s" if latency is not None else "n/a"
    print(state.get("answer") or row.get("errors") or "无可发布回答")
    print(f"状态 {state.get('status', 'error')} | 引用 {len(state.get('citations') or [])} | "
          f"Tokens 输入/输出 {usage.get('input')}/{usage.get('output')} "
          f"(已报告 {usage.get('reported_calls', 0)} 次) | LLM Calls {state.get('llm_calls')} | "
          f"Latency {elapsed}")


def run_folder(prefix):
    return RUNS / (prefix + datetime.now().strftime("%Y%m%d_%H%M%S_%f"))


def ask(question, name, config):
    print("正在检查模型和索引，随后运行完整 Agent…", flush=True)
    service = base.installed(name)
    budget = base.AgentConfig()
    with base.Retriever(config) as retriever, closing(base.ObservedModel("ollama", base.OLLAMA, name)) as model:
        retriever.validate_indexes()
        corpus = retriever.corpus
        manifest = base.provenance(config, corpus, budget, model, "hybrid_rerank", base.STAGES, [10])
        manifest.update(profile="stage10-c", strategy="E", ollama=service, kind="custom",
                        model_options=base.MODEL_OPTIONS,
                        started_at=datetime.now().astimezone().isoformat())
        manifest["agent_model"]["model_digest"] = service["models"][name]
        agent = base.ReguLensAgent(retriever, model, config=budget, evidence=base.SnapshotEvidence(corpus.path))
        model.checkpoints = []
        folder = run_folder("custom/ask_")
        folder.mkdir(parents=True, exist_ok=False)
        print("记录目录", folder, flush=True)
        row = dict(question=question, errors={}, coverage_inputs=model.checkpoints)
        start = perf_counter()
        try:
            row["agent"] = agent.invoke(question, strategy="E")
        except Exception as exc:
            row["errors"]["agent"] = type(exc).__name__
            raise
        finally:
            row["agent_wall_ms"] = round((perf_counter() - start) * 1000, 2)
            row["efficiency"] = per_case(row, legacy=False)
            base.write_json(folder / "result.json", row)
            manifest["result_sha256"] = base.hash_file(folder / "result.json")
            base.write_json(folder / "manifest.json", manifest)
        display(row)


def dev(ids, name, config):
    corpus = base.Corpus.active()
    chunks = {c["chunk_id"]: c for c in corpus.chunks()}
    cases = base.select(base.load_cases(chunks), "dev", ids)
    folder = run_folder("dev_")
    print("Dev", len(cases), "题，记录目录", folder, flush=True)
    base.capture(folder, cases, corpus, chunks, model_name=name, config=config, on_result=display)
    if base.report(folder, corpus, chunks, cases, prepare=True):
        print("部分题目运行出错，请检查 observations。")
    print("Python 报告", folder / "codex/python/summary.md", "（Codex 语义评分待评）")


def label(config):
    return f"{config.embedding.name} | {config.collection} + {structural_index_config(config).collection}"


def main():
    name = base.MODEL
    config = base.stage10_c(base.load_retrieval_config())
    while True:
        print(f"\nReguLens · Stage 10 C / E · {name}\n{label(config)}")
        action = input("1 Agent LLM   2 Embedding / 索引   3 Dev Benchmark   4 自定义问题   0 退出\n> ").strip()
        try:
            if action == "0":
                return
            if action == "1":
                name = choose(available_models()) or name
            elif action == "2":
                choices = {f"{key} · {label(value)}": value for key, value in profiles()}
                config = choices.get(choose(list(choices)), config)
            elif action == "3":
                selection = input("输入 all 跑全部 Dev，或输入 Dev ID（空格分隔，回车取消）> ").strip()
                if selection:
                    dev([] if selection == "all" else selection.split(), name, config)
            elif action == "4":
                question = input("问题（回车取消）> ").strip()
                if question:
                    ask(question, name, config)
        except EOFError:
            return
        except Exception as exc:
            print(f"运行失败 [{type(exc).__name__}] {exc}")


if __name__ == "__main__":
    try:
        main()
    except (EOFError, KeyboardInterrupt):
        print("\n已退出。")
