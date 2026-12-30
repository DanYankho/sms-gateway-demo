import pytest

from sms_gateway import Conversation, MemoryReportStore, content
from sms_gateway.engine import SESSION_TIMEOUT

PHONE = "+265999000001"
OTHER = "+265999000002"
ANSWERS = ["12", "5000", "1000", "2000", "1500", "200", "300"]


@pytest.fixture
def store():
    return MemoryReportStore()


@pytest.fixture
def bot(store):
    return Conversation(store)


def texts(result):
    return [m.text for m in result.messages]


def start(bot, lang_choice="1", group="5", phone=PHONE, now=0):
    bot.handle(phone, "VSLA", now)
    bot.handle(phone, lang_choice, now)
    return bot.handle(phone, group, now)


def test_message_without_keyword_is_ignored(bot):
    result = bot.handle(PHONE, "hello", 0)
    assert result.event == "ignored" and result.messages == []
    assert PHONE not in bot.sessions


@pytest.mark.parametrize("text", ["vsla", "VSLA", "  Vsla report ", "hi vsla"])
def test_keyword_starts_session_case_insensitive(bot, text):
    result = bot.handle(PHONE, text, 0)
    assert result.event == "language_menu"
    assert texts(result) == [content.LANGUAGE_MENU]
    assert bot.sessions[PHONE].step == -1


@pytest.mark.parametrize("choice, lang", [("1", "english"), ("2", "chichewa"), ("3", "tumbuka")])
def test_language_selection_sends_group_list_in_two_parts(bot, choice, lang):
    bot.handle(PHONE, "vsla", 0)
    result = bot.handle(PHONE, choice, 0)
    first, second = content.group_list_parts(lang)
    assert result.event == "language_selected"
    assert texts(result) == [first, second]
    assert result.messages[1].delay == 1.5  # parts are sent 1.5 s apart
    assert bot.sessions[PHONE].lang == lang and bot.sessions[PHONE].step == 0


@pytest.mark.parametrize("text", ["4", "english", "0", ""])
def test_invalid_language_repeats_menu(bot, text):
    bot.handle(PHONE, "vsla", 0)
    result = bot.handle(PHONE, text, 0)
    assert texts(result) == [content.LANGUAGE_MENU]
    assert bot.sessions[PHONE].step == -1


def test_valid_group_sets_name_and_asks_first_question(bot):
    result = start(bot, "1", "5")
    assert result.event == "group_selected"
    assert bot.sessions[PHONE].group == content.GROUP_NAMES[4]
    assert texts(result) == [content.FOLLOWUP_QUESTIONS["english"][0]]


@pytest.mark.parametrize("text", ["0", "18", "99", "abc", "-1", "3.5", "²", "٣"])
def test_invalid_group_repeats_list_with_prefix(bot, text):
    bot.handle(PHONE, "vsla", 0)
    bot.handle(PHONE, "2", 0)
    result = bot.handle(PHONE, text, 0)
    first, second = content.group_list_parts("chichewa")
    assert result.event == "invalid_group"
    assert texts(result) == [content.INVALID_GROUP_PREFIX + first, second]
    assert bot.sessions[PHONE].step == 0


def test_group_boundaries(bot):
    assert start(bot, "1", "1").event == "group_selected"
    assert start(bot, "1", "17", phone=OTHER).event == "group_selected"
    assert bot.sessions[OTHER].group == content.GROUP_NAMES[16]


@pytest.mark.parametrize("lang_choice, lang", [("1", "english"), ("2", "chichewa"), ("3", "tumbuka")])
def test_full_flow_asks_every_question_in_order_and_saves(bot, store, lang_choice, lang):
    start(bot, lang_choice, "5")
    questions = content.FOLLOWUP_QUESTIONS[lang]
    for i, answer in enumerate(ANSWERS[:-1]):
        result = bot.handle(PHONE, answer, 10)
        assert result.event == "answer_accepted"
        assert texts(result) == [questions[i + 1]]

    final = bot.handle(PHONE, ANSWERS[-1], 99)
    assert final.event == "report_saved"
    assert texts(final) == [content.THANK_YOU]
    assert PHONE not in bot.sessions  # session ends after the report

    assert len(store.reports) == 1
    report = store.reports[0]
    assert (report.phone, report.lang, report.group) == (PHONE, lang, content.GROUP_NAMES[4])
    assert list(report.answers) == ANSWERS
    assert report.timestamp == 99


@pytest.mark.parametrize("bad", ["abc", "25.50", "-5", "1,000", "", "²", "MK500"])
def test_invalid_answer_repeats_same_question_in_own_language(bot, store, bad):
    start(bot, "3", "1")
    bot.handle(PHONE, "12", 0)  # question 1 answered, now on question 2
    result = bot.handle(PHONE, bad, 0)
    assert result.event == "invalid_answer"
    assert texts(result) == [content.INVALID_NUMBER_PREFIX + content.FOLLOWUP_QUESTIONS["tumbuka"][1]]
    assert bot.sessions[PHONE].step == 2 and bot.sessions[PHONE].answers == ["12"]
    assert store.reports == []


def test_keyword_in_the_middle_of_a_session_counts_as_an_answer(bot):
    start(bot, "1", "5")
    assert bot.handle(PHONE, "vsla", 0).event == "invalid_answer"


def test_sessions_are_independent_per_phone(bot, store):
    start(bot, "1", "3", phone=PHONE)
    start(bot, "2", "9", phone=OTHER)
    assert bot.sessions[PHONE].lang == "english"
    assert bot.sessions[OTHER].lang == "chichewa"
    for answer in ANSWERS:
        bot.handle(OTHER, answer, 5)
    assert len(store.reports) == 1 and store.reports[0].phone == OTHER
    assert PHONE in bot.sessions


def test_session_expires_after_timeout(bot):
    bot.handle(PHONE, "vsla", 0)
    just_inside = bot.handle(PHONE, "1", SESSION_TIMEOUT)  # exactly 40 min is still alive
    assert just_inside.event == "language_selected"
    result = bot.handle(PHONE, "5", SESSION_TIMEOUT * 2 + 1)  # idle > 40 min
    assert result.event == "ignored"
    assert PHONE not in bot.sessions


def test_activity_resets_the_timeout(bot):
    bot.handle(PHONE, "vsla", 0)
    bot.handle(PHONE, "1", SESSION_TIMEOUT - 1)
    assert bot.handle(PHONE, "5", SESSION_TIMEOUT * 2 - 2).event == "group_selected"


def test_expire_returns_stale_numbers(bot):
    bot.handle(PHONE, "vsla", 0)
    bot.handle(OTHER, "vsla", 1000)
    assert bot.expire(SESSION_TIMEOUT + 1) == [PHONE]
    assert OTHER in bot.sessions


def test_cancel_discards_session_without_saving(bot, store):
    start(bot, "1", "5")
    bot.handle(PHONE, "12", 0)
    assert bot.cancel(PHONE) is True
    assert PHONE not in bot.sessions and store.reports == []
    assert bot.cancel(PHONE) is False  # nothing left to cancel
    assert bot.handle(PHONE, "5", 1).event == "ignored"


def test_new_session_can_start_after_expiry(bot):
    bot.handle(PHONE, "vsla", 0)
    later = SESSION_TIMEOUT + 100
    assert bot.handle(PHONE, "vsla", later).event == "language_menu"
