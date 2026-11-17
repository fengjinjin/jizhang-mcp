# 资产与欠款

## 录入

- 资产与欠款都用 `asset_add`，用 `side` 区分：`asset` 资产，`liability` 欠款（欠朋友的钱、登记时还没还的信用卡账单等没有固定还款计划的负债）。
- 类目先用 `category_list(direction=asset)` 或 `category_list(direction=liability)` 查，能复用已有的就复用，不要再建同义类目（例如已经有「存款」就不要建「银行存款」）。
- 资产必须带 `nature`，自己判断即可，不用为这个问用户：房子、车位、土地是 `immovable` 不动产，其余是 `movable` 动产。
- `counted` 决定是否参与可支配计算。缺省时动产为 true、不动产为 false。遇到车、定期存款、公积金这类动产，先问用户能不能拿来付款，再决定是否显式传 `counted`。
- 有固定还款计划的房贷、车贷不要记在这里，用 `recurring_add` 记成定时支出并设置 `end_date`。
- 面积、车牌、利率、到期日这类信息放在 `attrs` 里，服务端不解释。

## 更新与查询

- 估值变动用 `asset_update`，只改 `value` 时估值日自动记为今天。
- `asset_list` 可以按 `side`、`nature`、`counted` 过滤。
- 每项返回 `days_since_valued`、`ledger_net_since_valued_at`，用于推算当前余额，见 `review-framework.md`。

## 注意

- 资产合计与欠款合计分开返回，服务端不做净资产。
- 估值是用户自己填的，回答时要说明这一点。
