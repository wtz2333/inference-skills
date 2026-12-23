---
name: inference-mode
description: "面向任意推理框架（内置 vLLM-Omni 与 vLLM-Omni Edge/omni-windows 薄适配页）的通用六阶段闭环工程工作模式。启动时自动探测仓库规则、内建 skills 与机械门控，依次完成契约、减法设计、实现、只读门控、新鲜独立审查、真机验证与复盘沉淀。"
---

# 推理框架通用闭环工程工作模式

用于推理框架的代码开发、跨硬件重构、缺陷修复与关联 PR 维护。采用“**通用内核 + 自动仓库发现 + 薄仓库适配页**”三层结构：进入任何仓库时先自动采纳该仓库的规则、技能与硬约束，再按固定六阶段闭环执行，避免跨仓库混用规则或跳过门控与复审。

## 三层结构与参考文件

- **通用内核**：[六阶段闭环开发流程](references/workflow.md)、[核心工程原则](references/principles.md)、[子代理执行契约](references/worker.md)
- **自动发现与只读门控脚本**：`scripts/repo_gate.py`（`discover` 探测仓库画像与内建 skills，`check` 执行只读机械门控与关联分支校验）
- **高频仓库薄适配页**：[vLLM-Omni](references/repos/vllm-omni.md)、[vLLM-Omni Edge（omni-windows）](references/repos/omni-windows.md)

## 六阶段闭环总览

1. **Phase 0（探测与定契约）**：运行 `python <本技能目录>/scripts/repo_gate.py discover --repo <仓库路径>`，读取仓库 `AGENTS.md` / 设计索引 / 历史教训及命中的薄适配页，提取仓库硬约束（优先级高于通用默认）并按阶段挂载 `.claude/skills/` 与 `.agents/skills/`。
2. **Phase 1（边界与减法设计）**：调用 `$inference-architect` 与仓库边界文档，先列出可删的跨层开关、芯片特判和重复包装，再定最小增量。
3. **Phase 2（最小实现与减法自检）**：按仓库隔离要求实施，调用挂载的简化技能并检查 `git diff --stat`、死分支与注释归因依据。
4. **Phase 3（机械门控）**：运行 `repo_gate.py check --repo <仓库路径> --base <基线>`（关联多 PR 时加 `--branches ...` 逐分支验证）。失败退回 Phase 2，禁止跳过。
5. **Phase 4（对抗式独立审查）**：派发未参与编码的新鲜独立子代理，首行要求读 [worker.md](references/worker.md)，联合执行挂载的仓库自有审查与评分规范、`$inference-blast-radius` 与 `$inference-interrogate` 五个对抗切面。**只要为修复意见改了代码，必须重跑 Phase 3 与复审。**
6. **Phase 5–6（验证交付与复盘沉淀）**：按仓库允许的验证面完成实证（严禁跨芯片替代），同步更新全部受影响 PR 正文/SHA/Test Plan/台账与允许的 CI 核查；完成后用 `$inference-correct` 将漏检沉淀进门控脚本或反例清单。

## 按维护场景路由技能

| 维护场景 | 选用技能 | 自动采纳方式 |
| --- | --- | --- |
| 模块拆分、去除跨层开关、多 PR 规划 | `$inference-architect` | 配合仓库设计索引与边界检查文档 |
| 追踪注册表、offloader、显存预算、多卡与全局状态 | `$inference-blast-radius` | 动平台层、公共配置、共享后端前必查 |
| 合并前多视角对抗挑刺与复现验证 | `$inference-interrogate` | 与仓库 `review-pr` / 评分规范并跑 |
| 自测延迟、吞吐、显存或精度对比 | `$inference-benchmark-vet` | 配合仓库性能工具与真实芯片核对 |
| 搭建可重复执行的真机/真实服务验收手册 | `$inference-verify` | 配合仓库验收脚本与测试分级 |
| 归类反复出现的 CI/review 问题并固化防线 | `$inference-correct` | 通用问题进本技能集，仓库问题进目标仓 |
| 只读审查他人 PR 或草拟英文评论 | `$inference-review` / `$inference-design-review` / `$inference-evidence-review` / `$inference-review-comments` | 保持只读，不主动改写代码 |

## 并发与子代理约束

- 并行调研或独立审查通过客户端原生子代理（如 Antigravity 的 `invoke_subagent`）分发，提示词首行必须指向 [worker.md](references/worker.md)。
- 写代码隔离方式服从 Phase 0 仓库硬约束：允许新建 worktree 的仓库用 `D:\worktree\<仓库>\<任务>`（Windows）或 `/data/wtz2333/worktree/<仓库>/<任务>`（Linux）；禁用仓库（如 `omni-windows`）在已有检出中按其约定隔离。
- 子代理模型默认沿用当前会话模型或本机规则配置，不硬编码特定客户端的私有模型名称。
