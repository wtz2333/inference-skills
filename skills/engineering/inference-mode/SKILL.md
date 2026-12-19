---
name: inference-mode
description: "面向 vLLM-Omni 与 vLLM-Omni Edge（omni-windows）日常维护与开发的个人工程工作模式。涵盖多阶段 omni、diffusion、full-duplex、多硬件适配与重构排错，衔接仓库 docs/design/index.md、lessons.md 与 .claude/skills/，强调最小改动、真机实证与精炼表达。"
---

# vLLM-Omni 工程工作模式

用于日常维护和开发 **vLLM-Omni** 及 **vLLM-Omni Edge**（新特性实现、跨硬件重构、缺陷排查、性能优化与合入前自检）。动手前先查目标仓库的 `AGENTS.md`、`docs/design/index.md`（子系统归属页）和 `docs/contributing/ci/lessons.md`（避免重犯 L001–L006），先确定最小可验证改动再编码。

## 按维护场景路由技能

| 维护场景 | 选用技能 | 与仓库技能的配合 |
| --- | --- | --- |
| 模块拆分、去除跨层开关、多 PR 规划 | `$inference-architect` | 评审既有 PR 公共层用 `$inference-design-review`；全局瘦身配合仓库 `find-simplifications` |
| 评估改动对注册表、多卡通信、流式或异构硬件的影响 | `$inference-blast-radius` | 动 `vllm_omni/platforms/`、公共配置或分布式代码前优先执行 |
| 重要改动合并前多视角挑刺与复现验证 | `$inference-interrogate` | 常规 PR 审查仍走 `$inference-review` 与仓库 `review-pr` / `precheck-pr` |
| 自测算子/端到端延迟、吞吐、显存或精度对比 | `$inference-benchmark-vet` | 性能调优配合仓库 `omni-perf-opt` / `diffusion-perf-opt`；审查他人数据用 `$inference-evidence-review` |
| 归类反复出现的 CI/review 问题并沉淀防线 | `$inference-correct` | 联动 `docs/contributing/ci/lessons.md` 与 Buildkite L1–L4 测试门禁 |
| 搭建可重复执行的真机/真实服务验收手册 | `$inference-verify` | 单元测试分级与 Buildkite 接入配合仓库 `vllm-omni-test` |
| 跨多阶段重构、大型迁移或长周期硬件实验 | [多阶段实验与决策记录](references/workflow.md) | 按单步实验推进，每步独立留证 |

模型专项接入与升级（`add-diffusion-model`、`add-omni-model`、`add-tts-model`、`add-fullduplex-model`、`vllm-omni-npu-model-runner-upgrade`、`quantization`、`add-recipe`）直接调用 `vLLM-Omni` 仓库自带技能，本技能集负责把关边界、实证和工程纪律。

## 核心维护原则

关键取舍时查阅 [核心工程原则](references/principles.md)，只引用本轮实际阅读并指导决策的条款：

- **最小改动与先减后增**：优先删除死代码、跨层总开关和多余中间层，再实现目标；不把单模型或单芯片逻辑泄漏进 `vllm_omni/entrypoints/`、`engine/` 或通用模型前向。
- **硬件与路径实证**：严格遵循 `lessons.md` L002/L003，证据必须匹配改动、模型、路径、负载、版本和真实芯片型号，不得用 910B2 替代 910B4，也不得用模拟分支替代真机验收。
- **算力与环境纪律**：遵循本机全局 `AGENTS.md`，运行前核对 Conda Python 的 `__file__` 与版本；在 `/data/wtz2333/worktree/<仓库>/<任务>` 隔离多任务；共享 GPU 走 `gpu run`，Ascend NPU 准备走 `--npus 0`，实际占卡前须有用户明确指令并在结束后核对释放。
- **行为导向验证与简洁交付**：修改后运行受影响测试并如实报告验证范围和未覆盖硬件；直接说明动作、对象、文件位置和结果，省略模板总起与空洞修饰。

## 并发与子代理约束

- 并行调研或独立审查通过客户端原生子代理（如 Antigravity 的 `invoke_subagent`）分发，主会话只保留汇总结论与证据指针；多代理写代码各自使用独立 Git worktree。
- 子代理模型默认沿用当前会话模型或本机规则配置，不硬编码特定客户端的私有模型名称。
