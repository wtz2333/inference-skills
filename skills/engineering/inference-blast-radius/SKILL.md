---
name: inference-blast-radius
description: "在合入或修改 vLLM-Omni 与 Edge 代码前，超出 diff 追踪注册表、延迟导入、多卡 collective、离线与流式串扰、跨进程传输及多硬件（CUDA/ROCm/Ascend/MUSA）影响面，并用真实代码运行证明决定安全性的关键前提。"
---

# vLLM-Omni 影响面追踪与安全性实证

默认只读分析，允许运行隔离或只读验证脚本；若需占用共享 GPU 或 Ascend NPU 卡，先经用户明确许可。列出直接调用方只是起点，重点是找出 grep 看不到的跨阶段、多卡和跨硬件破坏，并把决定安全的关键前提跑出来验证。

## 证据阶梯

对每条决定安全性的关键前提，尽量推进到成本合理的最高级别，并标明停在哪一级：

1. **口头推断**：单独出现不算有效结论。
2. **代码定位**：给出当前版本真实的 `文件:行号` 或第三方依赖源码位置（如 vLLM、Diffusers、Transformers、vllm-ascend）。
3. **路径反证**：按配置校验、并行度、设备类型与提前返回逐步证明坏路径不可达。
4. **真实运行**：运行最小脚本或 `pytest` 调用真实实现，前提不成立时能明确报错。
5. **真机/真实服务复现**：在目标硬件或真实服务拓扑上跑通验证。

## vLLM-Omni 高危检查面（grep 容易遗漏）

1. **注册表与延迟导入副作用**：核查 `config/pipeline_registry.py`、`model_executor/models/registry.py`、`diffusion/registry.py` 和 `platforms/`；确认修改不会在 CPU/CUDA 节点触发顶层 `import torch_npu` 或提前初始化设备。
2. **离线与实时流式串扰**：分别核对 `step_execution=False`（离线）与 `step_execution=True`（AR-Diffusion / WebSocket `/v1/realtime` / Full-Duplex），以及不同模型任务与变体（如 Avatar/Editing、Mini/Pro）的默认值与缓存键（`ConditioningCache` 等）。
3. **多卡通信与异常挂起**：在 TP / SP / USP / CFG-Parallel / HSDP / VAE Parallel 下，追踪仅 rank 0 或 output rank 执行的逻辑（如条件编码、MP4 封装）；确认单 rank 抛出异常或跳过分片时不会提前退出 collective 导致其余 rank 挂起。
4. **跨进程通信与内存所有权**：核查 `distributed/omni_connectors/`、`kv_transfer/`、ZeroMQ/共享内存两侧的数据格式、dtype、设备与释放时机，以及连续请求和取消后是否存在状态残留或泄漏。
5. **跨硬件与芯片家族差异**：分别核对 CUDA、ROCm、MUSA、Ascend 910B2/910B4/A5/A3；确认设备能力查询的是目标卡本身而非全局卡型，检查 OOM 回退后的下一次未命中缓存请求是否稳定留在回退设备。
6. **Edge（omni-windows）专项**：核查 Windows HTTP 服务、Rust 控制器与 Python worker 间的预算、进程回收、异常退出码与打包环境路径。

## 输出结构

- **改动实质**：总结显式与隐含的行为变化。
- **关键安全前提**：列出 1–2 条核心前提、到达的证据级别及真实运行输出；未证明的标为未验证。
- **确认风险**：按影响排序，写清破坏机制、`文件:行号`、触发配置与最小复现方式。
- **已排除项**：检查过且确认不受影响的路径及依据。
- **合入前最小验证**：最能拦截真实回归的本地/目标硬件测试命令。
