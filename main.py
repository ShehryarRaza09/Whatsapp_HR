"""WhatsApp HR bot.

    python main.py                    run the bot on WhatsApp Web
    python main.py --console          type messages here instead of WhatsApp (uses the sheet)
    python main.py --console --local  same, but saves to data/hr_data.csv instead of Google Sheets
    python main.py --audio note.ogg   transcribe a voice file and process it like a WhatsApp voice note
"""
import argparse
import logging
import sys
import time

from hrbot.config import settings
from hrbot.extractor import Extractor
from hrbot.fields import FieldCatalog
from hrbot.processor import MessageProcessor
from hrbot.store import make_store
from hrbot.transcriber import Transcriber

for stream in (sys.stdout, sys.stderr):
    try:
        stream.reconfigure(encoding="utf-8")  # Urdu and emoji in the Windows console
    except AttributeError:
        pass

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s",
                    handlers=[logging.StreamHandler(sys.stdout)])
for noisy in ("httpx", "urllib3", "selenium", "faster_whisper"):
    logging.getLogger(noisy).setLevel(logging.WARNING)
logger = logging.getLogger("main")


def build(force_local: bool):
    groq_client = None
    if settings.groq_api_key:
        from groq import Groq
        groq_client = Groq(api_key=settings.groq_api_key)
        logger.info("AI understanding: Groq (%s)", settings.groq_model)
    else:
        logger.info("AI understanding: built-in rules (set GROQ_API_KEY in .env for free-form Urdu)")
    catalog = FieldCatalog()
    store = make_store(settings, force_local=force_local)
    processor = MessageProcessor(store, Extractor(catalog, groq_client, settings.groq_model), catalog)
    return processor, Transcriber(settings, groq_client)


def run_console(processor):
    print("Type a message (or 'exit'). Examples:")
    print("  Aaj 3 students register hue hain. Bilal web development, Hamza graphic design, Sara data science.")
    print("  Usman ke under kitne students hain?")
    while True:
        try:
            text = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if text.lower() in ("exit", "quit"):
            break
        if text:
            print("Bot:", processor.handle(text))


def run_whatsapp(processor, transcriber):
    from hrbot.whatsapp import WhatsAppClient

    if not settings.chat_name:
        sys.exit("CHAT_NAME is empty. Put the WhatsApp chat or group name in the .env file.")
    transcriber.warm_up()
    wa = WhatsAppClient(settings)
    wa.start()
    try:
        wa.wait_for_login()
        wa.open_chat(settings.chat_name)
        logger.info("Listening to '%s'. Press Ctrl+C to stop.", settings.chat_name)
        while True:
            if not wa.is_alive():
                logger.error("Chrome was closed. Stopping.")
                break
            try:
                for msg in wa.new_messages():
                    handle_message(wa, processor, transcriber, msg)
            except Exception as e:  # keep running if WhatsApp's page changes for a moment
                logger.exception("Error while reading messages: %s", e)
                time.sleep(5)
            time.sleep(settings.poll_seconds)
    except KeyboardInterrupt:
        logger.info("Stopped by user.")
    finally:
        wa.quit()


def handle_message(wa, processor, transcriber, msg):
    try:
        if msg.voice:
            logger.info("Voice note received (%s)", msg.id)
            path = wa.fetch_voice(msg.id)
            text = transcriber.transcribe(path)
            if not text:
                wa.send("🎤 Voice note samajh nahi aaya. Dobara bhejein.")
                return
            reply = f"🎤 _{text}_\n\n" + processor.handle(text)
        else:
            logger.info("Text received: %s", msg.text)
            reply = processor.handle(msg.text)
        wa.send(reply)
    except Exception as e:
        logger.exception("Could not process message %s", msg.id)
        try:
            wa.send(f"❌ Error: {e}")
        except Exception:
            pass


def main():
    ap = argparse.ArgumentParser(description="WhatsApp HR bot")
    ap.add_argument("--console", action="store_true", help="type messages in this window instead of WhatsApp")
    ap.add_argument("--local", action="store_true", help="save to a local CSV file instead of Google Sheets")
    ap.add_argument("--audio", help="process one audio file as a voice note")
    args = ap.parse_args()

    processor, transcriber = build(force_local=args.local)
    if args.audio:
        text = transcriber.transcribe(args.audio)
        print("Heard:", text)
        print("Bot:", processor.handle(text))
    elif args.console:
        run_console(processor)
    else:
        run_whatsapp(processor, transcriber)


if __name__ == "__main__":
    main()
