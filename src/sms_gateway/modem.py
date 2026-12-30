"""GSM modem adapter for a Raspberry Pi gateway (AT commands over a serial port).

This is the only module that knows about hardware. It reads unread SMS from
the modem, hands each one to the :class:`~sms_gateway.engine.Conversation`,
and sends the replies back. It is not used by the browser demo.

Run on the Pi::

    pip install pyserial
    python -m sms_gateway.modem --port /dev/ttyUSB0 --csv vsla_reports.csv

The poll loop handles one SMS at a time. A modem can only do one thing at a
time anyway, so this removes the need for locks around the session table.
"""

from __future__ import annotations

import argparse
import re
import time
from dataclasses import dataclass
from datetime import datetime
from typing import Callable, Optional

from .engine import Conversation
from .storage import TIME_FORMAT, CsvReportStore

_CMGL_HEADER = re.compile(r'^\+CMGL:\s*(\d+),"[^"]*","([^"]*)"')


@dataclass(frozen=True)
class IncomingSms:
    index: str
    phone: str
    text: str


def parse_cmgl(output: str) -> list[IncomingSms]:
    """Parse the reply to ``AT+CMGL="REC UNREAD"`` into messages."""
    messages: list[IncomingSms] = []
    current: Optional[tuple[str, str]] = None
    body: list[str] = []

    def flush() -> None:
        if current is not None:
            messages.append(IncomingSms(current[0], current[1], "\n".join(body).strip()))

    for raw in output.splitlines():
        line = raw.strip()
        header = _CMGL_HEADER.match(line)
        if header:
            flush()
            current, body = (header.group(1), header.group(2)), []
        elif current is not None:
            if line in ("OK", "ERROR"):
                flush()
                current, body = None, []
            elif line:
                body.append(line)
    flush()
    return messages


class GsmModem:
    """Thin wrapper over a pyserial-like port (needs write/read_all/reset_*_buffer)."""

    def __init__(self, port, sleep: Callable[[float], None] = time.sleep,
                 log: Callable[[str], None] = print) -> None:
        self.port = port
        self.sleep = sleep
        self.log = log

    def command(self, command: str, wait: float = 0.8) -> str:
        self.port.reset_input_buffer()
        self.port.reset_output_buffer()
        self.port.write((command + "\r").encode())
        self.sleep(wait)
        return self.port.read_all().decode(errors="ignore")

    def start(self) -> None:
        self.command("AT")
        self.command("AT+CMGF=1")  # text mode

    def send_sms(self, phone: str, text: str, retries: int = 3, wait_after: float = 3.0) -> bool:
        """Send one SMS, retrying on failure. Returns True once the modem accepts it."""
        number = phone if phone.startswith("+") else "+" + phone
        for attempt in range(1, retries + 1):
            try:
                self.port.reset_input_buffer()
                self.port.reset_output_buffer()
                self.port.write(b"AT+CMGF=1\r")
                self.sleep(0.3)
                self.port.write(f'AT+CMGS="{number}"\r'.encode())
                self.sleep(0.5)
                self.port.write(text.encode() + b"\x1a")  # Ctrl-Z ends the message
                self.sleep(wait_after)
                reply = self.port.read_all().decode(errors="ignore")
                if "OK" in reply or "+CMGS" in reply:
                    self.log(f"[{datetime.now().strftime(TIME_FORMAT)}] Sent to {phone}: {text}")
                    return True
            except Exception as exc:  # serial hiccups should not kill the loop
                self.log(f"[send_sms] attempt {attempt} failed: {exc}")
            self.sleep(1.0)
        self.log(f"[send_sms] FAILED after {retries} attempts: {text}")
        return False

    def read_unread(self) -> list[IncomingSms]:
        return parse_cmgl(self.command('AT+CMGL="REC UNREAD"', wait=1.5))

    def delete(self, index: str) -> None:
        self.command(f"AT+CMGD={index}", wait=0.6)


def poll_once(conversation: Conversation, modem, now: Optional[float] = None,
              log: Callable[[str], None] = print) -> int:
    """Process every unread SMS once. Returns how many were handled."""
    handled = 0
    for sms in modem.read_unread():
        log(f"[{datetime.now().strftime(TIME_FORMAT)}] Received from {sms.phone}: {sms.text}")
        try:
            result = conversation.handle(sms.phone, sms.text, now)
            for out in result.messages:
                if out.delay:
                    modem.sleep(out.delay)
                modem.send_sms(sms.phone, out.text)
        except Exception as exc:
            log(f"[poll] error handling {sms.phone}: {exc}")
        finally:
            modem.delete(sms.index)
        handled += 1
    return handled


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the SMS gateway on a GSM modem.")
    parser.add_argument("--port", default="/dev/ttyUSB0")
    parser.add_argument("--baud", type=int, default=115200)
    parser.add_argument("--csv", default="vsla_reports.csv")
    parser.add_argument("--interval", type=float, default=5.0, help="seconds between polls")
    args = parser.parse_args()

    import serial  # imported here so the rest of the package needs no hardware library

    modem = GsmModem(serial.Serial(args.port, args.baud, timeout=1))
    modem.start()
    conversation = Conversation(CsvReportStore(args.csv))
    print(f"SMS gateway started (polling every {args.interval:g}s)...")
    while True:
        try:
            poll_once(conversation, modem)
            time.sleep(args.interval)
        except Exception as exc:
            print(f"[main] error: {exc}")
            time.sleep(5)


if __name__ == "__main__":
    main()
