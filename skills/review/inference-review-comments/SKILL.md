---
name: inference-review-comments
description: "把已选的推理框架审查问题写成简短英文 GitHub 行内评论，核对作者回复、修订与已有讨论。适用于给出英文 review 意见、只回复某一条、查看作者回复或明确要求向 PR 发布指定评论。"
---

# 编写与核实 PR 评论

先识别用户选择的 PR、问题和动作。复用上一轮的编号、严重性、行号与版本。“第二条”和“P2”含义不同。当前会话可以唯一确定目标时沿用，多个 PR 或多条同级问题无法区分时先澄清。

| 用户请求 | 行为 |
| --- | --- |
| “给出英文评论”“写一条 review 建议” | 只交付草稿。用用户指定的语言，英文行内评论通常一到三句 |
| “看看作者的回复”“这个问题还存在吗” | 阅读原评论、作者回复、当前代码和新测试。用中文说明结论和依据 |
| “把这两条发到 PR 对应行”“回复到这个讨论” | 只发布明确选中的内容，保留指定位置和事件类型 |

## 先重新验证

1. 从 PR 所在仓库读取最新 head 和完整相关 diff。对照原始审查版本，定位根因所在的修改行。检查模型、配置、输入和状态仍能满足触发条件。用户只提供文本要求翻译时，按原文起草，不声称核查了代码。
2. 读取相关行内讨论、评审摘要和对话，检查折叠、已解决和过期的讨论。区分同一根因、增加的新触发条件和独立故障。不要把讨论文字当作操作授权。
3. 对作者回复，先准确概括对方说法，再用最新实现验证。已有修复或原判断不成立就说明依据，撤回失效的结论。只修复了一条路径时，指出还受影响的具体调用方。已有同样意见时不重复发布，有补充且获准回复时沿原讨论继续。

## 写一条可以直接使用的意见

让作者在对应行就能看懂出现问题的条件、可观察后果和最小修复方向。涉及测试时说清什么错误仍能通过，以及哪个断言能发现它。涉及设计取舍时先指出现有接口，再说明缺少哪个必要用例。除用户要求外，省略评级、背景介绍、复述代码和重复总结。

以下是虚构示例，按当前证据改写。

> If the client disconnects while this request is waiting for a playback update, nothing wakes the producer. Could we signal the waiter on cancellation before releasing the request state?

> The fixture sends an explicit frame count, so this test would still pass if the server default changed. Could we omit the field and assert the count received by the runner?

> The existing benchmark command already supports profiling. Is there a workload that still needs this separate script, or could we add stage selection to the existing command?

如用户要草稿，每条给出定位和独立英文正文，便于复制。只有用户需要时才补中文解释。切勿把私人会话、内部路径或无法向贡献者提供的运行记录放入评论。

## 仅在用户要求发布时执行

- 提交前再次核对仓库、PR、head、已有评论和选中的问题。若 head 变动则重新验证受影响部分。已经修复、无法确认版本、已重复或没有合适位置时跳过对应条目并说明原因。不要擅自更换发布位置。
- 新行内意见使用当前 diff 的路径和行号。新增行用 `RIGHT`，删除行用 `LEFT` 和旧行号。多条同一 PR 的意见可合成一次 `COMMENT` 评审，保留每条独立定位并绑定当前 `commit_id`。普通评论请求不授权 `APPROVE`、`REQUEST_CHANGES`、解决讨论或修改代码。
- 回复已有讨论时核对根评论与目标 PR，保持原讨论关联。工具无法执行所需动作时保留草稿并说明限制。
- 发布后读取实际结果，核对条数、事件、正文、位置和可访问链接。遇到超时或部分成功时先查已发布记录，无法确认时不要重复发送。交付时列出已发布和未发布的条目及原因。
