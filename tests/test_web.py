import json
import re
from pathlib import Path

from sms_gateway import content, web

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = ROOT / "src" / "sms_gateway"
PHONE = "+265999000001"


def send(text, now=0.0, phone=PHONE):
    return json.loads(web.send(phone, text, now))


def test_reset_returns_static_content_for_the_page():
    data = json.loads(web.reset())
    assert data["state"] == {"sessions": {}, "reports": []}
    assert data["content"]["group_count"] == 17
    assert len(data["content"]["questions"]["tumbuka"]) == 7
    assert data["content"]["csv_header"][0] == "Phone"
    assert data["content"]["group_names"] == list(content.GROUP_NAMES)


def test_send_returns_messages_with_sms_info_and_session_state():
    web.reset()
    out = send("vsla")
    assert out["event"] == "language_menu"
    assert out["messages"][0]["text"] == content.LANGUAGE_MENU
    assert out["messages"][0]["segments"] == 1
    assert out["state"]["sessions"][PHONE]["step"] == -1


def test_full_session_through_the_json_api():
    web.reset()
    send("vsla"), send("3"), send("1")
    last = None
    for answer in ["12", "5000", "1000", "2000", "1500", "200", "300"]:
        last = send(answer)
    assert last["event"] == "report_saved"
    assert last["state"]["sessions"] == {}
    report = last["state"]["reports"][0]
    assert report["lang"] == "tumbuka" and report["group"] == content.GROUP_NAMES[0]


def test_tick_expires_idle_sessions():
    web.reset()
    send("vsla", now=0)
    out = json.loads(web.tick(41 * 60))
    assert out["expired"] == [PHONE] and out["state"]["sessions"] == {}


def test_cancel_drops_only_that_phones_session():
    web.reset()
    send("vsla"), send("vsla", phone="+265999000002")
    out = json.loads(web.cancel(PHONE))
    assert list(out["state"]["sessions"]) == ["+265999000002"]


def test_index_html_loads_every_package_module():
    """index.html fetches each module by name; a missing one breaks the demo."""
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    match = re.search(r"const MODULES = \[(.*?)\];", html, re.S)
    assert match, "MODULES list not found in index.html"
    listed = set(re.findall(r'"(\w+\.py)"', match.group(1)))
    assert listed == {p.name for p in PACKAGE.glob("*.py")}
