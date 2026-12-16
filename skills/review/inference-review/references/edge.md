# vLLM-Omni Edge for Windows

当目标是 `IndigoTan/omni-windows` 或采用同一架构的分支时使用。先查目标版本的 `AGENTS.md`、`README.md`、`doc/architecture.md` 和相关实现。按实际入口区分安装后的 Windows HTTP 服务、独立的 native 代码和规划中的功能。旧设计文档、路线图和硬件预估不能单独证明当前运行时支持某个组合。

## 按一项作业检查责任边界

| 改动位置 | 从哪里查 | 最有用的反例 |
| --- | --- | --- |
| HTTP 接口 | `edge/api_server/openapi/v1.yaml`、`edge/api_server/src/model_http.rs`、结果发布逻辑 | 同一请求重放、取消后查询、下载期间客户端断开。检查是否重复启动、错误复用旧结果或提前释放仍在读取的内容 |
| Rust 控制器 | `edge/api_server/src/service/` 中的 admission、pricing、settle 和 `edge/engine/memory/`、`edge/engine/planner/` | CPU 额度足够但 GPU 额度不足，或 worker 已退出但结果仍可下载。逐项核对预留、失败撤销、持有和归还 |
| worker 和 IPC | `edge/engine/workers/`、`edge/protocol/` 和 `edge/model_runner/common/edge_worker.py` | 取消与许可发放交错、上次尝试的消息迟到、子进程退出而进程树未清空。对照双方 ID、顺序和完成条件 |
| 模型执行 | `edge/model_runner/models/catalog.json`、模型 descriptor、已安装 registry、adapter 和权重读取逻辑 | 配置声明支持某个 placement，但部署后实际选用另一种。分别核对首次启动、复用、单次执行的适用条件 |
| 设备及平台 | `edge/platform/`、`edge/model_runner/common/engine/` 和设备后端 | 拷贝尚未完成就重用 host buffer，或最后一次计算尚未完成就重用设备内存。追踪 event 对应的实际 stream 与最后一个使用者 |

## 先还原资源的生命周期

- 对照申请前、作业运行、进入空闲池、被回收、结果过期几个时刻。区分 worker 进程树、GPU lease 和结果持有的额度。复用时检查匹配条件与上次作业的残留状态。
- 从 `edge/api_server/src/service/settle.rs` 和 `edge/engine/workers/src/retirement.rs` 回查退出证据。区分从未交给 worker 的额度、仍由空闲会话持有的额度、无法确认按时退出的额度。检查终止请求重入是否延长原有截止时间。单个进程返回成功不足以推断整棵进程树已释放。
- 选择模型与配置时，把注册能力、部署配置、运行预算与平台约束取交集。分别核实 `ram`、`source-disk`、预取和会话复用的有效组合。具体默认值以该提交为准。

## 判断证据能支持什么

1. 如果目标仓库使用 Feature Bank，按其 `.agents/skills/edge-feature-bank/SKILL.md` 只读核对。通过 `doc/feature-bank/index.md` 找受影响的 ID。比较代码、PR 声明、页面状态、关联项和变更记录。打开证据确认提交、平台和实际范围。区分能力变更与纯内部重构。
2. 从 `edge/Cargo.toml` 或 `native/Cargo.toml` 确认工作区及对应 CI。按 `doc/development.md` 找受影响的 Rust 或 Python 测试。在可信环境里可用仓库的 `python3 -B tools/check_feature_bank.py` 检查结构，并独立核实引用内容。
3. 将 Linux 单元测试、Windows CI 和目标 Windows 机器的已安装服务验收分别列明。涉及安装、真实 IPC 或 CUDA 路径时查 `tools/edge/acceptance/` 和同版本 HTTP 结果，核对模型、placement、请求、取消或下载的可观察结果。缺少目标机器证据时说明哪一项仍待验证。评论中省去机器路径、访问凭据和私有运行记录。
