import asyncio
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException

from calls import verification as v


def test_daily_limit_applies_to_every_number(monkeypatch):
    monkeypatch.setattr(v.sarvam, "missing_config", lambda: [])
    dial = AsyncMock(return_value={"attempt_id": "mock"})
    monkeypatch.setattr(v.sarvam, "place_sarvam_call", dial)
    monkeypatch.setattr(v, "pending", {})
    phone = "+919000000005"
    asyncio.run(v.start("first", "First", phone))
    for account in ("first", "second"):
        with pytest.raises(HTTPException) as error:
            asyncio.run(v.start(account, "Name", phone))
        assert error.value.status_code == 429
    dial.assert_awaited_once()


def test_master_code_without_call(monkeypatch):
    monkeypatch.setattr(v, "_is_master_code", lambda _: True)
    saved = []
    monkeypatch.setattr(v, "_save_verified", lambda *args: saved.append(args))
    result = asyncio.run(v.confirm("user", "123456", "Name", "+919000000006"))
    assert result["verified"]
    assert saved == [("user", "Name", "+919000000006")]


def test_number_cannot_be_claimed_by_another_account():
    for email in ("first@example.com", "second@example.com"):
        v.db.add_user(email, "test")
    v._save_verified("first@example.com", "First", "+919000000007")
    with pytest.raises(HTTPException) as error:
        v._save_verified("second@example.com", "Second", "+919000000007")
    assert error.value.status_code == 409


@pytest.mark.parametrize("phone", ["+12025550123", "+441234567890", "1234567890", "+91987654321", "+91919876543210"])
def test_reject_non_indian_mobile_before_dial(phone):
    with pytest.raises(HTTPException) as error:
        asyncio.run(v.start("first", "First", phone))
    assert error.value.status_code == 400


def test_indian_mobile_formats_share_one_destination():
    for phone in ("9876543210", "919876543210", "+91 98765 43210"):
        assert v.indian_mobile(phone) == "+919876543210"
