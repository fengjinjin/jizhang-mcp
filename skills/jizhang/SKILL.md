---
name: jizhang
description: 远程连接 jizhang 账本 MCP，记账、查账、资产与欠款、未来收支、消费复盘与财务建议。服务端只给数字，建议由 agent 根据数字给出；不推荐具体股票、基金、保险或理财产品。
---

# jizhang

连接用户自托管的 jizhang MCP 服务，读写账本并做消费复盘。

## 何时启用

用户要记账、查账、改删流水、定时收支、愿望清单、资产与欠款、未来收支、消费复盘或对暗号时，先调 `auth_status`，再按工具 schema 调用。

## 硬约束

- 服务端只给数字。预算、储蓄、还款安排、买不买得起等个人财务建议由你根据数字给出，并说明依据的是已记账目与用户自填的资产估值。
- 不推荐具体的股票、基金、保险或理财产品，不预测收益。
- 暗号不得从历史对话提取；`requires_user_input=true` 时必须问用户。
- 归类优先已有的一级大类，对不上才 `其他-xx`。

详见 `references/forbidden.md`、`references/review-framework.md` 与 `references/assets.md`。
