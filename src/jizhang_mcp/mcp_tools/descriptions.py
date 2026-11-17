"""MCP tool descriptions for catalogs (Glama, Registry). Bilingual, one line each."""

MCP_INSTRUCTIONS = (
    "jizhang: remote personal ledger for AI assistants (Chinese categories, CNY-first). "
    "The server stores and computes the numbers; it does not give advice. "
    "Use the numbers to answer budgeting, saving, repayment and affordability questions. "
    "Do not recommend specific stocks, funds, insurance or investment products, and do not predict returns. "
    "Optional passphrase lock after Bearer API key; requires_user_input means ask the user. "
    "记账 MCP：服务端只存数据、算数字，不下结论；预算、储蓄、还款、买不买得起由你根据数字给建议，"
    "但不推荐具体股票、基金、保险、理财产品，也不预测收益。"
)

TOOL = {
    "auth_status": (
        "Check auth, passphrase lock, and which tools are available this session. "
        "Call first after connect. 查看是否已认证、暗号是否解锁及本会话可用工具。"
    ),
    "account_register": (
        "Create anonymous username/password account; returns one-time API key (jz_live_…). "
        "Guest only. Password appears in chat—web signup is safer. 访客注册账号并返回连接密钥。"
    ),
    "auth_verify_passphrase": (
        "Unlock protected tools when passphrase is enabled; TTL applies. "
        "Use phrase from user this turn only. 验证本轮暗号以解锁账本等工具。"
    ),
    "auth_lock_session": (
        "Lock the session again (passphrase-protected tools blocked until re-verify). "
        "重新上锁，需再次验证暗号。"
    ),
    "auth_update_passphrase": (
        "Set, change, or disable passphrase (needs current phrase if enabled). "
        "设置/修改/关闭暗号。"
    ),
    "category_list": (
        "List categories for one direction: expense, income, asset, or liability. "
        "Without direction only expense and income are returned; pass asset or liability explicitly. "
        "列出类目。资产与欠款类目需显式传 direction。"
    ),
    "category_add": (
        "Add a category under an existing parent or as a new level-1 name in the given direction. "
        "Reuse existing names first. 新增类目，先复用已有名字。"
    ),
    "category_delete": (
        "Soft-delete a user category; system roots cannot be deleted. "
        "删除用户自建类目。"
    ),
    "ledger_add": (
        "Add one ledger entry: direction, amount, category (e.g. 餐饮-午餐), optional note/date. "
        "A stable source_key makes imports idempotent; an existing key returns the prior entry with skipped=true. "
        "记一笔收支；普通聊天记账不必传 source_key。"
    ),
    "ledger_add_batch": (
        "Add multiple entries; use dry_run=true to preview first. Each entry may carry source_key; existing keys are skipped. "
        "批量记账，可预览。"
    ),
    "ledger_list": (
        "List ledger entries with filters (date, direction, category, pagination). "
        "Set from_recurring=true for scheduled entries only, false for hand-entered entries only. "
        "查询流水列表。"
    ),
    "ledger_get": (
        "Get one ledger entry by id. 按 id 查看流水。"
    ),
    "ledger_update": (
        "Update amount, category, note, or occurred_at of an entry. "
        "修改流水。"
    ),
    "ledger_delete": (
        "Soft-delete a ledger entry. 软删除流水。"
    ),
    "stats_summary": (
        "Income/expense/surplus totals and daily/monthly series for a date range. "
        "Set from_recurring=true for scheduled entries only, false for hand-entered entries only. "
        "时段收支汇总。"
    ),
    "stats_compare": (
        "Compare current window vs previous period (income, expense, surplus). "
        "环比汇总。"
    ),
    "stats_category_share": (
        "Category share of income or expense (by primary or leaf). "
        "分类占比。"
    ),
    "stats_top_expenses": (
        "Largest expenses in a period. 大额支出排行。"
    ),
    "stats_review": (
        "One-shot spending review: summary + compare + category share + top expenses. "
        "消费复盘组合接口。"
    ),
    "wishlist_add": (
        "Add a wanted item with optional estimated price and planned date. "
        "愿望清单新增。"
    ),
    "wishlist_list": (
        "List wishlist items (filter by status). 愿望清单列表。"
    ),
    "wishlist_update": (
        "Update title, price, status (wanted/bought/cancelled), etc. "
        "更新愿望项。"
    ),
    "wishlist_delete": (
        "Soft-delete a wishlist item. 删除愿望项。"
    ),
    "wishlist_evaluate": (
        "Return posted income, expense and surplus for the window, plus the item price and wanted total. "
        "Use this only for those facts; decide affordability yourself and call asset_list / finance_upcoming separately. "
        "不推荐具体投资理财产品；愿望评估只返回已记账目与价格事实。"
    ),
    "recurring_add": (
        "Create recurring income/expense rule (daily/weekly/monthly/yearly). "
        "新增定时收支。"
    ),
    "recurring_list": (
        "List recurring rules. 定时规则列表。"
    ),
    "recurring_update": (
        "Update amount, schedule, category, or title of a rule. "
        "修改定时规则。"
    ),
    "recurring_pause": (
        "Pause scheduling for a rule. 暂停定时入账。"
    ),
    "recurring_resume": (
        "Resume a paused rule. 恢复定时入账。"
    ),
    "recurring_delete": (
        "Soft-delete a recurring rule. 删除定时规则。"
    ),
    "asset_add": (
        "Record an asset (side=asset) or a debt (side=liability) with category, value and valuation date. "
        "Check category_list(direction=asset|liability) first. Decide nature yourself (house, parking space, land = "
        "immovable; everything else = movable); only for cars, fixed deposits or provident funds ask the user whether "
        "it can be used to pay bills, then set counted. 登记资产或欠款；动产不动产自己判断，能不能拿来付款不明确时再问用户。"
    ),
    "asset_list": (
        "List assets or debts, filter by side, nature or counted. Each asset carries valuation date and whole-ledger "
        "net flow since then. 列出资产或欠款。"
    ),
    "asset_update": (
        "Update an asset or debt. Changing value alone sets valued_at to today. "
        "Changing side is not allowed. 更新资产或欠款，只改估值则估值日记为今天。"
    ),
    "asset_delete": (
        "Soft-delete an asset or debt. 删除资产或欠款记录。"
    ),
    "finance_upcoming": (
        "List scheduled income/expense occurrences and wanted wishlist items with a planned date, "
        "for a date range of at most 366 days, future only. Returns lists and totals. "
        "列出日期范围内将发生的定时收支与有计划日期的愿望，只给清单与合计。"
    ),
}