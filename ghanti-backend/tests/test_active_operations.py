import time

import pytest
from fastapi import HTTPException

from calls import logic


@pytest.mark.parametrize("status", ["calling", "pending", "simulated"])
def test_active_operation_blocks_duplicate(monkeypatch, status):
    monkeypatch.setattr(logic, "load_calls", lambda owner: [
        {"status": status, "created_at": time.time()}
    ])
    with pytest.raises(HTTPException) as exc:
        logic.ensure_no_active_call("owner@example.com")
    assert exc.value.status_code == 409


def test_completed_and_stale_operations_do_not_block(monkeypatch):
    monkeypatch.setattr(logic, "load_calls", lambda owner: [
        {"status": "completed", "created_at": time.time()},
        {"status": "simulated", "created_at": time.time() - 91},
    ])
    logic.ensure_no_active_call("owner@example.com")
