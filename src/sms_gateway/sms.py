"""How many SMS a text really costs, and which encoding it needs.

A message made only of GSM 7-bit characters fits 160 characters in one SMS
(153 per part when split). One character outside that alphabet, such as
the Chitumbuka letter w-circumflex, switches the whole message to UCS-2:
70 characters per SMS (67 per part).
"""

from __future__ import annotations

import math

_GSM7_BASIC = frozenset(
    "@£$¥èéùìòÇ\nØø\rÅåΔ_ΦΓΛΩΠΨΣΘΞÆæßÉ !\"#¤%&'()*+,-./0123456789:;<=>?"
    "¡ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÑÜ§¿abcdefghijklmnopqrstuvwxyzäöñüà"
)
# These count as two septets because they need an escape character.
_GSM7_EXTENDED = frozenset("^{}\\[~]|€")


def describe(text: str) -> dict:
    """Return length, encoding and number of SMS parts for ``text``."""
    if all(ch in _GSM7_BASIC or ch in _GSM7_EXTENDED for ch in text):
        units = sum(2 if ch in _GSM7_EXTENDED else 1 for ch in text)
        single, multi, encoding = 160, 153, "GSM-7"
    else:
        units = len(text)
        single, multi, encoding = 70, 67, "UCS-2"
    parts = 1 if units <= single else math.ceil(units / multi)
    return {"length": len(text), "encoding": encoding, "segments": parts}
