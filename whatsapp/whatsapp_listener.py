import logging
import time
import json
import os
import random
from pathlib import Path
from datetime import datetime
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.keys import Keys
from .media_downloader import MediaDownloader
from .message_parser import MessageParser

import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from query_handler import QueryHandler

try:
    import whisper
    WHISPER_AVAILABLE = True
except ImportError:
    WHISPER_AVAILABLE = False

logger = logging.getLogger(__name__)

class WhatsAppListener:
    def __init__(self, driver, chat_name, sheet_manager, groq_client=None):
        self.driver = driver
        self.chat_name = chat_name.strip()
        self.sheet_manager = sheet_manager
        self.groq_client = groq_client
        self.processed_ids = set()
        self.running = True
        self.poll_interval = 5
        self.downloader = MediaDownloader()
        self.parser = MessageParser()
        self.query_handler = QueryHandler(sheet_manager)
        self.whisper_model = None
        if WHISPER_AVAILABLE:
            try:
                self.whisper_model = whisper.load_model("base")
                logger.info("✅ Whisper model loaded")
            except Exception as e:
                logger.warning(f"⚠️ Whisper load failed: {e}")
        self.processed_ids_file = "processed_ids.json"
        self.memory_file = "bot_memory.json"
        self._load_processed_ids()
        self._load_memory()
    
    def _load_processed_ids(self):
        try:
            if Path(self.processed_ids_file).exists():
                with open(self.processed_ids_file, 'r') as f:
                    data = json.load(f)
                    self.processed_ids = set(data.get('ids', []))
                    logger.info(f"✅ Loaded {len(self.processed_ids)} processed IDs from memory")
            else:
                logger.info("📭 No processed IDs file found. Starting fresh.")
        except Exception as e:
            logger.warning(f"⚠️ Could not load processed IDs: {e}")
    
    def _load_memory(self):
        try:
            if Path(self.memory_file).exists():
                with open(self.memory_file, 'r') as f:
                    self.memory = json.load(f)
                    logger.info(f"✅ Bot memory loaded: {self.memory.get('total_processed', 0)} total processed")
            else:
                self.memory = {
                    'total_processed': 0,
                    'last_run': None,
                    'processed_today': 0,
                    'last_message_time': None
                }
                logger.info("📭 No memory file found. Creating new memory.")
        except Exception as e:
            logger.warning(f"⚠️ Could not load memory: {e}")
            self.memory = {
                'total_processed': 0,
                'last_run': None,
                'processed_today': 0,
                'last_message_time': None
            }
    
    def _save_memory(self):
        try:
            self.memory['last_run'] = datetime.now().isoformat()
            self.memory['total_processed'] = len(self.processed_ids)
            today = datetime.now().strftime('%Y-%m-%d')
            self.memory['processed_today'] = sum(1 for _ in self.processed_ids if today in str(_))
            with open(self.memory_file, 'w') as f:
                json.dump(self.memory, f, indent=2)
        except Exception as e:
            logger.warning(f"⚠️ Could not save memory: {e}")
    
    def _save_processed_ids(self):
        try:
            with open(self.processed_ids_file, 'w') as f:
                json.dump({'ids': list(self.processed_ids)}, f)
            self._save_memory()
        except Exception as e:
            logger.warning(f"⚠️ Could not save processed IDs: {e}")
    
    def select_chat(self):
        try:
            time.sleep(3)
            chat_name = self.chat_name.strip()
            logger.info(f"🔍 Searching for chat: '{chat_name}'")
            
            selectors = [
                f"//span[@title='{chat_name}']",
                f"//div[@title='{chat_name}']",
                f"//span[contains(text(), '{chat_name}')]",
                f"//div[contains(text(), '{chat_name}')]",
                f"//span[text()='{chat_name}']",
                f"//div[text()='{chat_name}']"
            ]
            
            for selector in selectors:
                try:
                    logger.info(f"🔍 Trying selector: {selector}")
                    chat = WebDriverWait(self.driver, 10).until(
                        EC.element_to_be_clickable((By.XPATH, selector))
                    )
                    chat.click()
                    logger.info(f"✅ Selected chat: {chat_name}")
                    return True
                except Exception as e:
                    logger.debug(f"Selector {selector} failed: {e}")
                    continue
            
            logger.error(f"❌ Could not find chat: {chat_name}")
            return False
            
        except Exception as e:
            logger.error(f"❌ Error selecting chat: {e}")
            return False
    
    def get_messages(self):
        try:
            time.sleep(1)
            elements = self.driver.find_elements(By.CSS_SELECTOR, 'div[role="row"]')
            return elements if elements else []
        except Exception as e:
            logger.debug(f"Error getting messages: {e}")
            return []
    
    def get_msg_id(self, element):
        try:
            for attr in ['data-msgid', 'data-id', 'id']:
                val = element.get_attribute(attr)
                if val:
                    return f"{attr}_{val}"
            return f"fallback_{time.time()}_{hash(str(element))}"
        except:
            return f"fallback_{time.time()}_{hash(str(element))}"
    
    def is_voice(self, element):
        try:
            return self.parser.is_voice_message(element)
        except:
            return False
    
    def send_reply(self, message):
        try:
            logger.info(f"📤 Reply: {message}")
            try:
                time.sleep(1)
                input_box = None
                selectors = [
                    'div[data-testid="conversation-compose-box-input"]',
                    'div[contenteditable="true"][role="textbox"]',
                    'div[aria-label="Type a message"]',
                    'div[spellcheck="true"]'
                ]
                for selector in selectors:
                    try:
                        input_box = self.driver.find_element(By.CSS_SELECTOR, selector)
                        if input_box:
                            break
                    except:
                        continue
                if not input_box:
                    logger.warning("⚠️ Could not find input box")
                    return
                input_box.click()
                time.sleep(0.5)
                input_box.clear()
                input_box.send_keys(message)
                time.sleep(0.5)
                send_selectors = [
                    'button[data-testid="compose-btn-send"]',
                    'button[aria-label="Send"]',
                    'button[data-icon="send"]'
                ]
                send_button = None
                for selector in send_selectors:
                    try:
                        send_button = self.driver.find_element(By.CSS_SELECTOR, selector)
                        if send_button:
                            break
                    except:
                        continue
                if send_button:
                    send_button.click()
                else:
                    input_box.send_keys(Keys.ENTER)
                time.sleep(1)
                logger.info("✅ Reply sent")
            except Exception as e:
                logger.warning(f"⚠️ Could not send reply: {e}")
        except Exception as e:
            logger.error(f"❌ Failed to send reply: {e}")
    
    def transcribe_audio(self, audio_path):
        try:
            logger.info("🎤 Transcribing with Whisper...")
            if not os.path.exists(audio_path):
                logger.warning(f"⚠️ Audio file not found: {audio_path}")
                return None
            file_size = os.path.getsize(audio_path)
            if file_size < 1000:
                logger.warning(f"⚠️ Audio file too small ({file_size} bytes)")
                return None
            if self.whisper_model:
                try:
                    result = self.whisper_model.transcribe(audio_path, language='urdu', task='transcribe')
                    text = result['text'].strip()
                    if text:
                        logger.info(f"📝 Whisper: {text}")
                        return text
                    else:
                        logger.warning("⚠️ Whisper returned empty text")
                        return None
                except Exception as e:
                    logger.warning(f"⚠️ Whisper failed: {e}")
                    return None
            else:
                logger.warning("⚠️ Whisper not available")
                return None
        except Exception as e:
            logger.error(f"❌ Transcription failed: {e}")
            return None
    
    def process_message(self, element, msg_id, index, total):
        logger.info(f"🎵 [{index}/{total}] Processing...")
        audio_path = self.downloader.download_voice_message(self.driver, element)
        if not audio_path:
            return False
        time.sleep(1)
        text = self.transcribe_audio(audio_path)
        if not text:
            logger.warning(f"⚠️ [{index}/{total}] Transcription failed")
            return False
        time.sleep(1)
        data = self.parser.parse_message(text)
        if data:
            result = self.sheet_manager.save_entry(data)
            if result:
                logger.info(f"✅ [{index}/{total}] COMPLETE!")
                self.send_reply(f"✅ Saved {data['name']}\n📚 {data['field']}\n👤 {result['supervisor']}")
                return True
            else:
                self.send_reply("❌ Could not save data. Check if already exists.")
                return False
        query_response = self.query_handler.handle_query(text)
        if query_response:
            logger.info(f"❓ Query answered: {query_response}")
            self.send_reply(query_response)
            return True
        logger.info(f"⏭️ [{index}/{total}] No valid data or query")
        self.send_reply("❌ No valid data or query detected. Provide Name and Field or ask a question.")
        return False
    
    def process_all_messages(self):
        try:
            messages = self.get_messages()
            if not messages:
                return
            new_voice_messages = []
            skipped_count = 0
            for msg in messages:
                try:
                    msg_id = self.get_msg_id(msg)
                    if msg_id in self.processed_ids:
                        skipped_count += 1
                        continue
                    if not self.is_voice(msg):
                        continue
                    new_voice_messages.append((msg, msg_id))
                except Exception as e:
                    logger.debug(f"Error checking message: {e}")
                    continue
            if not new_voice_messages:
                total_processed = len(self.processed_ids)
                logger.info(f"📭 No new voice messages. Total processed: {total_processed} (skipped {skipped_count} old messages)")
                return
            new_voice_messages.reverse()
            total = len(new_voice_messages)
            total_processed = len(self.processed_ids)
            logger.info(f"🎵 Found {total} NEW voice messages")
            logger.info(f"📊 Total processed so far: {total_processed}")
            logger.info(f"📊 Skipped {skipped_count} already-processed messages")
            processed_count = 0
            for index, (msg, msg_id) in enumerate(new_voice_messages, 1):
                try:
                    logger.info(f"📨 [{index}/{total}] Processing new message...")
                    success = self.process_message(msg, msg_id, index, total)
                    self.processed_ids.add(msg_id)
                    self._save_processed_ids()
                    if success:
                        processed_count += 1
                    if index < total:
                        time.sleep(3)
                except Exception as e:
                    logger.error(f"❌ Error: {e}")
                    self.processed_ids.add(msg_id)
                    self._save_processed_ids()
            self._save_memory()
            logger.info(f"🎉 Processed {processed_count}/{total} new messages")
            logger.info(f"📊 Total processed all time: {len(self.processed_ids)}")
            if processed_count > 0:
                self.send_reply(f"✅ Processed {processed_count} new voice messages. Total: {len(self.processed_ids)}")
        except Exception as e:
            logger.error(f"❌ Error in process_all_messages: {e}")
    
    def listen(self):
        try:
            if not self.select_chat():
                logger.error("Failed to select chat")
                return
            total_processed = len(self.processed_ids)
            last_run = self.memory.get('last_run', 'Never')
            logger.info(f"👂 Listening in {self.chat_name}...")
            logger.info(f"📊 Memory: {total_processed} messages already processed")
            logger.info(f"📊 Last run: {last_run}")
            self.process_all_messages()
            while self.running:
                try:
                    time.sleep(self.poll_interval)
                    self.process_all_messages()
                except KeyboardInterrupt:
                    self.running = False
                    break
                except Exception as e:
                    logger.error(f"❌ Loop error: {e}")
                    time.sleep(5)
        except KeyboardInterrupt:
            logger.info("🛑 Stopped")
        except Exception as e:
            logger.error(f"❌ Listener error: {e}")
        finally:
            self._save_processed_ids()
            self._save_memory()
            logger.info(f"📊 Final memory: {len(self.processed_ids)} total messages processed")
