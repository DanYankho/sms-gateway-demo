"""The conversation engine: one guided report per phone number.

Flow (the same as the field bot):

    "vsla"  ->  language menu  ->  pick group  ->  7 numeric questions
            ->  report saved  ->  thank-you

The engine takes the sender's number and the text of an incoming SMS and
returns the SMS to send back. It never touches a modem, a file or a clock,
so the same code runs on a Raspberry Pi, in tests and in the browser.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Optional

from . import content
from .storage import MemoryReportStore, Report, ReportStore

START_KEYWORD = "vsla"
SESSION_TIMEOUT = 40 * 60  # seconds of inactivity
MULTI_PART_DELAY = 1.5  # seconds to wait between the parts of one reply
NUM_QUESTIONS = len(content.REPORT_FIELDS)
STEP_LANGUAGE = -1
STEP_GROUP = 0


@dataclass
class Session:
    step: int = STEP_LANGUAGE  # -1 language, 0 group, 1..7 the questions
    lang: Optional[str] = None
    group: Optional[str] = None
    answers: list[str] = field(default_factory=list)
    last_active: float = 0.0


@dataclass(frozen=True)
class Outgoing:
    text: str
    delay: float = 0.0  # wait this long before sending


@dataclass
class Result:
    """What happened to one incoming SMS."""

    event: str
    messages: list[Outgoing] = field(default_factory=list)
    report: Optional[Report] = None


def _is_number(text: str) -> bool:
    # isascii() keeps look-alike digits such as superscripts from slipping through.
    return text.isascii() and text.isdigit()


class Conversation:
    def __init__(
        self,
        store: Optional[ReportStore] = None,
        session_timeout: float = SESSION_TIMEOUT,
    ) -> None:
        self.store: ReportStore = store if store is not None else MemoryReportStore()
        self.session_timeout = session_timeout
        self.sessions: dict[str, Session] = {}

    # -- public API ---------------------------------------------------

    def expire(self, now: float) -> list[str]:
        """Drop sessions idle for longer than the timeout; return their numbers."""
        stale = [
            phone
            for phone, s in self.sessions.items()
            if now - s.last_active > self.session_timeout
        ]
        for phone in stale:
            del self.sessions[phone]
        return stale

    def cancel(self, phone: str) -> bool:
        """Discard an open session without saving anything. True if one existed."""
        return self.sessions.pop(phone, None) is not None

    def handle(self, phone: str, text: str, now: Optional[float] = None) -> Result:
        now = time.time() if now is None else now
        text = text.strip()
        self.expire(now)

        session = self.sessions.get(phone)
        if session is None:
            if START_KEYWORD not in text.lower():
                return Result("ignored")
            session = Session()
            self.sessions[phone] = session
        session.last_active = now

        if session.step == STEP_LANGUAGE:
            return self._language(session, text)
        if session.step == STEP_GROUP:
            return self._group(session, text)
        return self._answer(phone, session, text, now)

    # -- steps --------------------------------------------------------

    def _language(self, session: Session, text: str) -> Result:
        lang = content.LANGUAGE_CHOICES.get(text)
        if lang is None:
            return Result("language_menu", [Outgoing(content.LANGUAGE_MENU)])
        session.lang = lang
        session.step = STEP_GROUP
        first, second = content.group_list_parts(lang)
        return Result("language_selected", [Outgoing(first), Outgoing(second, MULTI_PART_DELAY)])

    def _group(self, session: Session, text: str) -> Result:
        lang = session.lang or "english"
        if _is_number(text) and 1 <= int(text) <= len(content.GROUP_NAMES):
            session.group = content.GROUP_NAMES[int(text) - 1]
            session.step = 1
            return Result("group_selected", [Outgoing(content.FOLLOWUP_QUESTIONS[lang][0])])
        first, second = content.group_list_parts(lang)
        return Result(
            "invalid_group",
            [Outgoing(content.INVALID_GROUP_PREFIX + first), Outgoing(second, MULTI_PART_DELAY)],
        )

    def _answer(self, phone: str, session: Session, text: str, now: float) -> Result:
        lang = session.lang or "english"
        if not _is_number(text):
            question = content.FOLLOWUP_QUESTIONS[lang][session.step - 1]
            return Result("invalid_answer", [Outgoing(content.INVALID_NUMBER_PREFIX + question)])

        session.answers.append(text)
        session.step += 1
        if session.step <= NUM_QUESTIONS:
            question = content.FOLLOWUP_QUESTIONS[lang][session.step - 1]
            return Result("answer_accepted", [Outgoing(question)])

        report = Report(phone, lang, session.group or "", tuple(session.answers), now)
        del self.sessions[phone]
        self.store.save(report)
        return Result("report_saved", [Outgoing(content.THANK_YOU)], report)
