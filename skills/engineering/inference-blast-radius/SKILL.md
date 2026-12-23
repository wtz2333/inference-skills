---
name: inference-blast-radius
description: "在合入或修改推理框架（内置 vLLM-Omni 与 Edge 检查面）代码前，超出 diff 追踪注册表、offloader、显存预计算、共享算子布局、进程全局状态、多卡 collective 与跨硬件影响面，并用真实代码运行证明安全前提。"
---

# 推理框架影响面追踪与安全性实证

默认只读分析，允许运行隔离或只读验证脚本；若需占用共享 GPU 或 Ascend NPU 卡，先经用户明确许可。列出直接调用方只是起点，重点是找出 grep 看不到的跨模块、多卡、进程级与跨硬件破坏，并把决定安全的关键前提跑出来验证。

## 证据阶梯

对每条决定安全性的关键前提，尽量推进到成本合理的最高级别，并标明停在哪一级：

1. **口头推断**：单独出现不算有效结论。
2. **代码定位**：给出当前版本真实的 `文件:行号` 或第三方依赖源码位置（如 vLLM、Diffusers、Transformers、vllm-ascend）。
3. **路径反证**：按配置校验、并行度、设备类型与提前返回逐步证明坏路径不可达。
4. **真实运行**：运行最小脚本或 `pytest` 调用真实实现，前提不成立时能明确报错。
5. **真机/真实服务复现**：在目标硬件或真实服务拓扑上跑通验证。

## 高危检查面（grep 容易遗漏）

1. **注册表与延迟导入副作用**：核查 `config/pipeline_registry.py`、`model_executor/models/registry.py`、`diffusion/registry.py` 和 `platforms/`；确认修改不会在 CPU/CUDA 节点触发顶层 `import torch_npu` 或提前初始化设备。
2. **通用 offloader 与显式设备归属冲突**：确认通用 `offloader`（如 `ModuleDiscovery`、`ModelLevelOffloadBackend`）不会在模型加载完成后覆盖模型显式配置的模块设备（例如 `dac_device="cpu"`），且不会出现记录设备与权重实际设备不一致。
3. **启动期显存预计算遗漏懒加载缓存**：在首次推理前已计算并据此分配 KV cache 或预算的路径（如 `AR Diffusion runner` 的 `_offloaded_stage_bytes`），确认未遗漏首次推理才创建的持久化转置权重、scale 或工作区缓存。
4. **共享算子后端的布局与精度前提**：在共享 Attention / GEMM / Norm 后端新增分支时，确认检查或转换了全部受支持的输入 layout（如 `BSND` 与 `BNSD`），避免误释维度影响其他模型调用方。
5. **进程级全局状态残留与并发串扰**：核查 `forward()`、`encode()`、初始化或补丁钩子对 `torch.npu.config.allow_internal_format`、`set_compile_mode`（`jit_compile`）、`cudnn.flags`、`use_deterministic_algorithms` 等全局状态的修改；验证正常返回、**异常退出**以及**同进程随后初始化另一模型**时能否完整还原，且未在反向默认值（如初始 `jit_compile=True`）下引入高频同步开销。
6. **离线与实时流式串扰**：分别核对 `step_execution=False`（离线）与 `step_execution=True`（AR-Diffusion / WebSocket `/v1/realtime` / Full-Duplex），以及不同模型任务与变体（如 Avatar/Editing、Mini/Pro）的默认值与缓存键（`ConditioningCache` 等）。
7. **多卡通信与异常挂起**：在 TP / SP / USP / CFG-Parallel / HSDP / VAE Parallel 下，追踪仅 rank 0 或 output rank 执行的逻辑（如条件编码、MP4 封装）；确认单 rank 抛出异常、OOM 或跳过分片时不会提前退出 collective 导致其余 rank 挂起（优先复用已有 `sync_stage_errors` 等错误同步机制）。
8. **跨进程通信与内存所有权**：核查 `distributed/omni_connectors/`、`kv_transfer/`、ZeroMQ/共享内存两侧的数据格式、dtype、设备与释放时机，以及连续请求和取消后是否存在状态残留或泄漏。
9. **跨硬件与芯片家族差异**：分别核对 CUDA、ROCm、MUSA、Ascend 910B2/910B4/A5/A3；确认设备能力查询的是目标卡本身而非全局卡型，检查 OOM 回退后的下一次未命中缓存请求是否稳定留在回退设备。
10. **Edge（omni-windows）专项**：核查 Windows HTTP 服务、Rust 控制器与 Python worker 间的预算、进程回收、异常退出码与打包环境路径。

## 输出结构

- **改动实质**：总结显式与隐含的行为变化。
- **关键安全前提**：列出 1–2 条核心前提、到达的证据级别及真实运行输出；未证明的标为未验证。
- **确认风险**：按影响排序，写清破坏机制、`文件:行号`、触发配置与最小复现方式。
- **已排除项**：检查过且确认不受影响的路径及依据。
- **合入前最小验证**：最能拦截真实回归的本地/目标硬件测试命令。
