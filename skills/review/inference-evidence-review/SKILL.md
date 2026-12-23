---
name: inference-evidence-review
description: "核实 PR 的 CI 和测试能否发现回归，判断模型一致性、精度、benchmark 或 profiler 数据能否支持作者的声明。用于评审已有证据。"
---

# 核实 PR 证据

默认只读。确认具体声明、版本、输入和适用环境。区分作者报告、独立运行和源码判断。

- 测试会不会在旧实现上也通过，CI 有没有执行目标分支？查[测试与 CI](references/tests.md)。
- 输出质量是否与原生实现一致？查[精度与生成质量](references/quality.md)。
- 延迟、吞吐、内存或跨设备结论是否成立？查[性能证据](references/performance.md)。

说明哪些结论成立、哪些需要缩小范围、哪些仍待验证。给出关键定位、最小补测及期望结果。缺少数据不能直接判定功能出错或发生性能回归。
