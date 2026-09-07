import logging
import time
import os
from dotenv import load_dotenv
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import groq
from database.sheet_manager import SheetManager
from whatsapp.whatsapp_listener import WhatsAppListener

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class WhatsAppBot:
    def __init__(self):
        self.driver = None
        self.chat_name = os.getenv('CHAT_NAME', 'Mama')
        self.sheet_id = os.getenv('SPREADSHEET_ID')
        self.groq_api_key = os.getenv('GROQ_API_KEY')
        self.groq_client = None
        if self.groq_api_key:
            self.groq_client = groq.Groq(api_key=self.groq_api_key)
            logger.info("✅ Groq client initialized")
        else:
            logger.warning("⚠️ Groq API key not found")
        self.sheet_manager = SheetManager()
        if self.sheet_id:
            self.sheet_manager.open_sheet(self.sheet_id)
        else:
            logger.error("❌ SPREADSHEET_ID not found")
    
    def setup_driver(self):
        logger.info("Initializing Chrome WebDriver...")
        options = Options()
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        options.add_argument('--disable-gpu')
        options.add_argument('--disable-blink-features=AutomationControlled')
        options.add_argument('--disable-extensions')
        options.add_argument('--disable-popup-blocking')
        options.add_argument('--disable-infobars')
        options.add_argument('--disable-notifications')
        options.add_experimental_option('excludeSwitches', ['enable-automation'])
        options.add_experimental_option('useAutomationExtension', False)
        profile_path = os.path.abspath("chrome_profile")
        options.add_argument(f'--user-data-dir={profile_path}')
        self.driver = webdriver.Chrome(options=options)
        self.driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
        return self.driver
    
    def login_whatsapp(self):
        logger.info("Opening WhatsApp Web...")
        self.driver.get('https://web.whatsapp.com')
        try:
            WebDriverWait(self.driver, 60).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, '#pane-side, div[data-testid="chat-list"]'))
            )
            logger.info("✅ WhatsApp successfully logged in")
            return True
        except Exception as e:
            logger.error(f"❌ Failed to login to WhatsApp: {e}")
            return False
    
    def run(self):
        try:
            self.setup_driver()
            if not self.login_whatsapp():
                return
            logger.info(f"Starting WhatsApp listener for chat: {self.chat_name}")
            listener = WhatsAppListener(self.driver, self.chat_name, self.sheet_manager, self.groq_client)
            listener.listen()
        except KeyboardInterrupt:
            logger.info("🛑 Bot stopped by user")
        except Exception as e:
            logger.error(f"❌ Bot error: {e}")
        finally:
            if self.driver:
                self.driver.quit()
                logger.info("WebDriver closed")

if __name__ == "__main__":
    bot = WhatsAppBot()
    bot.run()
