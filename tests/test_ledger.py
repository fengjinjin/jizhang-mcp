import json
import os

import pytest
from fastmcp import Client
from fastmcp.exceptions import ToolError


@pytest.mark.asyncio
async def test_ledger_add_aliases(user_with_key, app_db):
    os.environ["JIZHANG_API_KEY"] = user_with_key["api_key"]
    from jizhang_mcp.mcp_server import mcp

    async with Client(mcp) as client:
        out = await client.call_tool(
            "ledger_add",
            {"direction": "expense", "amount": 35, "category": "午饭", "note": "午饭"},
        )
        data = out.structured_content or json.loads(out.content[0].text)
        assert data["category_path"] == "餐饮-午餐"
        assert data["direction"] == "expense"


@pytest.mark.asyncio
async def test_idempotency_replay(user_with_key, app_db):
    os.environ["JIZHANG_API_KEY"] = user_with_key["api_key"]
    from jizhang_mcp.mcp_server import mcp

    key = "idem-test-1"
    async with Client(mcp) as client:
        a = await client.call_tool(
            "ledger_add",
            {
                "direction": "expense",
                "amount": 10,
                "category": "餐饮",
                "idempotency_key": key,
            },
        )
        b = await client.call_tool(
            "ledger_add",
            {
                "direction": "expense",
                "amount": 10,
                "category": "餐饮",
                "idempotency_key": key,
            },
        )
        da = a.structured_content or json.loads(a.content[0].text)
        db = b.structured_content or json.loads(b.content[0].text)
        assert da["id"] == db["id"]
        assert db.get("replayed") is True


@pytest.mark.asyncio
async def test_source_key_skips_duplicate_single_entry(user_with_key, app_db):
    os.environ["JIZHANG_API_KEY"] = user_with_key["api_key"]
    from jizhang_mcp.mcp_server import mcp

    payload = {
        "direction": "expense",
        "amount": 18,
        "category": "餐饮",
        "note": "早餐",
        "source_key": "alipay:202611170001",
    }
    async with Client(mcp) as client:
        first = await client.call_tool("ledger_add", payload)
        second = await client.call_tool("ledger_add", payload)
        d1 = first.structured_content or json.loads(first.content[0].text)
        d2 = second.structured_content or json.loads(second.content[0].text)
        listed = await client.call_tool("ledger_list", {})
        page = listed.structured_content or json.loads(listed.content[0].text)
    assert d1["id"] == d2["id"]
    assert d1["skipped"] is False
    assert d2["skipped"] is True
    assert d2["source_key"] == "alipay:202611170001"
    assert page["total"] == 1


@pytest.mark.asyncio
async def test_source_key_batch_writes_new_and_skips_existing(user_with_key, app_db):
    os.environ["JIZHANG_API_KEY"] = user_with_key["api_key"]
    from jizhang_mcp.mcp_server import mcp

    async with Client(mcp) as client:
        await client.call_tool(
            "ledger_add",
            {
                "direction": "expense",
                "amount": 18,
                "category": "餐饮",
                "source_key": "alipay:202611170001",
            },
        )
        out = await client.call_tool(
            "ledger_add_batch",
            {
                "entries": [
                    {
                        "direction": "expense",
                        "amount": 18,
                        "category": "餐饮",
                        "source_key": "alipay:202611170001",
                    },
                    {
                        "direction": "expense",
                        "amount": 25,
                        "category": "餐饮",
                        "source_key": "alipay:202611170002",
                    },
                ]
            },
        )
        data = out.structured_content or json.loads(out.content[0].text)
        listed = await client.call_tool("ledger_list", {})
        page = listed.structured_content or json.loads(listed.content[0].text)
    assert [item["skipped"] for item in data["items"]] == [True, False]
    assert page["total"] == 2


@pytest.mark.asyncio
async def test_source_key_can_be_reused_after_soft_delete(user_with_key, app_db):
    os.environ["JIZHANG_API_KEY"] = user_with_key["api_key"]
    from jizhang_mcp.mcp_server import mcp

    payload = {
        "direction": "expense",
        "amount": 18,
        "category": "餐饮",
        "source_key": "alipay:202611170001",
    }
    async with Client(mcp) as client:
        first = await client.call_tool("ledger_add", payload)
        d1 = first.structured_content or json.loads(first.content[0].text)
        await client.call_tool("ledger_delete", {"entry_id": d1["id"]})
        second = await client.call_tool("ledger_add", payload)
        d2 = second.structured_content or json.loads(second.content[0].text)
        listed = await client.call_tool("ledger_list", {})
        page = listed.structured_content or json.loads(listed.content[0].text)
    assert d2["id"] != d1["id"]
    assert d2["skipped"] is False
    assert page["total"] == 1


@pytest.mark.asyncio
async def test_ledger_list_filters_recurring_origin(user_with_key, app_db):
    os.environ["JIZHANG_API_KEY"] = user_with_key["api_key"]
    from jizhang_mcp.mcp_server import mcp

    async with Client(mcp) as client:
        await client.call_tool(
            "ledger_add", {"direction": "expense", "amount": 12, "category": "餐饮"}
        )
        await client.call_tool(
            "recurring_add",
            {
                "title": "房租",
                "direction": "expense",
                "amount": 100,
                "category": "居住",
                "frequency": "daily",
                "catch_up_today": True,
            },
        )
        all_out = await client.call_tool("ledger_list", {})
        rec_out = await client.call_tool("ledger_list", {"from_recurring": True})
        hand_out = await client.call_tool("ledger_list", {"from_recurring": False})
    all_data = all_out.structured_content or json.loads(all_out.content[0].text)
    rec_data = rec_out.structured_content or json.loads(rec_out.content[0].text)
    hand_data = hand_out.structured_content or json.loads(hand_out.content[0].text)
    assert all_data["total"] == 2
    assert rec_data["total"] == 1
    assert rec_data["items"][0]["recurring_rule_id"] is not None
    assert hand_data["total"] == 1
    assert hand_data["items"][0]["recurring_rule_id"] is None


@pytest.mark.asyncio
async def test_ledger_add_without_source_key_is_unchanged(user_with_key, app_db):
    os.environ["JIZHANG_API_KEY"] = user_with_key["api_key"]
    from jizhang_mcp.mcp_server import mcp

    async with Client(mcp) as client:
        out = await client.call_tool(
            "ledger_add", {"direction": "expense", "amount": 9, "category": "餐饮"}
        )
        data = out.structured_content or json.loads(out.content[0].text)
    assert data["skipped"] is False
    assert data["source_key"] is None
