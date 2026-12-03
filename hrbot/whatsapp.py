"""WhatsApp Web automation with Selenium.

- Logs in with a saved Chrome profile (scan the QR code once).
- Watches one chat; every message has a stable id (data-id), so nothing is processed twice.
- Reads typed messages and voice notes. Voice audio is captured straight from the page,
  so no "Download" menu is needed (WhatsApp does not offer one for voice notes).
- Replies start with "HR Bot" so the bot never answers its own messages.
"""
import base64
import json
import logging
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import List

from selenium import webdriver
from selenium.common.exceptions import TimeoutException, WebDriverException
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

logger = logging.getLogger(__name__)

REPLY_TAG = "HR Bot"
REPLY_PREFIX = f"🤖 *{REPLY_TAG}*\n"

# Records every audio element WhatsApp plays, so we can read its blob: URL.
AUDIO_HOOK_JS = """
(function () {
  if (window.__hrAudioHook) return;
  window.__hrAudioHook = true;
  window.__hrAudio = [];
  const play = HTMLMediaElement.prototype.play;
  HTMLMediaElement.prototype.play = function () {
    try { window.__hrAudio.push({src: this.currentSrc || this.src, el: this}); } catch (e) {}
    return play.apply(this, arguments);
  };
})();
"""

SCAN_JS = """
const out = [];
const seen = new Set();
document.querySelectorAll('#main [data-id]').forEach(el => {
  const id = el.getAttribute('data-id');
  if (!id || seen.has(id) || el.parentElement.closest('[data-id]')) return;
  seen.add(id);
  // Text: outermost selectable spans inside the message body (not quoted replies).
  const body = el.querySelector('[data-pre-plain-text]');
  const parts = body ? Array.from(body.querySelectorAll('span.selectable-text'))
    .filter(s => !s.parentElement.closest('span.selectable-text')).map(s => s.innerText) : [];
  const voice = !!el.querySelector(
    '[data-icon="audio-play"], [data-icon="audio-download"], [data-icon^="ptt"], [data-icon*="audio"], ' +
    '[data-testid*="audio"], [data-testid*="ptt"], [aria-label*="voice message" i], [aria-label*="audio" i]');
  // Own messages: old ids start with "true_"; current WhatsApp labels them "You:" and shows ticks.
  const outgoing = /^true_/.test(id) || !!el.querySelector('.message-out, [data-icon="tail-out"], [data-testid="tail-out"]') ||
    Array.from(el.querySelectorAll('[aria-label]')).some(e =>
      /^\\s*(You:|Read|Delivered|Sent|Pending)\\s*$/i.test(e.getAttribute('aria-label')));
  out.push({id: id, text: parts.join('\\n'), voice: voice, outgoing: outgoing});
});
return out;
"""

FETCH_JS = """
const src = arguments[0], done = arguments[arguments.length - 1];
fetch(src).then(r => r.blob()).then(b => {
  const fr = new FileReader();
  fr.onload = () => done({ok: true, data: fr.result.split(',')[1], type: b.type});
  fr.onerror = () => done({ok: false, error: 'read failed'});
  fr.readAsDataURL(b);
}).catch(e => done({ok: false, error: String(e)}));
"""

FIND_CHAT_JS = """
const key = s => (s || '').toLowerCase().replace(/\\(you\\)/g, '').replace(/[^\\p{L}\\p{N}]/gu, '');
const want = key(arguments[0]);
for (const span of document.querySelectorAll('#side span[title], #pane-side span[title]')) {
  if (key(span.getAttribute('title')) === want) {
    return span.closest('[role="listitem"], [role="row"]') || span;
  }
}
return null;
"""

SEARCH_BOX = ("#side input[role='textbox'], #side input[type='text'], "
              "#side div[contenteditable='true'][role='textbox'], #side div[contenteditable='true']")

PLAY_SELECTORS = ('span[data-icon="audio-play"], span[data-icon="audio-download"], '
                  'button[aria-label*="Play" i], button[aria-label*="voice message" i]')


@dataclass
class Message:
    id: str
    text: str
    voice: bool
    outgoing: bool


def _xpath_literal(s: str) -> str:
    if "'" not in s:
        return f"'{s}'"
    if '"' not in s:
        return f'"{s}"'
    return "concat('" + s.replace("'", "', \"'\", '") + "')"


class WhatsAppClient:
    def __init__(self, settings):
        self.s = settings
        self.driver = None
        self.state_file = Path(settings.state_dir) / "processed_ids.json"
        self.seen = set()
        self.first_run = True

    # ------------------------------------------------------------ setup
    def start(self):
        Path(self.s.chrome_profile).mkdir(parents=True, exist_ok=True)
        Path(self.s.audio_dir).mkdir(parents=True, exist_ok=True)
        opts = Options()
        opts.add_argument(f"--user-data-dir={Path(self.s.chrome_profile).resolve()}")
        opts.add_argument("--disable-notifications")
        opts.add_argument("--mute-audio")  # voice notes are captured, not heard
        opts.add_argument("--autoplay-policy=no-user-gesture-required")
        opts.add_experimental_option("excludeSwitches", ["enable-automation"])
        self.driver = webdriver.Chrome(options=opts)
        self.driver.set_script_timeout(120)
        self.driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {"source": AUDIO_HOOK_JS})
        self.driver.get("https://web.whatsapp.com")
        self._load_state()

    def wait_for_login(self, timeout: int = 300):
        logger.info("Waiting for WhatsApp Web. If a QR code shows, scan it with your phone "
                    "(WhatsApp > Settings > Linked devices > Link a device).")
        WebDriverWait(self.driver, timeout).until(EC.presence_of_element_located((By.ID, "pane-side")))
        self.driver.execute_script(AUDIO_HOOK_JS)
        logger.info("WhatsApp Web is logged in.")
        time.sleep(3)

    def _find_chat(self, name: str, timeout: float):
        """Chat-list entry whose title matches name, ignoring case, spaces and invisible characters."""
        deadline = time.time() + timeout
        while time.time() < deadline:
            el = self.driver.execute_script(FIND_CHAT_JS, name)
            if el:
                return el
            time.sleep(1)
        return None

    def open_chat(self, name: str):
        d = self.driver
        el = self._find_chat(name, 8)
        if not el:
            logger.info("Chat not visible in the list, searching for '%s'...", name)
            box = WebDriverWait(d, 20).until(EC.element_to_be_clickable((By.CSS_SELECTOR, SEARCH_BOX)))
            box.click()
            box.send_keys(Keys.CONTROL, "a")
            box.send_keys(Keys.BACKSPACE)
            box.send_keys(name)
            el = self._find_chat(name, 20)
            if not el:
                raise RuntimeError(
                    f"WhatsApp chat '{name}' not found. Set CHAT_NAME in .env to the chat name as WhatsApp "
                    "shows it. For your own 'Message yourself' chat, use your own number, e.g. +92 300 1234567.")
        d.execute_script("arguments[0].scrollIntoView({block: 'center'});", el)
        ActionChains(d).move_to_element(el).click().perform()
        WebDriverWait(d, 15).until(EC.presence_of_element_located((By.CSS_SELECTOR, "#main footer")))
        time.sleep(2)
        logger.info("Opened chat: %s", name)

    # ------------------------------------------------------------ state
    def _load_state(self):
        if self.state_file.exists():
            try:
                self.seen = set(json.loads(self.state_file.read_text(encoding="utf-8")).get("ids", []))
                self.first_run = False
            except (ValueError, OSError):
                logger.warning("Could not read %s; starting fresh.", self.state_file)

    def _save_state(self):
        self.state_file.parent.mkdir(parents=True, exist_ok=True)
        ids = list(self.seen)[-5000:]
        self.state_file.write_text(json.dumps({"ids": ids}), encoding="utf-8")

    # ------------------------------------------------------------ reading
    def new_messages(self) -> List[Message]:
        items = self.driver.execute_script(SCAN_JS) or []
        if self.first_run:
            self.first_run = False
            if not self.s.process_existing:
                self.seen.update(i["id"] for i in items)
                self._save_state()
                logger.info("First run: %d old messages in this chat are skipped. Send a new one to test.", len(items))
                return []
        fresh = []
        for i in items:
            if i["id"] in self.seen:
                continue
            outgoing = bool(i.get("outgoing"))
            text = (i.get("text") or "").strip()
            if not i.get("voice") and not text:
                continue  # still loading, image, sticker... look again next poll
            self.seen.add(i["id"])
            if REPLY_TAG in text.split("\n", 1)[0]:
                continue  # one of the bot's own replies
            if outgoing and self.s.only_incoming:
                continue
            fresh.append(Message(i["id"], text, bool(i.get("voice")), outgoing))
        if fresh:
            self._save_state()
        return fresh

    def fetch_voice(self, msg_id: str, timeout: int = 60) -> str:
        """Play the voice note (muted) and save its audio. Returns the file path."""
        d = self.driver
        d.execute_script(AUDIO_HOOK_JS)
        before = d.execute_script("return window.__hrAudio.length")
        deadline = time.time() + timeout
        next_click = 0
        while time.time() < deadline:
            if time.time() >= next_click:
                el = d.find_element(By.CSS_SELECTOR, f'#main div[data-id="{msg_id}"]')
                d.execute_script("arguments[0].scrollIntoView({block: 'center'});", el)
                buttons = el.find_elements(By.CSS_SELECTOR, PLAY_SELECTORS)
                if not buttons:
                    raise RuntimeError("Play button not found on the voice message")
                d.execute_script("arguments[0].click();", buttons[0])
                next_click = time.time() + 8  # a not-yet-downloaded note may need a second click
            src = d.execute_script(
                "const a = window.__hrAudio; if (a.length <= arguments[0]) return null;"
                "const last = a[a.length - 1]; try { last.el.pause(); last.el.currentTime = 0; } catch (e) {}"
                "return last.el.currentSrc || last.el.src || last.src;", before)
            if src:
                result = d.execute_async_script(FETCH_JS, src)
                if not result or not result.get("ok"):
                    raise RuntimeError(f"Could not read audio: {result and result.get('error')}")
                kind = (result.get("type") or "").lower()
                ext = ".mp3" if "mpeg" in kind else ".m4a" if "mp4" in kind else ".webm" if "webm" in kind else ".ogg"
                path = Path(self.s.audio_dir) / f"voice_{datetime.now():%Y%m%d_%H%M%S_%f}{ext}"
                path.write_bytes(base64.b64decode(result["data"]))
                logger.info("Saved voice note: %s (%d KB)", path.name, path.stat().st_size // 1024)
                return str(path)
            time.sleep(0.5)
        raise TimeoutError("Voice note did not start playing")

    # ------------------------------------------------------------ sending
    def send(self, text: str):
        d = self.driver
        box = WebDriverWait(d, 10).until(EC.element_to_be_clickable(
            (By.CSS_SELECTOR, "#main footer div[contenteditable='true']")))
        box.click()
        lines = (REPLY_PREFIX + text).split("\n")
        for i, line in enumerate(lines):
            if line:
                # insertText supports emoji and Urdu, which send_keys does not.
                d.execute_script("document.execCommand('insertText', false, arguments[0]);", line)
            if i < len(lines) - 1:
                ActionChains(d).key_down(Keys.SHIFT).send_keys(Keys.ENTER).key_up(Keys.SHIFT).perform()
        time.sleep(0.3)
        box.send_keys(Keys.ENTER)
        time.sleep(1)
        logger.info("Reply sent: %s", text.replace("\n", " | ")[:200])
        # Remember the reply's id so it is never read back as a new message.
        for i in d.execute_script(SCAN_JS) or []:
            if REPLY_TAG in (i.get("text") or "").split("\n", 1)[0]:
                self.seen.add(i["id"])
        self._save_state()

    def is_alive(self) -> bool:
        try:
            _ = self.driver.title
            return True
        except WebDriverException:
            return False

    def quit(self):
        if self.driver:
            try:
                self.driver.quit()
            except WebDriverException:
                pass
