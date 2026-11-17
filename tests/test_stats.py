from datetime import date, timedelta

import pytest


@pytest.mark.asyncio
async def test_stats_summary(api_client, user_with_key):
    token = user_with_key["token"]
    await api_client.post(
        "/api/v1/ledger/entries",
        headers={"Authorization": f"Bearer {token}"},
        json={"direction": "expense", "amount": 12, "category": "餐饮"},
    )
    resp = await api_client.get("/api/v1/stats/summary", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    body = resp.json()
    assert "disclaimer" in body
    assert body["has_any_entries"] is True


@pytest.mark.asyncio
async def test_stats_summary_filters_recurring_origin(api_client, user_with_key):
    token = user_with_key["token"]
    headers = {"Authorization": f"Bearer {token}"}
    today = date.today()
    params = {
        "date_from": str(today - timedelta(days=1)),
        "date_to": str(today + timedelta(days=1)),
    }
    added = await api_client.post(
        "/api/v1/recurring/rules",
        headers=headers,
        json={
            "title": "房租",
            "direction": "expense",
            "amount": 100,
            "category": "居住",
            "frequency": "daily",
            "start_date": str(today),
            "catch_up_today": True,
        },
    )
    assert added.status_code == 201
    await api_client.post(
        "/api/v1/ledger/entries",
        headers=headers,
        json={"direction": "expense", "amount": 12, "category": "餐饮"},
    )

    all_body = (await api_client.get("/api/v1/stats/summary", headers=headers, params=params)).json()
    rec_body = (
        await api_client.get(
            "/api/v1/stats/summary", headers=headers, params={**params, "from_recurring": "true"}
        )
    ).json()
    hand_body = (
        await api_client.get(
            "/api/v1/stats/summary", headers=headers, params={**params, "from_recurring": "false"}
        )
    ).json()
    assert all_body["total_expense"] == "112.00"
    assert rec_body["total_expense"] == "100.00"
    assert hand_body["total_expense"] == "12.00"
