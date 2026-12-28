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
    phone = "+12025550125"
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
    result = asyncio.run(v.confirm("user", "123456", "Name", "+12025550126"))
    assert result["verified"]
    assert saved == [("user", "Name", "+12025550126")]


def test_number_cannot_be_claimed_by_another_account():
    for email in ("first@example.com", "second@example.com"):
        v.db.add_user(email, "test")
    v._save_verified("first@example.com", "First", "+12025550127")
    with pytest.raises(HTTPException) as error:
        v._save_verified("second@example.com", "Second", "+12025550127")
    assert error.value.status_code == 409
