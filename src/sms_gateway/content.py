"""All the text the bot sends: menus, group list and the seven report questions.

The wording of the menus and questions comes from the production bot. The
Chichewa and Chitumbuka texts are kept as the field team wrote them, with one
addition: the money questions now end in "(MWK)" so the currency is explicit.
Only the group names are fictional.
"""

from __future__ import annotations

LANGUAGES = ("english", "chichewa", "tumbuka")

LANGUAGE_LABELS = {"english": "English", "chichewa": "Chichewa", "tumbuka": "Chitumbuka"}

LANGUAGE_MENU = "Choose your language:\n1. English\n2. Chichewa\n3. Chitumbuka"
LANGUAGE_CHOICES = {"1": "english", "2": "chichewa", "3": "tumbuka"}

# Fictional names (everyday Chichewa words). The real groups' names are kept
# out of this public repo on purpose; any resemblance to a real group is chance.
GROUP_NAMES = (
    "Mtendere",
    "Chiyembekezo",
    "Kuwala",
    "Mphatso",
    "Pamodzi",
    "Dalitso",
    "Thandizo",
    "Tikondane",
    "Ubale",
    "Mwayi",
    "Chitukuko",
    "Umodzi",
    "Kukula",
    "Chimwemwe",
    "Mawa",
    "Kupambana",
    "Moyo",
)

GROUP_PROMPT = {
    "english": "Choose your group number from the list below:",
    "chichewa": "Sankhani nambala la gulu yanu:",
    "tumbuka": "Sankhani nambala la gulu yanu:",
}

# Column headers of the CSV, in the same order as the questions below.
REPORT_FIELDS = (
    "Members",
    "Shares",
    "SocialFund",
    "LoansTaken",
    "LoansRepaid",
    "Interest",
    "Penalties",
)

FOLLOWUP_QUESTIONS = {
    # Question 1 is a head-count; questions 2 to 7 are money, marked "(MWK)".
    "english": (
        "Number of members present today",
        "Amount of shares collected today (MWK)",
        "Amount of social fund collected today (MWK)",
        "Amount borrowed today (MWK)",
        "Amount repaid today (MWK)",
        "Interest paid today (MWK)",
        "Amount paid for penalties, latecomers and absentees (MWK)",
    ),
    "chichewa": (
        "Anthu omwe anabwera lero",
        "Ndalama za ma sheya zotoleledwa lero (MWK)",
        "Ndalama zadzidzidzi zatoleredwa lero (MWK)",
        "Ndalama zomwe zabwerekedwa (MWK)",
        "Ndalama zomwe zabwenzedwa (MWK)",
        "Ndalama za chiongola dzanja yomwe yapelekedwa lero (MWK)",
        "Ndalama za chilango zomwe zaperekedwa, ochedwa ndi ojomba (MWK)",
    ),
    "tumbuka": (
        "Nambala ya ŵanthu agha wangwiza mwahuno ku gulu",
        "Ndalama ya masheya iyo yasonkheka yamwahuno (MWK)",
        "Ndalama ya zizizi iyo yasonkheka yamwahuno (MWK)",
        "Ndalama iyo yabwerekeka mwahuno (MWK)",
        "Ndalama za ngongoli izo zawezgeka (MWK)",
        "Ndalama ya interest iyo yasonkheka mwahuno (MWK)",
        "Ndalama iyo yasonkheka lero mu vilango/kubuda (MWK)",
    ),
}

INVALID_GROUP_PREFIX = "Invalid group number. "
INVALID_NUMBER_PREFIX = "Invalid number. "
THANK_YOU = "Thank you! Your report has been received and saved."


def group_list_parts(lang: str) -> tuple[str, str]:
    """The group list, split in two so each part fits an SMS (as in the field bot)."""

    def line(number: int) -> str:
        return f"{number}.".ljust(4) + GROUP_NAMES[number - 1]

    first = GROUP_PROMPT[lang] + "\n\n" + "\n".join(line(n) for n in range(1, 9))
    second = "\n".join(line(n) for n in range(9, len(GROUP_NAMES) + 1))
    return first, second
