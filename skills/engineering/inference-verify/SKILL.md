---
name: inference-verify
description: "为 vLLM-Omni（离线脚本、vllm serve --omni、WS /v1/realtime、多卡与 CUDA/ROCm/Ascend 节点）或 vLLM-Omni Edge（omni-windows）生成并自证一套可重复执行的真实环境验收技能，覆盖零卡预检、服务启动、健康自检、真实路径驱动、证据留存与按 PID/预约释放。"
---

# vLLM-Omni 真实环境验收技能构建

当某个模型、服务模式（离线推理、`vllm serve --omni`、WebSocket `/v1/realtime` 双工/AR-Diffusion、或 `omni-windows` 桌面服务）缺少可重复执行的真机验收流程时，使用本技能从代码库出发沉淀一套项目级验收技能，并在交付前完整跑通至少一条真实路径。单元测试与 Buildkite CI 接入配合仓库 `vllm-omni-test`。

## 1. 从仓库源码盘点真实入口与约束

直接从代码、部署 YAML（`vllm_omni/deploy/`）、recipes（`recipes/`）与脚本确认以下信息，只向用户询问仓库外信息（节点选择、权重路径或凭据）：

- **对外入口**：`vllm serve --omni` HTTP 端点（`/v1/chat/completions`、`/v1/audio/speech`、`/v1/videos`）、WS `/v1/realtime`、离线 `Omni(...)` Python 脚本，或 `omni-windows` 的 Windows HTTP 服务 + Rust 控制器 + Python worker。
- **两阶段验证边界**：
  - **零卡/CPU 预检**：`ruff`、CPU 单元测试、权重清单校验与补丁应用（Ascend 节点用 `--npus 0 --node <节点>`）。
  - **真实算力验收**：共享 GPU 必须通过 `gpu run` / `gpu reserve`；Ascend NPU 必须通过 `ssh -T ... npu run` / `npu reserve`，并按 `lessons.md` L002/L004 严格区分芯片型号（910B2 与 910B4 独立验收）与任务原始验收条件。
- **隔离条件**：独立服务端口、独立 worktree 与 `PYTHONPATH`、本地缓存目录（避开共享文件系统对 `TRITON_CACHE_DIR` / `VLLM_RPC_BASE_PATH` 的限制），以及保留调度器注入的 `CUDA_VISIBLE_DEVICES` / `ASCEND_RT_VISIBLE_DEVICES`。

若当前代码树本身无法导入或启动，先定位基础环境或代码问题（如 Conda Python `__file__` 错配、`libstdc++.so.6` / `libcufile.so.0` 缺失），不针对坏基线生成错误验收步骤。

## 2. 生成项目级验收技能

在目标仓库技能目录（如 `.agents/skills/verify-<目标>/SKILL.md`）写入完整、无占位符的六段式验收手册：

1. **启动（Launch）**：精确的激活环境（如 Conda 环境或 `env_vllm_omni.sh`）、隔离端口、模型路径与启动命令，以及“真正可服务”的就绪判据（模型加载日志 + 健康接口就绪，不只看端口监听）。
2. **自检（Doctor）**：一条只读命令，核对进程存活与 PID 归属、导入路径（`vllm_omni.__file__`）与 commit、实际识别的设备名称（如 `Ascend910B4` / `Ascend910B2` / CUDA 型号）和端口监听归属。
3. **驱动（Drive）**：优先复用仓库现有示例与 `vllm bench serve --omni`，其次给出最小 HTTP/WS/Python 驱动命令，覆盖正常请求与关键边界（如 OOM 回退、取消/断连、第二次未命中缓存请求）。
4. **证据（Evidence）**：统一将产物与日志写入 `/data/wtz2333/test/<任务>/`（或项目被忽略目录），明确核验项（HTTP 状态、响应内容、生成音视频的帧数/采样率/时长/有限值、关键日志行、分配的节点/IP/卡号与退出码）。
5. **清理（Cleanup）**：仅按本任务记录的 PID、临时端口和本次创建的 GPU/NPU 预约 ID 清理；禁止按进程名大范围查杀；清理不能删除留存证据，结束后用 `gpu status` 或 `npu status --json` 核对设备已释放。
6. **核心验收路径清单**：在同目录 `references/` 中列出 3–5 条关键验收路径（前提、命令、预期可观察输出与已知坑点），并从 `SKILL.md` 显式链接。

## 3. 交付前必须完整跑通一次

在允许的环境中按生成的验收技能从头执行一遍：**零卡预检 → 启动 → 自检 → 驱动至少一条核心路径 → 校验产物与日志 → 清理并核对设备释放 → 确认证据文件仍完整保留**。若仅在 CPU 或单一芯片跑通，明确列出尚未验证的目标硬件与步骤；未经执行的技能只能标为草稿。
