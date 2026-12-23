# 六阶段闭环开发流程

进入任何推理框架开发、重构、缺陷修复或关联 PR 更新任务时，按下面 Phase 0–6 顺序推进，不得跳过门控或审查步骤。

```text
Phase 0 (自动探测与定契约)
  -> Phase 1 (边界与减法设计)
  -> Phase 2 (最小实现与减法自检)
  -> Phase 3 (机械门控脚本，逐分支) --失败--> Phase 2
  -> Phase 4 (对抗式独立审查，新鲜子代理) --阻断/未达标--> Phase 2 (修完必须重走 Phase 3 与 Phase 4)
  -> Phase 5 (目标环境验证、推送与同步 PR 正文) --CI 失败/新评审意见--> Phase 2
  -> Phase 6 (复盘沉淀到脚本或反例清单)
```

## Phase 0：自动仓库发现、技能挂载与定契约

1. 在目标仓库根目录执行自动发现脚本：

   ```text
   python <inference-mode>/scripts/repo_gate.py discover --repo <仓库路径>
   ```

2. 按输出清单读取仓库入口规则（`AGENTS.md`、`CONTRIBUTING.md`、设计索引与历史教训），如存在对应薄适配页（[vllm-omni](repos/vllm-omni.md) 或 [omni-windows](repos/omni-windows.md)）一并读取。
3. **显式提取仓库硬约束**（如是否禁止新建 worktree、是否禁止触发 GitHub CI、版权头要求、远程开发节点要求），这些约束覆盖本技能集的通用默认。
4. 按阶段挂载仓库自有技能（`.claude/skills/`、`.agents/skills/`、`.agent/skills/`），避免跨仓混用。
5. 写出简短契约：目标结果、基线 commit、受影响调用方、拟删除旧逻辑清单、每个 PR 的独立范围与验收判据。涉及占卡或长时任务前先确认用户授权。

## Phase 1：边界与减法设计

- 动代码前调用 `$inference-architect` 并结合 Phase 0 挂载的仓库边界与设计文档。
- 核查框架既有钩子、共享工具函数和标准库/PyTorch 内置能力能否直接复用，避免重造轮子。
- 先列出可删除的跨层布尔总开关、芯片特判、重复封装和失效兼容层，再设计最小增量。
- 首轮重构尽量做行为等价拆分，确认回归清零后再另开 PR 修改默认行为或切换算子。

## Phase 2：最小实现与减法自检

- 在符合仓库隔离规则的工作区中分小步提交实施（允许新建 worktree 的仓库用 `D:\worktree\<仓库>\<任务>` 或 `/data/wtz2333/worktree/<仓库>/<任务>`；禁用仓库遵守其约束）。
- 编写完成后先执行 Phase 0 挂载的简化技能（例如 `find-simplifications`）并核查 `git diff --stat`：
  - 逐项确认新增分支均有真实生产调用方，无仅测试调用的死分支。
  - 确认重构未留存双轨入口或与 `__init__` 冲突的类级默认值。
  - 核对新增注释与 docstring 的硬件/算子归因，区分模块级实测现象与官方文档规则。

## Phase 3：机械门控（逐分支 / 逐 PR）

- 运行通用门控脚本，失败即退回 Phase 2，禁止手工跳过部分检查后直接推送：

  ```text
  python <inference-mode>/scripts/repo_gate.py check --repo <仓库路径> --base <基线>
  ```

- 存在堆叠或关联 PR 序列时，追加 `--branches <branch1> <branch2> ...` 逐分支验证，或对每个分支单独跑完门控与目标测试，不得仅测试最末端分支。
- 若环境中缺少可选工具（退出码 `2`），须明确记录缺失工具并在目标环境补跑后再视作门控通过。

## Phase 4：对抗式独立审查（新鲜子代理）

- 派发**未参与编码的新鲜独立子代理**，提示词首行固定为 `Read <inference-mode绝对路径>/references/worker.md before anything else.`，同时传入 Phase 0 发现报告、比较基线与候选 SHA、以及 Phase 3 结果。
- 子代理同步执行 Phase 0 挂载的仓库自有审查与评分规范（例如 `vllm-omni` 的 `review-pr`、`implementation-boundaries.md`、`review-score.md`）与 `$inference-blast-radius` / `$inference-interrogate` 五个对抗切面。
- **准出硬门槛**：阻断项为零，且满足仓库评分要求（如 `vllm-omni` 独立评分 `>= 80/100`）。
- **返工铁律**：只要为修复意见修改了任何代码、测试或文档，**必须重新执行 Phase 3 机械门控与新一轮独立复审**，禁止修完直接推送。

## Phase 5：目标环境验证、推送与同步交付

- 按仓库允许的验证面完成真实环境验收，严格区分硬件型号与平台，缺失真机的范围明确标为未验证。
- 推送或更新交付物时，同步更新**全部受影响 PR** 的标题、设计说明、最新 HEAD SHA、独立审查评分、Test Plan/Result 以及仓库要求同步的清单/台账（如 Feature Bank、`catalog.json`）。
- 若仓库允许且启用远程 CI，推送后核查所有受影响 PR 的 CI 结果；任一检查失败或收到新评审意见，退回 Phase 2 重新走完闭环。
- 长周期或多阶段实验可在被 Git 忽略的中间结果目录维护轻量 `decisions.tsv`（列：`step`、`commit`、`hardware`、`decision`、`evidence`、`result`）。

## Phase 6：复盘沉淀

- 每个 PR 合并或每次外部评审指出内部漏检后，调用 `$inference-correct`：
  - **通用问题**（跨仓库有效）→ 沉淀进 `inference-skills`（`repo_gate.py`、`worker.md` 或对应技能）。
  - **单仓库问题** → 沉淀进目标仓库的架构约束、静态检查、结构测试或 `lessons.md`。
