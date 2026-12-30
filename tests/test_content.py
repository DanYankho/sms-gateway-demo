import pytest

from sms_gateway import content


def test_there_are_seventeen_distinct_groups():
    assert len(content.GROUP_NAMES) == 17
    assert len(set(content.GROUP_NAMES)) == 17


@pytest.mark.parametrize("lang", content.LANGUAGES)
def test_seven_questions_per_language(lang):
    assert len(content.FOLLOWUP_QUESTIONS[lang]) == len(content.REPORT_FIELDS) == 7


@pytest.mark.parametrize("lang", content.LANGUAGES)
def test_group_list_is_split_in_two_and_numbered(lang):
    first, second = content.group_list_parts(lang)
    assert first.startswith(content.GROUP_PROMPT[lang] + "\n\n1.  ")
    lines_one = first.split("\n\n", 1)[1].splitlines()
    lines_two = second.splitlines()
    assert len(lines_one) == 8 and len(lines_two) == 9
    # Single digits are padded with two spaces, double digits with one: "1.  x" / "10. x".
    assert lines_one[0] == f"1.  {content.GROUP_NAMES[0]}"
    assert lines_two[1] == f"10. {content.GROUP_NAMES[9]}"
    assert lines_two[-1] == f"17. {content.GROUP_NAMES[16]}"


@pytest.mark.parametrize("lang", content.LANGUAGES)
def test_money_questions_name_the_currency(lang):
    questions = content.FOLLOWUP_QUESTIONS[lang]
    assert "MWK" not in questions[0]  # head-count, not money
    assert all(q.endswith("(MWK)") for q in questions[1:])


def test_language_menu_matches_choices():
    for number, lang in content.LANGUAGE_CHOICES.items():
        assert f"{number}. {content.LANGUAGE_LABELS[lang]}" in content.LANGUAGE_MENU
