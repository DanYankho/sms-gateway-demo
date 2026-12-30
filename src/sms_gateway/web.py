"""Browser adapter used by the demo page (runs inside Pyodide).

It plays the part the GSM modem plays in the field: the page hands it the
sender's number and the typed text, and it returns the replies to display
plus a snapshot of the sessions and saved reports, as a JSON string.
"""

from __future__ import annotations

import json
from typing import Optional

from . import content, sms
from .engine import Conversation
from .storage import CSV_HEADER, MemoryReportStore

_store: Optional[MemoryReportStore] = None
_conversation: Optional[Conversation] = None


def _state() -> dict:
    assert _conversation is not None and _store is not None
    return {
        "sessions": {
            phone: {
                "step": s.step,
                "lang": s.lang,
                "group": s.group,
                "answers": list(s.answers),
            }
            for phone, s in _conversation.sessions.items()
        },
        "reports": [
            {
                "phone": r.phone,
                "lang": r.lang,
                "group": r.group,
                "answers": list(r.answers),
                "timestamp": r.timestamp,
            }
            for r in _store.reports
        ],
    }


def reset() -> str:
    """Start with no sessions and no reports. Also returns the static content."""
    global _store, _conversation
    _store = MemoryReportStore()
    _conversation = Conversation(_store)
    return json.dumps(
        {
            "state": _state(),
            "content": {
                "fields": list(content.REPORT_FIELDS),
                "csv_header": CSV_HEADER,
                "questions": {k: list(v) for k, v in content.FOLLOWUP_QUESTIONS.items()},
                "language_labels": content.LANGUAGE_LABELS,
                "language_choices": content.LANGUAGE_CHOICES,
                "group_names": list(content.GROUP_NAMES),
                "group_count": len(content.GROUP_NAMES),
            },
        }
    )


def send(phone: str, text: str, now: float) -> str:
    """Handle one SMS from ``phone`` at epoch-seconds ``now``."""
    if _conversation is None:
        reset()
    assert _conversation is not None
    result = _conversation.handle(phone, text, now)
    return json.dumps(
        {
            "event": result.event,
            "messages": [
                {"text": m.text, "delay": m.delay, **sms.describe(m.text)}
                for m in result.messages
            ],
            "state": _state(),
        }
    )


def cancel(phone: str) -> str:
    """Drop this phone's open session (used when the visitor changes interface)."""
    if _conversation is None:
        reset()
    assert _conversation is not None
    _conversation.cancel(phone)
    return json.dumps({"state": _state()})


def tick(now: float) -> str:
    """Advance the clock: expire idle sessions, as the field bot does every minute."""
    if _conversation is None:
        reset()
    assert _conversation is not None
    expired = _conversation.expire(now)
    return json.dumps({"expired": expired, "state": _state()})
