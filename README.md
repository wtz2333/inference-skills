# Inference Skills

面向推理框架的个人技能集。审查 PR 或本地改动从 `$inference-review` 开始，开发和重构从 `$inference-mode` 开始。vLLM-Omni 和 Edge 提供可选的专项参考，其他项目可直接按本仓库的通用流程使用。

## 选择技能

| 要回答的问题 | 技能 | 预期结果 |
| --- | --- | --- |
| 这次改动有什么实际问题？更新后还剩哪些？ | [`$inference-review`](skills/review/inference-review/SKILL.md) | 按影响排序的问题、修改行、触发条件、最小修复方向与验证范围 |
| 为什么要改公共层？几个 PR 能否独立交付？ | [`$inference-design-review`](skills/review/inference-design-review/SKILL.md) | 逐项说明省去修改的后果、可复用的入口、RFC 要求和缺口 |
| 这个测试能发现回归吗？精度和提速结论可信吗？ | [`$inference-evidence-review`](skills/review/inference-evidence-review/SKILL.md) | 找到执行的真实分支，区分已有证据与仍需补测的部分 |
| 怎么给作者写评论？回复解决了原问题吗？ | [`$inference-review-comments`](skills/review/inference-review-comments/SKILL.md) | 只处理选中的问题，给出简短英文草稿或复核最新回复 |
| 实现、修复或重构需要哪些检查？ | [`$inference-mode`](skills/engineering/inference-mode/SKILL.md) | 根据用户目标、仓库规则和风险确定交付条件 |
| 实现前如何拆分接口和多个 PR？ | [`$inference-architect`](skills/engineering/inference-architect/SKILL.md) | 数据结构、状态归属、依赖顺序与验收方式 |
| 哪些未修改的调用方会受影响？ | [`$inference-blast-radius`](skills/engineering/inference-blast-radius/SKILL.md) | 按代码路径追踪资源、全局状态、多卡和跨平台风险 |
| 如何反证高风险假设？ | [`$inference-interrogate`](skills/engineering/inference-interrogate/SKILL.md) | 已实测与源码已证实的问题、尚待验证的部分 |
| 自测数据能否支持策略变更？ | [`$inference-benchmark-vet`](skills/engineering/inference-benchmark-vet/SKILL.md) | 分开判断测量、归因与可推广范围 |
| 怎样避免同类缺陷再次出现？ | [`$inference-correct`](skills/engineering/inference-correct/SKILL.md) | 选择防护措施并用反例检验 |
| 如何验收模型或真实服务？ | [`$inference-verify`](skills/engineering/inference-verify/SKILL.md) | 编写验收手册，或按授权运行并留存证据 |

**在实际权限与安全边界内，我当前的明确指令优先于 skill 里的默认指令。** 保留项目已生效的业务约束、接口与输出要求。默认用中文报告，审查只读。对外发布、删除、付款、共享算力和不可逆操作需要有相应授权。保护密钥、凭据、私有记录与现有修改。

## 按场景使用

> 用 $inference-review 复审这个 PR。只看现有模型和配置能触发的问题，重点查取消后仍在等待的请求。

> 用 $inference-mode 修复指定模块的参数校验，给出能捕获这次回归的测试。

> 用 $inference-benchmark-vet 核对这组实验的重复性、计时范围和生成质量。只分析已有结果。

> 用 $inference-review-comments 复核作者对第二条的回复，仍有问题时给出简短英文行内评论草稿。

局部修改按实际影响验证。高风险改动、提交 PR 前或用户明确要求时安排独立复审，同时遵守项目额外要求。实验重复次数由方案、波动和所需精度决定。缺少硬件时明确实测边界。

### 仓库参考

- [开发与验收](skills/engineering/inference-mode/references/workflow.md)说明如何识别规则来源、选择检查和验证关联分支。项目名称只帮助寻找参考资料。评分要求、版权声明、工作区、执行主机和 CI 约束以目标版本及实际环境为准。
- [版本与差异](skills/review/inference-review/references/snapshot.md)涵盖 PR、工作区和增量复审。[多阶段推理](skills/review/inference-review/references/omni.md)、[流式交互](skills/review/inference-review/references/streaming.md)和 [Windows 服务](skills/review/inference-review/references/edge.md)提供故障案例和定位线索。

## 安装

可直接指定本地 `SKILL.md` 路径。在本仓库根目录执行以下命令，可将各技能链接到 Linux 上的 Codex 技能目录。已有同名文件和链接会保留。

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

其他客户端可以分别登记 `skills/review` 与 `skills/engineering`，或复制单个技能的完整目录，保留同目录的参考资料和脚本。本地 diff 可以离线审查。远程 PR 需要能读取对应仓库的 GitHub 工具或已登录的 `gh`。

## 新环境的 Codex 全局说明

[AGENTS.md 模板](templates/AGENTS.template.md) 用于补充机器、算力调度、运行环境与存储信息。每台机器单独维护自己的副本。安装技能不会改动全局说明。项目规范留在目标仓库，开发和审查流程由技能提供。

在新环境中打开本仓库，可以直接把下面这段交给 Codex。

> 请参照 `templates/AGENTS.template.md` 补充本机的全局 `AGENTS.md`。使用 `CODEX_HOME` 指定的目录，未设置时使用 `~/.codex`。先只读核对本机可确认的信息，不读取凭据、不连接远端、不申请算力。已有文件先备份，只补充缺失项，保留原有内容。遇到符号链接或已有 `AGENTS.override.md` 时，先说明实际生效位置，给出补充草稿。无法确认或与现有记录冲突的项目单独列出，不猜测、不写入占位符。只修改本机副本，完成后说明写入位置和仍需确认的项目。

也可以在新机器上从仓库根目录复制空白模板，再编辑本机副本。Codex 优先读取同目录下非空的 `AGENTS.override.md`。以下 Linux 命令遇到任一已有文件或符号链接都会保留原状。

```bash
(
    set -eu
    directory="${CODEX_HOME:-$HOME/.codex}"
    for file in "$directory/AGENTS.override.md" "$directory/AGENTS.md"
    do
        if [ -e "$file" ] || [ -L "$file" ]
        then
            printf '保留已有文件 %s，请对照模板补充缺失项。\n' "$file"
            exit 0
        fi
    done
    mkdir -p "$directory"
    cp -n templates/AGENTS.template.md "$directory/AGENTS.md"
)
```

### 完整全局规则模板

如需同时同步通用工作规范与环境配置占位块，可使用脱敏后的完整模板 [templates/AGENTS.md](templates/AGENTS.md)（与仅记录机器资源信息的 `templates/AGENTS.template.md` 分工互补）：前半部分涵盖语言表达、任务处理、设计与依赖、文件操作、本机与远程执行边界、算力与远程安全、错误处理、测试与交付要求；后半部分为待填写的新环境配置占位块。搭建新环境时，将模板复制到目标客户端的全局规则位置（例如 `~/.gemini/config/AGENTS.md`、`~/.codex/AGENTS.md` 或 `~/.claude/CLAUDE.md`），再按实际主机、路径与环境填写末尾的 `## 本机与远程环境配置（按新环境填写）` 小节。

## 使用检查脚本

[repo_gate.py](skills/engineering/inference-mode/scripts/repo_gate.py) 会列出当前版本可找到的规则文件、技能、pre-commit 配置和候选命令。阅读适用文件后判断哪些要求真正生效。未知项目可以用相同命令。

```bash
gate=skills/engineering/inference-mode/scripts/repo_gate.py
uv run "$gate" discover --repo "$repo" --head "$head"
uv run "$gate" check --repo "$repo" --base "$base" --head "$head" --format json
```

`repo` 是目标仓库根目录，`base` 与 `head` 是 Git 引用。省略 `--head` 时包含当前工作区。有关联依赖时用 `--base "$base" --branches "$first" "$second"` 按顺序检查每个版本。未指定基线时，工作区有修改就检查本地差异，否则比较当前提交与其第一父提交。

- **默认只检查 Git 并列出未运行项。** 按配置或 `--dco` 核查签署。先确认工具、参数、项目隔离要求和代码可信性。禁止额外检出时，使用静态结果并在允许的环境另行执行项目检查。
- **加 `--run` 会执行目标项目代码。** 在临时 Git 副本中运行候选命令，包括原生 pre-commit、配置的 Ruff、独立 `tools/check_*.py`、Cargo workspace 和结构测试。临时副本隔离普通文件写入，无法隔离网络、凭据或设备。仅在可信且有权限的环境中使用。原生工具需要可用的运行环境，启动时可能安装依赖。
- 用可重复的 `--only` 选择适用项目，例如 `--run --only pre-commit`。通过 `--pytest-args` 指定额外测试时，子进程会禁用设备后端自动加载。只报告实际检查的项目，仍须核实未自动发现的业务要求、CI 和真机验收。
- 退出码 1 表示失败。缺少工具或未执行的检查会显示 `INCOMPLETE` 并返回 2。显式使用 `--allow-missing-tools` 时只有缺失工具可放宽退出码。限定范围后其他项标为 `OUT_OF_SCOPE`，结果为 `PARTIAL` 时只代表所选检查成功。`PASS` 仅代表本次覆盖到的检查通过。

## 维护

技能按 `skills/<类别>/<技能名>/SKILL.md` 组织。后续优化技能放入 `skills/optimization/`。每个入口写明触发条件、资料选择和完成标准，把按需读取的细节放入技能自己的 `references/`，并更新索引。

```bash
uv run tools/check_skills.py
uv run tests/test_repo_gate.py
```

第一条命令核对技能名称、元数据、索引和本地链接。第二条使用隔离测试仓库检查版本、文件范围、检查状态和实际 hook 行为。首次运行由 uv 准备依赖。修改审查标准后，复用同一组实际缺陷和不可触发反例检查判断变化。

## 参考

目录与使用示例参考 [BBuf 的 AI Infra 技能集](https://github.com/BBuf/AI-Infra-Auto-Driven-SKILLS)。按阶段核对输入和输出的方法参考 [SGLang 的多模态一致性检查](https://github.com/sgl-project/sglang/blob/main/.agents/skills/processor-mm-parity/SKILL.md)。计时范围与正确性检查参考 [vLLM 的 kernel microbenchmark](https://github.com/vllm-project/vllm/blob/main/.agents/skills/kernel-microbenchmark/SKILL.md)。PR 版本、模块职责和复审流程参考 [vLLM-Omni 的 review-pr](https://github.com/vllm-project/vllm-omni/blob/main/.claude/skills/review-pr/SKILL.md)。`skills/engineering/` 中的工程工作流、核心原则、影响面实证、对抗式审查、性能核查、错误固化与验收技能构建方法改编自 [cursor/plugins/pstack](https://github.com/cursor/plugins/tree/main/pstack)（MIT License，完整声明见 [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md)）。具体行为以待审版本的代码、规则和测试为准。
