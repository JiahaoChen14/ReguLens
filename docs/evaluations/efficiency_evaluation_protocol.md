# Efficiency · Active

- Input / Output Tokens 使用每次调用提供方 usage，记录模型版本、tokenizer 名称和修订、计量来源及方向覆盖率。缺 tokenizer 写 unknown，离线估算单列，禁止跨 tokenizer 直接当同一成本。Total 只对双向齐备的调用求和；完整题均值与部分已报量分开。
- Context Token Usage 对实际请求的证据部分按冻结序列化及生成 tokenizer 单独计数，逐尝试和合计并报。区分检索正文预算、完整输入、缓存命中及推理 token。
- LLM Calls / Retriever Calls 为图内实际请求总数及题均，含真实重试。缓存复用、逻辑查询预算、独立检索、审核及回放开销分别报告。
- P50/P95 用 Agent.invoke 原墙钟毫秒升序第 ceil(p×n) 项。Node-level Latency 按节点的实际访问计 n、均值和同法分位数。并行耗时不直接相加。报告硬件、并发、冷启动、失败和有效计时覆盖。
- Retry Rate 分 schema 二次调用 / 初次结构化调用，重复生成题 / 尝试生成题，有改写题 / 到达检索题。触发 correct 与真正发起检索分开。复用 [12.2A 实现](../../evaluation/efficiency.py)，缺失不补零。
