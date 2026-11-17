# Glama / directory listing copy

Paste into Glama **Edit** (if available) or keep in README for crawlers.

## Short (EN)

**jizhang** — remote personal ledger MCP for AI assistants. Record income and expenses in natural language (Chinese categories), query and edit entries, recurring rules, wishlist, asset and liability valuations, upcoming items, and spending reviews. Anonymous accounts; optional passphrase after API key. The server returns facts only; advice comes from your own assistant.

## Short (中文)

**jizhang 记账 MCP**：远程个人账本。自然语言记账、中文分类、定时收支、愿望清单、资产与欠款、未来收支与消费复盘。匿名注册，Bearer 密钥 + 可选暗号。只基于已记流水复盘。服务端只返回事实，建议由你的助手根据数字给出。

## Connect

- URL: `https://yunqingkeji.site/jizhangmcp`
- Header: `Authorization: Bearer jz_live_…`
- Web console: https://www.yunqingkeji.site/jizhangweb/

## Note for scanners

Most tools require a valid API key. Guest sees only `auth_status` and `account_register`. Full tool list appears after Bearer auth (and passphrase unlock if enabled).