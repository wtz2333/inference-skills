---
name: inference-review
description: "审查或复审推理框架的 PR、分支、提交与工作区，判断变更在当前模型、设备和配置下能否触发实际问题。支持 vLLM-Omni、Edge 和其他推理框架。"
---

# 审查推理框架改动

用户当前的明确指令优先于技能默认做法。默认只读，中文报告。按指定范围核对设计目标，追踪真实使用者，寻找能够推翻候选问题的证据。只报告本次改动可归因的问题。评论、改代码与提交评审分别需要相应授权。

| 场景 | 选择资料 |
| --- | --- |
| PR、分支、未提交改动或复审 | [版本与差异](references/snapshot.md)，确认有效版本、范围和讨论状态 |
| 需要确认缺陷、严重性或报告方式 | [因果与证据](references/findings.md) |
| 多阶段、模型接入、硬件适配或分布式执行 | 按需查看 [vLLM-Omni 示例](references/omni.md) |
| Windows 本地服务、Rust 控制器与 worker | 按需查看 [Edge 示例](references/edge.md) |
| 流式输出、取消、背压或交互控制 | [时序与额度](references/streaming.md) |

其他仓库从目标版本的入口、配置、调用方和测试出发。资料中的路径是定位线索。需要专项分析时可分别使用 `$inference-design-review`、`$inference-evidence-review` 和 `$inference-review-comments`，复用已有证据。

先列按影响排序的问题，以编号、严重性、`文件:行号`、触发条件、后果、最小修复方向组织。复审先回答仍存在的问题。没有确认的问题时说明检查范围和验证缺口。
