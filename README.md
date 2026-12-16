# Inference Skills

用于推理框架代码审查的个人技能集，主要面向 **vLLM-Omni** 和 **vLLM-Omni Edge for Windows**。日常审查从 `$inference-review` 开始，给出 PR 链接、本地分支、提交或工作区范围即可。

| 要回答的问题 | 技能 | 预期结果 |
| --- | --- | --- |
| 这次改动有什么实际问题？更新后还剩哪些？ | [`$inference-review`](skills/review/inference-review/SKILL.md) | 按影响排序的问题、修改行、触发条件、最小修复方向与验证范围 |
| 为什么要改公共层？几个 PR 能否独立交付？ | [`$inference-design-review`](skills/review/inference-design-review/SKILL.md) | 逐项说明省去修改的后果、可复用的入口、RFC 要求和缺口 |
| 这个测试能发现回归吗？精度和提速结论可信吗？ | [`$inference-evidence-review`](skills/review/inference-evidence-review/SKILL.md) | 找到执行的真实分支，区分已有证据与仍需补测的部分 |
| 怎么给作者写评论？回复解决了原问题吗？ | [`$inference-review-comments`](skills/review/inference-review-comments/SKILL.md) | 只处理选中的问题，给出简短英文草稿或复核最新回复 |

默认用中文报告，先检查设计，再追踪代码。只报告当前版本有依据的问题。发布评论需要明确指令，审查本身保持只读。

## 使用

可以直接把上表中的本地 `SKILL.md` 路径交给助手。需要按名称调用时，在本仓库根目录执行以下命令，将四个技能链接到 Linux 上的 Codex 技能目录。已有同名文件或链接会保留。

```sh
(
    set -eu
    target="${CODEX_HOME:-$HOME/.codex}/skills"
    mkdir -p "$target"
    for source in "$PWD"/skills/review/*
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

在其他客户端，将所需技能的整个目录复制到客户端识别的技能目录，保留 `SKILL.md` 和同目录的参考资料。审查远程 PR 时需要能读取目标仓库的 GitHub 工具或已登录的 `gh`。本地 diff 可以离线审查。

### 常用请求

> 用 $inference-review 审查这个 Draft PR。只看当前支持的模型和配置，重点检查取消后还有没有请求在等待。

> 用 $inference-design-review 对照 RFC 检查这两个 PR。逐项说明 registry、runner 和公共协议为什么需要修改，哪些改动可以放回模型内部。

> 用 $inference-evidence-review 看看这组数据能否证明端到端更快，以及测试是否真的运行了新的 CUDA 实现。

> 用 $inference-review-comments 复核作者对第二条的回复。如果问题仍然存在，给我一条简短英文行内评论草稿。

## 按仓库和场景选择检查项

- [版本与差异](skills/review/inference-review/references/snapshot.md)涵盖 PR 的实际基线、工作区、增量复审和过期行号。
- [vLLM-Omni](skills/review/inference-review/references/omni.md)从用户入口追到模型、调度、跨阶段传输和输出。涉及交互时进一步检查[背压与取消时序](skills/review/inference-review/references/streaming.md)。
- [Edge](skills/review/inference-review/references/edge.md)对应 `IndigoTan/omni-windows`，从 Windows HTTP 服务追到 Rust 控制器和 Python worker，分别核对预算、进程退出、Feature Bank 与目标机器验收。

例如，怀疑取消请求会让同批其他请求崩溃时，先查是否允许多个请求进入同一批次，再查取消后是否仍会调用 runner。如果批次只能容纳一个请求，且空批次会直接返回，就排除这条假设，单独核对等待者能否退出、额度是否归还。

## 维护

技能按 `skills/<类别>/<技能名>/SKILL.md` 组织。当前类别为 `review`。后续优化技能放入 `skills/optimization/`，沿用同一结构。名称在整个仓库中保持唯一。把专项资料放在技能自己的 `references/` 中，从入口按需链接，便于单独安装。新技能也要加入上方索引。

在仓库根目录运行 `uv run tools/check_skills.py`。检查工具自动发现各类别，核对目录名、技能描述、Codex 调用名、索引和本地参考链接。首次运行由 uv 准备检查依赖。修改审查规则后，再用一个实际缺陷和一个受配置限制的反例试用，检查能否说明依据并排除误报。

## 参考

目录与使用示例参考 [BBuf 的 AI Infra 技能集](https://github.com/BBuf/AI-Infra-Auto-Driven-SKILLS)。按阶段核对输入和输出的方法参考 [SGLang 的多模态一致性检查](https://github.com/sgl-project/sglang/blob/main/.agents/skills/processor-mm-parity/SKILL.md)。计时范围与正确性检查参考 [vLLM 的 kernel microbenchmark](https://github.com/vllm-project/vllm/blob/main/.agents/skills/kernel-microbenchmark/SKILL.md)。PR 版本、模块职责和复审流程参考 [vLLM-Omni 的 review-pr](https://github.com/vllm-project/vllm-omni/blob/main/.claude/skills/review-pr/SKILL.md)。具体行为以待审版本的代码、规则和测试为准。
