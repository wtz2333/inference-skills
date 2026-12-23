# vLLM-Omni Edge（omni-windows）仓库适配页

当 `repo_gate.py discover` 识别为 `omni-windows`（存在 `edge/Cargo.toml` 与 `tools/check_feature_bank.py`）时启用本页作为薄补充规则，具体细节始终以目标检出版本的 `AGENTS.md` 与源码为准。

## 自动挂载的仓库资产

- 入口与规范：`AGENTS.md`、`LANGUAGE.md`、`README.md`、`agent.md`
- 架构与台账：`doc/architecture.md`、`doc/configuration.md`、`doc/feature-bank/index.md`、`docs/design/implementation-boundaries.md`
- 仓库内技能：`.agents/skills/edge-feature-bank/SKILL.md`（查找、审查与审计时仅作只读使用）

## 仓库硬约束（优先级高于通用默认）

- **远程开发与验证**：本地 Windows 检出仅用于 Git 同步（`fetch`/`pull`/`push`）；全部代码编辑、环境配置、构建、测试与 benchmark 均在 Dell 主机通过 Tailscale SSH 执行。
- **禁止新建 worktree 或 checkout**：不得创建新的 checkout、worktree 或 Cargo target root；并行任务在已有检出中使用独立分支完成。
- **禁止触发 GitHub CI**：不得运行、启用、触发或重跑 GitHub CI；不以远程 CI 结果作为本仓门控。
- **禁止磁盘缓存与 RAM disk**：不得创建 RAM disk、tmpfs、SSD 模型缓存、运行时派生权重文件、持久化 JIT 缓存或推理临时文件；原始权重保持只读。
- **脱敏隔离**：Windows 私有路径、凭据、配置与原始日志仅留在操作 Windows 的会话中；委派子代理时只提供必要的脱敏事实。

## 代码约定与机械门控

- **文件头与换行**：新增 Python 文件须包含 `SPDX-License-Identifier: Apache-2.0`、`SPDX-FileCopyrightText: Copyright contributors to the vLLM project`（注意与 `vllm-omni` 不同）以及 `from __future__ import annotations`；全部 Python、JSON、Markdown 与 Rust 源码使用 LF（`\n`）换行。
- **模型目录与清单同步**：新增或修改模型支持文件时，同步更新 `<model_id>/descriptor.json`、执行 `python -B edge/model_runner/common/adapter_registry.py --write-catalog --pin-support` 刷新 `catalog.json`，并同步 `deploy/windows/edge-support.json` 与 Feature Bank 对应条目。
- **必跑无 GPU 门控**（在 Dell 上执行）：
  - 在 `edge/` 下：`cargo fmt --all -- --check`、`cargo clippy --workspace --all-targets -- -D warnings`、`cargo test --workspace`
  - 在仓库根目录：`python -B -m unittest discover -s tests/structure` 与 `python -B tools/check_feature_bank.py`
- **真机验收证据**：同台 Dell 执行改动前/后对比，保留脱敏后的 `LocalHardwareReceipt.json` 与 `bench_diff.md`；Linux 单测不能替代已安装 Windows 服务的端到端验收。
