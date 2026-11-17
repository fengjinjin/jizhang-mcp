# mcp.so 免费收录（GitHub Issue 留言）

在 [chatmcp/mcpso#1](https://github.com/chatmcp/mcpso/issues/1) 新开一条评论，粘贴下面全文即可（勿含真实密钥）。

---

## jizhang — remote personal ledger MCP

**Repository:** https://github.com/fengjinjin/jizhang-mcp  
**Remote MCP URL:** https://yunqingkeji.site/jizhangmcp  
**Web console:** https://www.yunqingkeji.site/jizhangweb/  
**Author:** @fengjinjin

Streamable HTTP MCP for AI assistants: record income/expense in natural language with Chinese categories, query and edit the ledger, recurring rules, wishlist, asset and liability valuations, upcoming items, and spending reviews. Anonymous accounts; connect with Bearer `jz_live_…` API key; optional passphrase lock. The server returns facts only; advice comes from your own assistant.

### Client config (Cursor / Claude)

```json
{
  "mcpServers": {
    "jizhang": {
      "url": "https://yunqingkeji.site/jizhangmcp",
      "headers": {
        "Authorization": "Bearer jz_live_YOUR_KEY"
      }
    }
  }
}
```

**Category:** Finance / productivity  
**Transport:** Streamable HTTP

Free listing request (not paid instant). Thanks!