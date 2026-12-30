from sms_gateway import content, sms


def test_short_ascii_is_one_gsm7_sms():
    assert sms.describe("Hello") == {"length": 5, "encoding": "GSM-7", "segments": 1}


def test_gsm7_limits():
    assert sms.describe("a" * 160)["segments"] == 1
    assert sms.describe("a" * 161)["segments"] == 2
    assert sms.describe("a" * 306)["segments"] == 2
    assert sms.describe("a" * 307)["segments"] == 3


def test_extended_characters_count_double():
    # "{" needs an escape, so 80 of them use 160 septets and 81 spill over.
    assert sms.describe("{" * 80)["segments"] == 1
    assert sms.describe("{" * 81)["segments"] == 2


def test_one_non_gsm_character_switches_to_ucs2():
    info = sms.describe("ŵ" + "a" * 69)
    assert info["encoding"] == "UCS-2" and info["segments"] == 1
    assert sms.describe("ŵ" + "a" * 70)["segments"] == 2


def test_chitumbuka_first_question_needs_ucs2():
    assert sms.describe(content.FOLLOWUP_QUESTIONS["tumbuka"][0])["encoding"] == "UCS-2"


def test_other_questions_are_plain_gsm7():
    for lang in ("english", "chichewa"):
        for question in content.FOLLOWUP_QUESTIONS[lang]:
            assert sms.describe(question)["encoding"] == "GSM-7"
