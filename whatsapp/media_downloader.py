import logging
import time
import os
import shutil
from pathlib import Path
from datetime import datetime
from selenium.webdriver.common.by import By
from selenium.webdriver.common.action_chains import ActionChains

logger = logging.getLogger(__name__)

class MediaDownloader:
    def __init__(self, temp_dir="temp_audio"):
        self.temp_dir = Path(temp_dir)
        self.temp_dir.mkdir(exist_ok=True)
        logger.info(f"📁 MediaDownloader initialized")
    
    def download_voice_message(self, driver, message_element, data_id=None):
        try:
            logger.info("🎵 Downloading voice...")
            
            # Right-click → Download
            actions = ActionChains(driver)
            actions.context_click(message_element).perform()
            logger.info("🖱️ Right-clicked on message")
            time.sleep(2)
            
            # Find and click Download button
            try:
                download_btn = driver.find_element(By.CSS_SELECTOR, 'button[aria-label="Download"]')
                driver.execute_script("arguments[0].click();", download_btn)
                logger.info("✅ Download clicked")
                time.sleep(3)
            except:
                try:
                    download_btn = driver.find_element(By.XPATH, "//span[text()='Download']/ancestor::button")
                    driver.execute_script("arguments[0].click();", download_btn)
                    logger.info("✅ Download clicked (fallback)")
                    time.sleep(3)
                except:
                    try:
                        play_btn = message_element.find_element(By.CSS_SELECTOR, 'button[aria-label="Play voice message"]')
                        play_btn.click()
                        logger.info("▶️ Play clicked - capturing audio...")
                        time.sleep(3)
                    except:
                        pass
            
            # Find the downloaded file
            downloaded_file = self._find_recent_download()
            if downloaded_file:
                file_size = os.path.getsize(downloaded_file)
                if file_size > 5000:
                    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                    new_path = self.temp_dir / f"voice_{timestamp}.ogg"
                    shutil.move(str(downloaded_file), str(new_path))
                    logger.info(f"✅ Downloaded: {new_path} ({file_size} bytes)")
                    return str(new_path)
                else:
                    logger.warning(f"⚠️ File too small: {file_size} bytes")
            else:
                logger.warning("⚠️ No download file found")
            
            return None
            
        except Exception as e:
            logger.error(f"❌ Download failed: {e}")
            return None
    
    def _find_recent_download(self, timeout=20):
        start_time = time.time()
        locations = [
            self.temp_dir,
            Path(os.path.expanduser("~/Downloads")),
        ]
        
        while time.time() - start_time < timeout:
            for location in locations:
                if not location.exists():
                    continue
                files = list(location.glob('*'))
                for f in files:
                    if f.is_file():
                        ext = f.suffix.lower()
                        if ext not in ['.crdownload', '.tmp', '.part', '.download']:
                            if time.time() - f.stat().st_mtime < 25:
                                if f.stat().st_size > 5000:
                                    logger.info(f"📁 Found file: {f.name} ({f.stat().st_size} bytes)")
                                    return str(f)
            time.sleep(1)
        return None
