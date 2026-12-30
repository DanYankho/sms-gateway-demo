# SMS reporting gateway: browser demo

Village savings groups in rural Malawi often have no smartphone and no internet. Their treasurers report each weekly meeting by **text message**, and a Raspberry Pi with a GSM modem collects the reports into a CSV file.

This repository is a cleaned-up, open version of that gateway. The conversation logic is separated from the hardware, so the same engine can run:

- on a **Raspberry Pi** with a GSM modem (`sms_gateway/modem.py`), or
- in **any browser**, with no server and no cost (`index.html`, using [Pyodide](https://pyodide.org) to run the Python engine on the page).

**Live demo:** https://danyankho.github.io/SMS-chatbot-via-serial-on-raspberry-pi/ (once published, see below)

All groups, phone numbers and reports in this repository are fictional.

## The conversation

A treasurer texts `VSLA`. The gateway then walks them through one report:

```
VSLA  →  choose language (1/2/3)  →  choose group (1–17)  →  7 numeric questions  →  saved
```

- Replies and questions are in **English, Chichewa or Chitumbuka**.
- Messages from numbers without an open session are ignored unless they contain `vsla`.
- Every answer must be a whole number; anything else repeats the same question.
- A session closes after **40 minutes** of silence.
- A finished report becomes one CSV row (`Phone, Language, Group, Members, Shares, SocialFund, LoansTaken, LoansRepaid, Interest, Penalties, Timestamp`).

The demo page lets a visitor choose how to try it:

- **Web form:** a guided form with one question per screen (language buttons, a group dropdown, then seven number fields). Behind the scenes, choosing "Chichewa" sends the same `2` a treasurer would text.
- **SMS simulator:** type texts and read the replies, exactly as on a basic phone, including how many SMS each reply costs.

Both drive the same engine and produce the same saved report, which can be downloaded as CSV. Only one interface is shown at a time, and every step fits the screen without scrolling.

## How it is built

```
            ┌──────────────────────────────────────────────┐
 SMS  ───▶  │  modem.py   GSM modem on a Raspberry Pi      │ ──┐
            └──────────────────────────────────────────────┘   │   handle(phone, text, now)
            ┌──────────────────────────────────────────────┐   ├──▶  engine.py  ──▶  [replies]
 Web  ───▶  │  web.py     browser adapter (Pyodide + JS)   │ ──┘     Conversation        │
            └──────────────────────────────────────────────┘                             ▼
                                                                                    storage.py
                                                                              CSV file  /  memory
```

| File | Role |
|---|---|
| `engine.py` | The conversation: sessions, validation, the 40-minute timeout. Takes `(phone, text, now)` and returns the texts to send. No hardware, files or clock inside. |
| `content.py` | Menus, group list and the 7 questions in three languages |
| `storage.py` | `Report`, plus `CsvReportStore` (field) and `MemoryReportStore` (demo and tests) |
| `sms.py` | Works out the encoding and the number of SMS parts for a text |
| `modem.py` | Serial/AT-command layer and the polling loop for a GSM modem |
| `web.py` | Adapter the page calls through Pyodide; returns JSON |

Design choices worth knowing:

- **The engine returns messages instead of sending them.** That makes it trivial to test and means adapters need no callbacks across the JavaScript and Python boundary.
- **The clock is a parameter**, so the 40-minute timeout is tested without waiting and the demo can "skip 41 minutes".
- **No threads in the modem loop.** A modem handles one command at a time, so messages are processed one by one, which removes the need for locks around the session table.
- **Storage is injectable.** The CSV format is unchanged; the demo keeps reports in memory and offers a download.

## Run it locally

```bash
python -m http.server 8000
# open http://localhost:8000
```

Opening `index.html` directly (a `file://` address) will not work because browsers block the Python files from loading.

## Tests

```bash
pip install pytest
pytest
```

The suite covers the full conversation in all three languages, every validation rule, session timeouts, the CSV format, SMS segment counting, the modem layer (against a fake serial port) and the JSON interface the page uses.

## Run on a Raspberry Pi

```bash
pip install pyserial
python -m sms_gateway.modem --port /dev/ttyUSB0 --csv vsla_reports.csv
```

The modem adapter is unit-tested against a fake serial port. Try it with your own modem and SIM before relying on it.

## Publish on GitHub Pages

1. Put these files in the root of the repository (if it already holds the original bot script, move that into a folder such as `original/` first).
2. In the repository, open **Settings → Pages**, choose **Deploy from a branch**, then `main` and `/ (root)`.
   The empty `.nojekyll` file in the repo root must be committed too: without it GitHub Pages skips files whose names start with an underscore, including `__init__.py`, and the demo fails to load with a 404.
3. After a minute the demo is live at `https://<your-username>.github.io/<repository-name>/`.

## Notes

- **Unicode in Chitumbuka.** The first Chitumbuka question contains the letter ŵ, which is not in the standard GSM 7-bit alphabet. A message with even one such character is sent as Unicode (70 characters per SMS instead of 160), and a modem in plain text mode may show it wrongly. The SMS view flags this.
- **Wording follows the field bot**, including the English-only language menu, "Invalid number." and the thank-you message. One deliberate change: the six money questions now end in "(MWK)" so the currency is explicit. Copy the same change into the bot's question lists if you want the two to match.
- **First load.** The page is usable straight away, while the Python runtime (about 6 MB over the wire) downloads in the background from the jsDelivr CDN, pinned to the version it was tested with. This happens once; the browser keeps a copy, so later visits start in seconds. On a slow connection the first visit takes longer.

## Licence

MIT. See `LICENSE`.
