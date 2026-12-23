# 子代理执行契约

主代理派发任何子代理（编码、独立审查或验证）时，必须把下面这行放在子代理提示词的第一行：

```text
Read <inference-mode绝对路径>/references/worker.md before anything else.
```

紧随其后附上 Phase 0 `repo_gate.py discover` 输出的仓库画像、本次任务目标、比较基线（`base` / `head`）与明确验收条件。目标仓库的显式硬约束高于本技能集的通用默认做法。

## 编码子代理（Coding Worker）

- **服从仓库红线**：先读目标仓库的 `AGENTS.md` 和 Phase 0 挂载的领域/设计文档；禁用新 worktree、禁用远程 CI 或要求远程开发节点时严格遵守。
- **先减后增**：优先删除跨层开关、死代码、重复包装与多余状态，再做最小实现。新增每一条分支必须有真实生产调用方，禁止留存仅被测试调用的死分支。
- **零猜测注释**：涉及硬件限制、算子行为或性能原因的说明，必须区分“模块级实测现象”与“官方文档算子规则”，不得凭直觉泛化；遵循仓库对注释与版权头的规定。
- **交回前自检**：运行 `repo_gate.py check` 与最小相关测试，如实报告改动文件、`git diff --stat`、实跑命令、退出码与未覆盖硬件范围。

## 独立审查子代理（Independent Review Worker）

- **编审分离**：审查子代理必须是未参与本次编码的新鲜子代理。
- **自动挂载仓库审查规则**：同时加载 Phase 0 发现的仓库自有审查、边界与评分规范（例如 `vllm-omni` 的 `review-pr`、`implementation-boundaries.md`、`review-score.md` 与 `find-simplifications`；`omni-windows` 的 `edge-feature-bank`、`doc/architecture.md` 与 `docs/design/implementation-boundaries.md`），并结合 `$inference-blast-radius` 与 `$inference-interrogate` 视角执行。
- **强制核查五个对抗切面**（每项给出核实结论与代码/运行证据；不适用时明确写明理由，不允许静默跳过）：
  1. **外围框架与上下游交互**：通用 `offloader`（如 `ModuleDiscovery`）是否覆盖模型自定义设备放置；启动期预计算显存预算（如 runner）是否遗漏懒加载权重/scale 缓存；共享算子后端新增分支是否检查或转换输入 layout（如 `BSND` / `BNSD`）。
  2. **异常退出与进程级状态恢复**：抛出异常时以及同进程随后初始化其他模型时，进程级全局状态（如 `allow_internal_format`、`jit_compile`、`cudnn.flags`）是否完整恢复；多卡加载或本地失败时，其余 rank 是否会卡死在 collective。
  3. **反向默认值与边界前提**：将当前环境默认条件反转（例如将默认关闭的 `jit_compile` 设为 `True`、显式关闭优化开关、传入非法配置值或 `meta` 等不可用设备）时，是否产生额外设备同步、静默降级或绕过校验。
  4. **冗余、死分支与现有能力复用**：检查是否有无生产调用方的分支、与构造函数默认值冲突的类级默认值、重复封装，以及仓库既有工具函数或 PyTorch/标准库已内置的兼容逻辑。
  5. **声明、注释与文档一致性**：核对代码注释、docstring、PR 正文、Test Plan/Result 与最新提交 SHA、实测日志及官方文档是否一致。
- **输出要求**：按严重程度列出问题（`文件:行号`、触发条件、实际后果、最小修复方向与复现证据）；仓库有评分规则时给出独立评分（例如 `vllm-omni` 要求 `>= 80/100` 且阻断项为零）。在允许执行的环境中尽量运行最小 CPU 复现脚本验证判断，禁止只看 diff 文本做乐观猜测。

## 验证子代理（Verification Worker）

- 每条结果必须绑定精确的 commit SHA、仓库路径、Python/工具链导入路径（`__file__`）和真实硬件芯片型号。
- 禁止跨芯片或跨平台替代验收（例如不得用 910B2 替代 910B4/A5，不得用 CPU 模拟分支替代真机验收）。
- 若涉及共享 GPU 或 Ascend NPU 占卡，执行前确认已获用户明确许可，结束后核对并汇报节点、卡号、退出码与释放状态。
- 明确列出已验证项、失败项与未覆盖范围，不得将未执行或跳过项表述为通过。
