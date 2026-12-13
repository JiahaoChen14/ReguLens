# Stage 12.3 · Active · Benchmark 来源与评价重整

[评价入口](../evaluations/README.md) · [来源](../evaluations/benchmark_provenance.md) · [法律审计](../evaluations/legal_version_audit.md) · [分组](../evaluations/benchmark_design.md) · [双语协议](../evaluations/bilingual_evaluation_protocol.md) · [逐题表](../../evaluation/datasets/candidate/v2/table.md)

## 已完成

本地总设定、架构、Stage 10–12.2C 与上游 checkout 核对完毕。上游123组，选取22+0+8组，旧版37+0+9行。46条参考均中文。原答55组在题问范围兼容，46组需补、8组题意不定、1组待查、1组被替换、10组外部信息、2组可更新为有边界的回答。s15 上游陈旧而 Test 双轨已经补日期。m04 和 m12 未入这30组。第99(6a)对 m11 的影响在 draft.3 仍需补。

发现10个标为可检索但来自已删区间的片段，详见 [deleted.jsonl](../../evaluation/datasets/candidate/v2/deleted.jsonl)。未动语料、索引、Agent、生产配置、Gold、冻结结果，未运行历史实验、12.2D 或模型端点。仅使用本会话做语言和法律分析。中文复读同源，未获独立验证。审查不构成法律意见。

## 文件与验收

- [Candidate V2](../../evaluation/datasets/candidate/v2/) 下 review.psv 每行按 ID、法源键、审查码、影响与建议、译问、译答排列，revisions.psv 为 ID、修订英文、修订中文。两者为本会话撰写的审核输入。build.py 仅处理和验证数据，生成 audit、evidence、candidate、tracks、checks、deleted、history、review_queue、table、manifest。123组原译、33组另存修订和246条拟议语言轨。新增轨不代表已实测。
- contract.py、interfaces.json、test_contract.py 提供独立离线文件契约和部分答案指标复算。旧评分器与 V2 隔离。文档、根入口和 AGENTS.md 指向新协议，.gitignore 只放行十份新规范，历史评测产物保留原策略。
- 使用已有 ReguLens Python 3.11 和 Pydantic，无需安装。仓库根运行下列命令，默认按字节对照派生文件与 manifest。须有本地原英文 XML、活动快照、两版 Gold；跨机迁移保持清单中的原始字节。构建选项 --build 仅用于新候选工作副本，不能覆盖已冻结版本。

```powershell
$py = 'G:/AI/envs/regulens/python.exe'
& $py -B -X utf8 evaluation/datasets/candidate/v2/build.py
& $py -B -X utf8 evaluation/datasets/candidate/v2/test_contract.py -v
```

验证三份上游哈希、92 段引文规范化定位、旧版 59 项摘录与 XML 定位、25 行 Test 字节、题组划分、翻译规则和快照身份。4 个离线合成测试覆盖复算、缺失/失败/不确定、错绑/缺项/未知法源、部分支持。未跑全仓测试或真实模型，未产生正式分数。

## 后续边界

Stage 12.4 计划，尚未执行。先核对被删片段及混合区间，完善必要、辅助、等价证据和目标依赖，按新版本锁定 Dev 与 Test，处理跨集重合及旧实验曝光。s07、x60、x73 等保持诊断直至限定清楚。完成 V2 适配、逐项引用关系和工作流标签校验、分层汇总及缺审报告，再做获准的 Dev 采集与保存式独立复核。冻结规则后才考虑 Test。禁止向旧数据写签核或覆盖历史答案。
