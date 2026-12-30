import csv

from sms_gateway import CsvReportStore, Report
from sms_gateway.storage import CSV_HEADER


def make_report(n=1, answers=("12", "5000", "1000", "2000", "1500", "200", "300")):
    return Report(f"+26599900000{n}", "english", "Mtendere", tuple(answers), 1_700_000_000)


def test_header_matches_the_field_csv():
    assert CSV_HEADER == [
        "Phone", "Language", "Group", "Members", "Shares", "SocialFund",
        "LoansTaken", "LoansRepaid", "Interest", "Penalties", "Timestamp",
    ]


def test_row_layout_and_timestamp_format():
    row = make_report().to_row()
    assert row[:3] == ["+265999000001", "english", "Mtendere"]
    assert row[3:10] == ["12", "5000", "1000", "2000", "1500", "200", "300"]
    # "YYYY-MM-DD, HH:MM:SS"
    assert len(row[10]) == 20 and row[10][4] == "-" and row[10][10:12] == ", "


def test_short_answers_are_padded():
    assert make_report(answers=("1", "2")).to_row()[3:10] == ["1", "2", "", "", "", "", ""]


def test_csv_store_writes_header_once_and_appends(tmp_path):
    path = tmp_path / "reports.csv"
    store = CsvReportStore(path)
    store.save(make_report(1))
    store.save(make_report(2))
    rows = list(csv.reader(path.open(encoding="utf-8")))
    assert rows[0] == CSV_HEADER
    assert len(rows) == 3 and rows[1][0].endswith("1") and rows[2][0].endswith("2")
