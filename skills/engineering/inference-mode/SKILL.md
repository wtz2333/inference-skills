---
name: inference-mode
description: "在推理框架中实现功能、修复缺陷、重构或维护关联 PR 时使用。根据目标版本的项目要求和改动风险选择设计、检查与验收步骤。只读评审使用 inference-review。"
---

# 推理框架开发

在实际权限和安全边界内，用户当前的明确指令优先于本技能的默认指令。先确定要交付的行为和允许的操作。读取适用的仓库规则，遇到设计、平台或历史兼容问题时再查对应资料。

## 选择任务入口

| 场景 | 参考或技能 |
| --- | --- |
| 陌生仓库、版本变化、关联分支或验收范围不清 | [按目标版本确定检查范围](references/workflow.md)，可用 [repo_gate.py](scripts/repo_gate.py) 定位规则来源和候选检查 |
| 公共接口、状态归属或多 PR 设计 | [工程判断依据](references/principles.md)，需要设计方案时用 `$inference-architect` |
| 跨模块、设备、进程或多卡影响 | `$inference-blast-radius`，重点核实受影响的调用方和故障路径 |
| 自测性能或建设真机验收流程 | 分别用 `$inference-benchmark-vet` 或 `$inference-verify` |
| 独立复审或并行协作 | [委派与复核](references/worker.md)，需要多角度验证时用 `$inference-interrogate` |
| 治理反复出现的缺陷 | `$inference-correct` |
| 只审查改动、解释作者回复或准备评论 | `$inference-review` 或 `$inference-review-comments`，默认只读 |

仓库参考只提供定位线索。多阶段推理可查 [vLLM-Omni](references/repos/vllm-omni.md)，本地异步服务可查 [Edge](references/repos/omni-windows.md)。其他仓库直接从实际入口、配置、测试和 CI 找依据。未安装专项技能时，沿用当前任务的完成标准。

## 完成标准

验证本次改动承诺的行为，复查相关失败和项目要求，报告实际覆盖范围与缺口。高风险改动、提交 PR 前或用户要求时进行独立复审，并保留目标项目额外要求。普通局部修改按影响选择测试。

推送、对外发布、操作共享算力或修改其他仓库须有对应授权。已获授权的范围内继续执行。用户仅要求本地修改时，交付本地结果。
