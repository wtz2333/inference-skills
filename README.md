# Inference Skills

用于推理框架代码审查与通用闭环工程开发的个人技能集，面向任意推理框架（内置 **vLLM-Omni** 与 **vLLM-Omni Edge / omni-windows** 薄适配页）。日常审查从 `$inference-review` 开始，日常开发与重构从 `$inference-mode` 开始。

### 代码审查（`skills/review/`）

| 要回答的问题 | 技能 | 预期结果 |
| --- | --- | --- |
| 这次改动有什么实际问题？更新后还剩哪些？ | [`$inference-review`](skills/review/inference-review/SKILL.md) | 按影响排序的问题、修改行、触发条件、最小修复方向与验证范围 |
| 为什么要改公共层？几个 PR 能否独立交付？ | [`$inference-design-review`](skills/review/inference-design-review/SKILL.md) | 逐项说明省去修改的后果、可复用的入口、RFC 要求和缺口 |
| 这个测试能发现回归吗？精度和提速结论可信吗？ | [`$inference-evidence-review`](skills/review/inference-evidence-review/SKILL.md) | 找到执行的真实分支，区分已有证据与仍需补测的部分 |
| 怎么给作者写评论？回复解决了原问题吗？ | [`$inference-review-comments`](skills/review/inference-review-comments/SKILL.md) | 只处理选中的问题，给出简短英文草稿或复核最新回复 |

### 通用工程开发与验收（`skills/engineering/`）

采用“**通用六阶段闭环内核 + 自动仓库发现脚本 + 薄仓库适配页**”三层结构：`$inference-mode` 在 Phase 0 自动扫描目标仓库的 `AGENTS.md`、硬约束、`.claude/skills/` 与 `.agents/skills/` 以及门控命令，按阶段自动挂载仓库自有规范，避免跨仓库混用规则或跳过门控与独立复审：

| 维护任务 | 技能 | 预期结果 |
| --- | --- | --- |
| 六阶段闭环总入口（自动仓库发现、门控与独立审查） | [`$inference-mode`](skills/engineering/inference-mode/SKILL.md) | 驱动 Phase 0–6 闭环，自动挂载仓库技能与 `repo_gate.py`，修完必须重跑门控与复审 |
| 写代码前拆清公共层与平台适配层边界及 PR 顺序 | [`$inference-architect`](skills/engineering/inference-architect/SKILL.md) | 确定数据结构、签名、状态唯一归属与可独立回滚的多 PR 拆分方案 |
| 合入前超出 diff 追踪注册表、offloader、显存预算、全局状态与多硬件影响 | [`$inference-blast-radius`](skills/engineering/inference-blast-radius/SKILL.md) | 找出关键安全前提并按 5 级证据阶梯用真实代码运行证明 |
| 合并前按反向默认值、并发回退、死分支与文档归因并行挑刺 | [`$inference-interrogate`](skills/engineering/inference-interrogate/SKILL.md) | 独立子代理多视角破坏验证，仅保留经真实运行或确切源码证实的缺陷 |
| 自测延迟、吞吐、显存、算子微基准与精度对比 | [`$inference-benchmark-vet`](skills/engineering/inference-benchmark-vet/SKILL.md) | 通过七项核查把关瓶颈、同步、上限、复现与跨芯片边界 |
| 把重复出现的 review、CI 与跨硬件踩坑固化进防线 | [`$inference-correct`](skills/engineering/inference-correct/SKILL.md) | 按架构、门控脚本、CI 测试与经验文档层级消除根因并反向验证 |
| 为推理框架服务搭建可重复执行的真机验收手册 | [`$inference-verify`](skills/engineering/inference-verify/SKILL.md) | 生成并跑通覆盖零卡预检、启动、自检、驱动、留证与算力释放的验收技能 |

默认用中文报告，先检查设计，再追踪代码。只报告当前版本有依据的问题。发布评论和占用 GPU/NPU 算力卡均需要明确指令，审查本身保持只读。

## 三层通用工作流说明

- **通用内核**：`skills/engineering/inference-mode/references/{workflow.md,principles.md,worker.md}` 定义 Phase 0–6 闭环、工程原则与子代理首行必读契约。
- **自动发现与只读门控脚本**：`skills/engineering/inference-mode/scripts/repo_gate.py`
  - `discover --repo <路径>`：探测仓库画像（`vllm-omni` / `omni-windows` / `generic`）、入口规则、硬约束、内建技能清单与推荐门控命令。
  - `check --repo <路径> --base <基线>`：只读执行对应仓库的机械门控（不原地修改仓库文件），支持 `--branches ...` 对关联 PR 序列逐分支检查。
- **高频仓库薄适配页**：`skills/engineering/inference-mode/references/repos/{vllm-omni.md,omni-windows.md}`，记录仓库自动扫描易漏的隐含约束（例如 `vllm-omni` 的 SPDX/非 NPU 隔离/80 分独立审查，`omni-windows` 的远程 Dell 执行/禁建 worktree/禁触发 GitHub CI/Feature Bank 同步）。

## 使用

可以直接把上表中的本地 `SKILL.md` 路径交给助手。需要按名称调用时，在本仓库根目录执行以下命令，将全部技能链接到 Linux 上的 Codex 技能目录。已有同名文件或链接会保留。

```sh
(
    set -eu
    target="${CODEX_HOME:-$HOME/.codex}/skills"
    mkdir -p "$target"
    for source in "$PWD"/skills/*/*
    do
        test -f "$source/SKILL.md"
        link="$target/${source##*/}"
        if [ -e "$link" ] || [ -L "$link" ]
        then
            printf '保留已有路径 %s\n' "$link"
            continue
        fi
        ln -sT "$source" "$link"
    done
)
```

在 Antigravity 中，可在 `~/.gemini/config/skills.json` 的 `entries` 中登记本仓库的 `skills/review` 与 `skills/engineering` 目录，或将全部技能同步至 `~/.gemini/config/plugins/inference-skills/skills/`，保留 `SKILL.md` 和同目录的参考资料及脚本。审查远程 PR 时需要能读取目标仓库的 GitHub 工具或已登录的 `gh`。本地 diff 可以离线审查。

### 常用请求

> 用 $inference-mode 重构这个模块的硬件适配层，自动探测仓库规则与内建 skills，按六阶段闭环跑完门控与独立审查后再推送并同步 PR 正文。

> 用 $inference-review 审查这个 Draft PR。只看当前支持的模型和配置，重点检查取消后还有没有请求在等待。

> 用 $inference-design-review 对照 RFC 检查这两个 PR。逐项说明 registry、runner 和公共协议为什么需要修改，哪些改动可以放回模型内部。

> 用 $inference-evidence-review 看看这组数据能否证明端到端更快，以及测试是否真的运行了新的 CUDA 实现。

> 用 $inference-review-comments 复核作者对第二条的回复。如果问题仍然存在，给我一条简短英文行内评论草稿。

> 用 $inference-benchmark-vet 核查这组 910B4 离线与流式对比脚本，确认不存在未同步计时或噪声偏差。

## 按仓库和场景选择检查项

- [版本与差异](skills/review/inference-review/references/snapshot.md)涵盖 PR 的实际基线、工作区、增量复审和过期行号。
- [vLLM-Omni](skills/review/inference-review/references/omni.md)从用户入口追到模型、调度、跨阶段传输和输出。涉及交互时进一步检查[背压与取消时序](skills/review/inference-review/references/streaming.md)。
- [Edge](skills/review/inference-review/references/edge.md)对应 `IndigoTan/omni-windows`，从 Windows HTTP 服务追到 Rust 控制器和 Python worker，分别核对预算、进程退出、Feature Bank 与目标机器验收。

例如，怀疑取消请求会让同批其他请求崩溃时，先查是否允许多个请求进入同一批次，再查取消后是否仍会调用 runner。如果批次只能容纳一个请求，且空批次会直接返回，就排除这条假设，单独核对等待者能否退出、额度是否归还。

## 维护

技能按 `skills/<类别>/<技能名>/SKILL.md` 组织。当前类别为 `review` 和 `engineering`。后续优化技能放入 `skills/optimization/`，沿用同一结构。名称在整个仓库中保持唯一。把专项资料放在技能自己的 `references/` 中，从入口按需链接，便于单独安装。新技能也要加入上方索引。

在仓库根目录运行 `uv run tools/check_skills.py`。检查工具自动发现各类别，核对目录名、技能描述、Codex 调用名、索引和本地参考链接。首次运行由 uv 准备检查依赖。修改审查规则后，再用一个实际缺陷和一个受配置限制的反例试用，检查能否说明依据并排除误报。

## 参考

目录与使用示例参考 [BBuf 的 AI Infra 技能集](https://github.com/BBuf/AI-Infra-Auto-Driven-SKILLS)。按阶段核对输入和输出的方法参考 [SGLang 的多模态一致性检查](https://github.com/sgl-project/sglang/blob/main/.agents/skills/processor-mm-parity/SKILL.md)。计时范围与正确性检查参考 [vLLM 的 kernel microbenchmark](https://github.com/vllm-project/vllm/blob/main/.agents/skills/kernel-microbenchmark/SKILL.md)。PR 版本、模块职责和复审流程参考 [vLLM-Omni 的 review-pr](https://github.com/vllm-project/vllm-omni/blob/main/.claude/skills/review-pr/SKILL.md)。`skills/engineering/` 中的工程工作流、核心原则、影响面实证、对抗式审查、性能核查、错误固化与验收技能构建方法改编自 [cursor/plugins/pstack](https://github.com/cursor/plugins/tree/main/pstack)（MIT License，完整声明见 [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md)）。具体行为以待审版本的代码、规则和测试为准。
