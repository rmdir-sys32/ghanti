import asyncio
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException

import config
from calls import logic, verification as v
from schemas import CallRequest


@pytest.fixture(autouse=True)
def review(monkeypatch):
    monkeypatch.setattr(config, "REVIEW_ONLY", True)
    monkeypatch.setattr(config, "OWNER_PHONE_NUMBER", "+12025550123")
    monkeypatch.setattr(v, "pending", {})
    monkeypatch.setattr(v, "review_access", {})
    monkeypatch.setattr(v.sarvam, "missing_config", lambda: [])
    dial = AsyncMock(return_value={"attempt_id": "mock"})
    monkeypatch.setattr(v.sarvam, "place_sarvam_call", dial)
    monkeypatch.setattr(logic, "place_sarvam_call", dial)
    return dial


def test_reject_overrides_and_ignore_saved_phone(review, monkeypatch):
    monkeypatch.setattr(v, "_is_master_code", lambda _: True)
    monkeypatch.setattr(v.db, "get_user", lambda _: {"phone_number": "+12025550124"})
    assert not v.profile("guest")
    for action in (v.start("guest", "Guest", "+12025550124"),
                   v.confirm("guest", "123456", "Guest", "+12025550124"),
                   logic.trigger_call(CallRequest(summary="Hi"), "guest")):
        with pytest.raises(HTTPException) as error:
            asyncio.run(action)
        assert error.value.status_code == 403
    review.assert_not_awaited()


def test_repeat_otp_and_calls_across_accounts(review, monkeypatch):
    monkeypatch.setattr(logic, "load_calls", lambda _: [])
    monkeypatch.setattr(logic, "save_call", lambda _: None)
    monkeypatch.setattr(logic.store, "add_trace", lambda *args: None)
    monkeypatch.setattr(logic.store, "load_trace", lambda _: [])
    asyncio.run(v.start("guest", "Guest", ""))
    previous = v.pending["guest"]
    asyncio.run(v.start("guest", "Guest", ""))
    assert v.pending["guest"] is not previous
    asyncio.run(v.start("other", "Other", ""))
    for owner in ("guest", "other"):
        assert asyncio.run(v.confirm(owner, v.pending[owner]["code"]))["verified"]
        for source in ("ui", "mcp", "webhook"):
            result = asyncio.run(logic.trigger_call(CallRequest(summary="Hi", source=source), owner))
            assert config.OWNER_PHONE_NUMBER not in str(result)
    assert review.await_count == 9
    for call in review.await_args_list:
        assert call.args[0]["phone_number"] == config.OWNER_PHONE_NUMBER


def test_missing_host_fails_closed(review, monkeypatch):
    monkeypatch.setattr(config, "OWNER_PHONE_NUMBER", "")
    with pytest.raises(HTTPException) as error:
        asyncio.run(v.start("guest", "Guest", ""))
    assert error.value.status_code == 503
    review.assert_not_awaited()

def test_daily_verification_limit(review, monkeypatch):
    monkeypatch.setattr(config, "REVIEW_ONLY", False)
    phone = "+12025550125"
    asyncio.run(v.start("first", "First", phone))
    original = v.pending["first"]
    for account in ("first", "second"):
        with pytest.raises(HTTPException) as error:
            asyncio.run(v.start(account, "Name", phone))
        assert error.value.status_code == 429
    assert v.pending["first"] is original
    review.assert_awaited_once()
    connection = v.db._open_database()
    try:
        connection.execute("UPDATE verification_daily SET attempted_on = attempted_on - 1 WHERE destination_hash = ?", (v.key_hash(phone),))
        connection.commit()
    finally:
        connection.close()
    asyncio.run(v.start("second", "Second", phone))
    for _ in range(2):
        asyncio.run(v.start("owner", "Owner", config.OWNER_PHONE_NUMBER))
    assert review.await_count == 4


def test_simultaneous_verification_requests(review, monkeypatch):
    monkeypatch.setattr(config, "REVIEW_ONLY", False)

    async def race():
        return await asyncio.gather(*(v.start(str(i), "Name", "+12025550126") for i in range(4)), return_exceptions=True)

    results = asyncio.run(race())
    assert sum(isinstance(r, HTTPException) and r.status_code == 429 for r in results) == 3
    review.assert_awaited_once()


def test_phone_claim_survives_change_and_owner_is_shared(review, monkeypatch):
    monkeypatch.setattr(config, "REVIEW_ONLY", False)
    monkeypatch.setattr(v, "_is_master_code", lambda _: True)
    phone = "+12025550129"
    for email in ("a@example.com", "b@example.com"):
        v.db.add_user(email, "test")
        v._save_verified(email, "Guest", config.OWNER_PHONE_NUMBER)
    v._save_verified("a@example.com", "A", phone)
    v._save_verified("a@example.com", "A", config.OWNER_PHONE_NUMBER)
    for action in (v.start("b@example.com", "B", phone),
                   v.confirm("b@example.com", "123456", "B", phone)):
        with pytest.raises(HTTPException) as error:
            asyncio.run(action)
        assert error.value.status_code == 409
    review.assert_not_awaited()
