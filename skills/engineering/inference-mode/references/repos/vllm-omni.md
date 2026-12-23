# vLLM-Omni 仓库适配页

当 `repo_gate.py discover` 识别为 `vllm-omni`（存在 `vllm_omni/` 与 `tools/pre_commit/`）时启用本页作为薄补充规则，具体细节始终以目标检出版本的源码与文档为准。

## 自动挂载的仓库资产

- 入口与规范：`AGENTS.md`、`CONTRIBUTING.md`、`.github/PULL_REQUEST_TEMPLATE.md`
- 设计与教训：`docs/design/index.md`、`docs/contributing/ci/lessons.md`（L001–L006）
- 仓库内技能（位于 `.claude/skills/`）：
  - 实施阶段：`add-diffusion-model`、`add-omni-model`、`add-tts-model`、`add-fullduplex-model`、`production-add-diffusion-model`、`quantization`、`add-recipe`、`vllm-omni-npu-model-runner-upgrade`、`vllm-omni`
  - 简化与自检：`find-simplifications`、`precheck-pr`
  - 独立审查与评分：`review-pr`、`references/checks/implementation-boundaries.md`、`references/checks/review-score.md`
  - 测试与 CI：`vllm-omni-test`

## 仓库硬约束

- **工作区隔离**：Windows 本机统一使用 `D:\worktree\vllm-omni\<任务名称>`，Linux 服务器统一使用 `/data/wtz2333/worktree/vllm-omni/<任务名称>`。
- **Contributor Intent Gate**：提交 PR 前须由人类贡献者在 `.github/PULL_REQUEST_TEMPLATE.md` 中完整回答 4 个意图问题，代理禁止代填或推断。
- **AI 披露与独立评分门槛**：涉及代理编写或修改的代码、测试或文档时，提交前须由新鲜独立子代理按 `review-pr` 与 `review-score.md` 评分，达到 `>= 80/100` 且阻断项为零，并在 PR 正文记录分数、基线 SHA、HEAD SHA 与验证缺口。
- **提交与 PR 规范**：所有提交须带 `Signed-off-by`（`git commit -s`）；PR 标题使用规定前缀（`[Bugfix]`、`[Core]`、`[Model]`、`[Hardware][Vendor]`、`[Doc]`、`[CI/Build]`、`[Frontend]`、`[Kernel]`、`[Misc]`），无写权限贡献者上限为 5 个未关闭 PR。
- **SPDX 版权头**：受检源代码文件（`.py`/`.pyi`/`.sh`/`.rs`/`.proto`）须包含 `SPDX-License-Identifier: Apache-2.0` 与 `SPDX-FileCopyrightText: Copyright contributors to the vLLM-Omni project`（修改历史文件时尤其容易因遗留 `vLLM project` 行导致 CI 失败）。

## 易漏机械门控与验证要求

- **不要只跑 `ruff`**：推送前必须运行 `repo_gate.py check` 覆盖本次触碰文件的全部适用 `tools/pre_commit/*.py` 检查（`check_source_provenance`、`check_forbidden_imports`、`check_forbidden_api`、`check_code_style`、`check_marks`、`check_test`、`check_removed_config`、`check_yaml`、`check_tts_adapter`、`ruff` 含 `B006,B023`、`git diff --check`）及只读 SPDX 校验。
- **纯非 NPU 隔离单测**：对涉及设备逻辑的改动，追加 `TORCH_DEVICE_BACKEND_AUTOLOAD=0` 隔离执行相关 CPU 单测，拦截直接构造 `torch.device("npu:0")` 等跨平台失败。
- **关联多 PR 逐分支验证**：存在堆叠或关联 PR 序列时，每个 PR 分支都要独立跑过门控与相关单测，不得仅验证最末端分支。
- **跨芯片证据严格分离**：Ascend 910B2、910B4、950DT/A5、A3 与各类 CUDA/ROCm/MUSA 硬件互不替代；缺少真机的芯片显式列为未验证范围。
- **推送后同步**：核查全部受影响 PR 的 GitHub CI（`DCO`、`pre-commit`、`build`）状态，并在实现变化后同步更新每个 PR 正文中的方案说明、HEAD SHA、独立评分与 Test Plan/Result。
