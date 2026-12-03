# WhatsApp HR Bot

HR sends a **voice note or text in Urdu, Roman Urdu or English** on WhatsApp. The bot:

1. downloads the voice note and turns it into text (Whisper),
2. works out whether it is **new data** or a **question**,
3. saves people to **Google Sheets** (Name, Field, Supervisor, Registration Date), with no duplicates,
4. assigns the **supervisor** automatically from the field,
5. creates **new columns** automatically when a new kind of detail is mentioned (e.g. Joining Date),
6. answers **questions** from the sheet and replies on WhatsApp.

| You send | Bot does |
|---|---|
| "Aaj 3 students register hue hain. Bilal web development, Hamza graphic design, Sara data science." | Saves 3 rows, supervisors Usman / Sara / Hamza |
| "Ali web development aur joining date 10 March hai." | Saves Ali, creates a **Joining Date** column if missing |
| "Daniel ki salary 38 hazar aur commission 5000" | Updates Daniel's row (adds Salary / Commission columns) |
| "April mein kitne students register hue?" | "April mein total 42 students register hue." |
| "Usman ke under kitne students hain?" | "Supervisor Usman ke under total 18 students registered hain." |
| "Daniel ki salary kitni hai?" | "Daniel ki salary 38,000 PKR hai." |
| "Fatima ka supervisor kon hai?" | "Fatima Data Science field mein registered hai aur supervisor Hamza hai." |

## Setup (Windows)

1. Install **Python 3.10+** and **Google Chrome**.
2. In this folder:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   copy .env.example .env
   ```
3. Fill in `.env` (see below).

### Google Sheets setup

1. Go to <https://console.cloud.google.com/>, create a project, and enable the **Google Sheets API**.
2. *APIs & Services → Credentials → Create credentials → Service account*. Open it → *Keys → Add key → JSON*.
   Save the file in this folder as `credentials.json`.
3. Open your Google Sheet → **Share** → paste the service account's email (`...@...iam.gserviceaccount.com`) → **Editor**.
4. Put the sheet ID (the long part of its URL) in `.env` as `SPREADSHEET_ID`.

The bot sets up the header row itself. An existing sheet keeps its columns; missing ones are added.

### Voice notes (speech-to-text)

Voice notes are captured from WhatsApp Web and turned into text with **Whisper**:

- `TRANSCRIBER=local` (default): Whisper runs **on this computer**, free and offline. The model
  (`WHISPER_MODEL=small`, ~460 MB) downloads once on first start. About 8 seconds per voice note on a normal CPU.
  Needs the Microsoft Visual C++ runtime: `winget install Microsoft.VCRedist.2015+.x64`.
- `TRANSCRIBER=groq`: Whisper large-v3 on Groq's free tier, the most accurate for Urdu. Needs `GROQ_API_KEY`.
  If Groq can't be reached, the bot automatically uses the local model instead.

`WHISPER_TASK=translate` (default) makes Whisper write names in Latin letters ("Bilal", not "بلال").

### AI key (optional, free, recommended)

Get a free key at <https://console.groq.com/keys> and set `GROQ_API_KEY` in `.env`.
With it, free-form sentences are understood by an AI model (`GROQ_MODEL`). Without it (or if Groq is down),
built-in rules handle Urdu, Roman Urdu and English in the usual sentence patterns, including common typos and
misheard names. **Everything in the requirements works without any paid API.**

### Supervisors and fields

Edit `config/supervisor_mapping.json`: each field has a supervisor and the spellings it may be spoken as.

## Run

```powershell
python main.py
```

Chrome opens WhatsApp Web. The first time, scan the QR code (*WhatsApp → Settings → Linked devices*).
The login is saved in `chrome_profile/`. The bot opens the chat named in `CHAT_NAME` and answers new messages.
Old messages already in the chat are skipped on the first start.

Test without WhatsApp:

```powershell
python main.py --console --local        # type messages, saves to data/hr_data.csv
python main.py --console                # same, but uses the Google Sheet
python main.py --audio voice.ogg        # process one audio file like a voice note
python -m unittest discover -s tests -v # automated tests
```

## Requirements checklist

| Requirement | Where | Checked by |
|---|---|---|
| 4.1 Voice notes in Urdu via WhatsApp, several people per message | `whatsapp.py`, `transcriber.py`, `extractor.py` | `test_bulk_voice_message`, `test_real_voice_transcript`, live test |
| 4.2 Google Sheets, no duplicates, automatic date | `store.py` | `test_no_duplicates`, `test_bulk_voice_message` |
| 4.3 New columns created automatically (Joining Date, Salary, ...) | `store.py` `ensure_columns` | `test_dynamic_joining_date_column` |
| 4.4 Supervisor assigned from the field | `config/supervisor_mapping.json` | `test_bulk_voice_message` |
| 4.5 Questions: counts by month / today / field / supervisor, salary, commission, a person's field and supervisor | `queries.py` | `test_month_count` ... `test_individual_supervisor` |
| Replies sent back on WhatsApp | `whatsapp.py` `send` | live test |

## Keeping it running (deployment)

- Run `python main.py` on a computer that stays on, with internet. Keep the Chrome window it opens (you may minimise it).
- To start it automatically after a restart: Windows **Task Scheduler** → *Create Basic Task* → *When I log on* →
  program `<folder>\.venv\Scripts\python.exe`, argument `main.py`, *Start in* `<folder>`.
- If WhatsApp logs out, the bot waits for the QR code: scan it again from your phone.

## Troubleshooting

| Problem | Fix |
|---|---|
| `SessionNotCreatedException` / Chrome won't start | A bot Chrome window is still open. Close it (or end `chrome.exe` / `chromedriver.exe`) and start again. |
| "Chat not found" | `CHAT_NAME` must match the chat title exactly (for your own "Message yourself" chat: your number as shown, e.g. `+92 300 1234567`). |
| Voice note replies "Error: ... ctranslate2 / DLL" | Install the VC++ runtime (see *Voice notes*). |
| Wrong words heard | Speak clearly in short sentences ("Bilal web development"). Use `TRANSCRIBER=groq` for the best accuracy. |
| `Filename too long` on Windows | Keep the project in a short path, e.g. `C:\hr_bot`, and run `git config --global core.longpaths true`. |

## Notes

- Keep the computer on and Chrome open; WhatsApp may ask for the QR code again now and then.
- **Never commit `chrome_profile/`, `credentials.json` or `.env`.** They give access to the WhatsApp account,
  the sheet and the AI key. They are in `.gitignore`.
- WhatsApp Web automation is unofficial. For large-scale use, the official WhatsApp Business API is the safer route.

## Project layout

```
main.py                     entry point
hrbot/config.py             settings from .env
hrbot/whatsapp.py           WhatsApp Web (Selenium): read messages, capture voice notes, send replies
hrbot/transcriber.py        speech-to-text (Whisper, local or Groq)
hrbot/extractor.py          understands a message: data or question (AI or built-in rules)
hrbot/store.py              Google Sheets / CSV: dynamic columns, no duplicates
hrbot/queries.py            answers questions from the sheet
hrbot/processor.py          message -> reply
config/supervisor_mapping.json   fields, spellings and supervisors
admin_dashboard/            web dashboard (Flask API + React)
tests/test_bot.py           offline tests of the requirement examples
```
