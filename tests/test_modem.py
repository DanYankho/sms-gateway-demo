from sms_gateway import Conversation, MemoryReportStore, content
from sms_gateway.modem import GsmModem, IncomingSms, parse_cmgl, poll_once

CMGL_OUTPUT = (
    'AT+CMGL="REC UNREAD"\r\r\n'
    '+CMGL: 3,"REC UNREAD","+265999000001",,"26/01/05,10:15:00+08"\r\n'
    "VSLA\r\n"
    '+CMGL: 4,"REC UNREAD","+265999000002",,"26/01/05,10:16:00+08"\r\n'
    "line one\r\nline two\r\n"
    "\r\nOK\r\n"
)


class FakeSerial:
    """Pretends to be a pyserial port and records everything written to it."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.written = []

    def reset_input_buffer(self): ...
    def reset_output_buffer(self): ...

    def write(self, data):
        self.written.append(data)

    def read_all(self):
        return self.replies.pop(0) if self.replies else b""


def modem_with(replies):
    sleeps = []
    return GsmModem(FakeSerial(replies), sleep=sleeps.append, log=lambda _: None), sleeps


def test_parse_cmgl_reads_index_phone_and_text():
    messages = parse_cmgl(CMGL_OUTPUT)
    assert messages == [
        IncomingSms("3", "+265999000001", "VSLA"),
        IncomingSms("4", "+265999000002", "line one\nline two"),
    ]


def test_parse_cmgl_with_no_messages():
    assert parse_cmgl('AT+CMGL="REC UNREAD"\r\r\nOK\r\n') == []


def test_send_sms_writes_the_at_sequence():
    modem, _ = modem_with([b"\r\n+CMGS: 7\r\n\r\nOK\r\n"])
    assert modem.send_sms("265999000001", "Hi") is True
    written = modem.port.written
    assert written[0] == b"AT+CMGF=1\r"
    assert written[1] == b'AT+CMGS="+265999000001"\r'  # "+" added when missing
    assert written[2] == b"Hi\x1a"  # Ctrl-Z terminates the message


def test_send_sms_retries_then_succeeds():
    modem, _ = modem_with([b"ERROR", b"OK"])
    assert modem.send_sms("+265999000001", "Hi") is True
    assert len(modem.port.written) == 6  # three writes per attempt


def test_send_sms_gives_up_after_retries():
    modem, _ = modem_with([b"ERROR"] * 3)
    assert modem.send_sms("+265999000001", "Hi", retries=3) is False


class FakeModem:
    def __init__(self, inbox):
        self.inbox, self.sent, self.deleted, self.sleeps = inbox, [], [], []

    def read_unread(self):
        return self.inbox

    def send_sms(self, phone, text):
        self.sent.append((phone, text))
        return True

    def delete(self, index):
        self.deleted.append(index)

    def sleep(self, seconds):
        self.sleeps.append(seconds)


def test_poll_once_replies_deletes_and_waits_between_parts():
    bot = Conversation(MemoryReportStore())
    modem = FakeModem([IncomingSms("1", "+265999000001", "vsla")])
    assert poll_once(bot, modem, now=0, log=lambda _: None) == 1
    assert modem.sent == [("+265999000001", content.LANGUAGE_MENU)]
    assert modem.deleted == ["1"]

    modem.inbox = [IncomingSms("2", "+265999000001", "1")]
    poll_once(bot, modem, now=1, log=lambda _: None)
    assert [t for _, t in modem.sent[1:]] == list(content.group_list_parts("english"))
    assert modem.sleeps == [1.5]
    assert modem.deleted == ["1", "2"]


def test_poll_once_deletes_message_even_if_handling_fails():
    class Boom(Conversation):
        def handle(self, *args, **kwargs):
            raise RuntimeError("boom")

    modem = FakeModem([IncomingSms("9", "+265999000001", "vsla")])
    poll_once(Boom(), modem, now=0, log=lambda _: None)
    assert modem.deleted == ["9"]
