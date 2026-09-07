"""
Message Parser - COMPLETE VERSION with ALL Names, Fields, and Variations
"""

import logging
import re

logger = logging.getLogger(__name__)

class MessageParser:
    def __init__(self):
        # ============================================================
        # ALL NAMES (English + Urdu)
        # ============================================================
        self.all_names = [
            'Bilal', 'بلال',
            'Hamza', 'حمزہ',
            'Sara', 'سارا',
            'Ali', 'علی',
            'Daniel', 'ڈینیل',
            'Fatima', 'فاطمہ',
            'Usman', 'عثمان',
            'Ahmed', 'احمد',
            'Muhammad', 'محمد',
            'Aisha', 'عائشہ',
            'Omar', 'عمر',
            'Zara', 'زارا',
            'Hassan', 'حسن',
            'Fatimah', 'فاطمہ',
        ]
        
        # ============================================================
        # ALL FIELD KEYWORDS - Urdu
        # ============================================================
        self.urdu_keywords = [
            # Web Development
            'ویب', 'ڈویلپمنٹ', 'سافٹ ویئر', 'فرنٹ', 'بیک', 'فل', 'سٹیک', 
            'کلاؤڈ', 'کمپیوٹنگ', 'ڈیوآپس', 'نیٹ', 'ورکنگ', 'پروگرامنگ',
            'کوڈنگ', 'جاوا', 'پائتھون', 'جاوااسکرپٹ', 'ری ایکٹ', 'اینڈرائیڈ',
            'آئی او ایس', 'ویب سائٹ', 'ایپلیکیشن',
            
            # Graphic Design
            'گرافک', 'ڈیزائن', 'یوآئی', 'یوایکس', 'ویژوئل', 'فن', 'آرٹ',
            'تصویر', 'پینٹ', 'ایڈوب', 'فوٹوشاپ', 'السٹریٹر', 'فگرما',
            'پروٹوٹائپ', 'برانڈنگ', 'لوگو',
            
            # Data Science
            'ڈیٹا', 'سائنس', 'مشین', 'لرننگ', 'ڈیپ', 'اینالیٹکس', 
            'مصنوعی', 'ذہانت', 'اےآئی', 'ڈیٹابیس', 'اعداد', 'شماریات',
            'پیش گوئی', 'ماڈل', 'ٹریننگ', 'ڈیٹا سٹرکچر', 'بگ ڈیٹا',
            'ہیڈوپ', 'اسپارک', 'پانڈاس', 'نمی',
            
            # AI Engineering
            'انجینئرنگ', 'روبٹکس', 'آٹومیشن', 'سائبر', 'سیکیورٹی',
            'مشینری', 'الیکٹرانکس', 'سینسر', 'کنٹرول', 'سسٹم',
            'نیٹورل', 'لینگویج', 'پروسیسنگ', 'کمپیوٹر', 'وژن',
            
            # Marketing - WITH ALL VARIATIONS
            'مارکیٹنگ', 'مارکٹین', 'مارکٹنگ', 'مارکٹ', 'مارکیٹ',
            'ڈیجیٹل', 'سوشل', 'میڈیا', 'کانٹینٹ', 'پروجیکٹ',
            'مینجمنٹ', 'بزنس', 'فنانس', 'سیلز', 'ایڈورٹائزنگ',
            'پروموشن', 'برانڈ', 'ایس ای او', 'ایس ای ایم', 'فن',
            'اینالٹکس', 'ٹریکنگ', 'کیمپین',
            
            # Blockchain
            'بلاک', 'چین', 'کرپٹو', 'سمارٹ', 'کنٹریکٹس',
            'وے ب3', 'ڈی فائی', 'این ایف ٹی', 'ڈیجیٹل', 'ٹوکن',
            'بٹ کوئن', 'ایتھیرئم', 'سالانہ', 'پروف', 'آف', 'اسٹیک',
            'نوڈ', 'مائننگ', 'والیٹ',
        ]
        
        # ============================================================
        # ALL FIELD KEYWORDS - English
        # ============================================================
        self.english_keywords = [
            # Web Development
            'web', 'development', 'software', 'frontend', 'backend', 'full', 'stack',
            'cloud', 'computing', 'devops', 'networking', 'programming',
            'coding', 'java', 'python', 'javascript', 'react', 'android',
            'ios', 'website', 'application', 'api', 'rest', 'graphql',
            'docker', 'kubernetes', 'aws', 'azure', 'gcp',
            
            # Graphic Design
            'graphic', 'design', 'ui', 'ux', 'visual', 'art', 'painting',
            'adobe', 'photoshop', 'illustrator', 'figma', 'prototype',
            'branding', 'logo', 'typography', 'animation', 'motion',
            
            # Data Science
            'data', 'science', 'machine', 'learning', 'deep', 'analytics',
            'artificial', 'intelligence', 'ai', 'database', 'statistics',
            'prediction', 'model', 'training', 'structure', 'big data',
            'hadoop', 'spark', 'pandas', 'numpy', 'sql', 'nosql',
            
            # AI Engineering
            'engineering', 'robotics', 'automation', 'cybersecurity', 'security',
            'machinery', 'electronics', 'sensor', 'control', 'system',
            'natural', 'language', 'processing', 'computer', 'vision',
            'machine learning', 'ai engineering', 'robotics engineering',
            
            # Marketing - WITH ALL VARIATIONS
            'marketing', 'market', 'digital', 'social', 'media', 'content', 'project',
            'management', 'business', 'finance', 'sales', 'advertising',
            'promotion', 'brand', 'seo', 'sem', 'analytics', 'tracking',
            'campaign', 'email', 'influencer', 'affiliate', 'ppc',
            
            # Blockchain
            'block', 'chain', 'crypto', 'smart', 'contracts',
            'web3', 'defi', 'nft', 'digital', 'token',
            'bitcoin', 'ethereum', 'proof', 'stake', 'node',
            'mining', 'wallet', 'distributed', 'ledger',
        ]
        
        # ============================================================
        # FIELD MAPPING FOR VARIATIONS (Fix common misspellings)
        # ============================================================
        self.field_mapping = {
            # Marketing variations
            'مارکٹین': 'مارکیٹنگ',
            'مارکٹنگ': 'مارکیٹنگ',
            'مارکٹ': 'مارکیٹنگ',
            'مارکیٹ': 'مارکیٹنگ',
            'مارکٹینگ': 'مارکیٹنگ',
            'مارکیٹینگ': 'مارکیٹنگ',
            # Web variations
            'ویب ڈیولپمنٹ': 'ویب ڈویلپمنٹ',
            'ویب ڈیویلپمنٹ': 'ویب ڈویلپمنٹ',
            'سافٹ ویئر ڈیولپمنٹ': 'سافٹ ویئر ڈویلپمنٹ',
            # Data variations
            'ڈیٹا ساينس': 'ڈیٹا سائنس',
            'ڈیٹا سائینس': 'ڈیٹا سائنس',
            # AI variations
            'اے آئی انجینئرنگ': 'اے آئی انجینئرنگ',
            'اے آئی انجینیرنگ': 'اے آئی انجینئرنگ',
            # Blockchain variations
            'بلاک چین': 'بلاک چین',
            'بلاک چین': 'بلاک چین',
        }
        
        # Words to skip
        self.skip_words = [
            'نیا', 'طلبا', 'طالب', 'رجسٹرڈ', 'کا', 'کی', 'کے', 
            'اور', 'سے', 'میں', 'ہے', 'ہیں', 'help', 'test', 
            'hello', 'hi', 'please', 'thanks', 'ما', 'ہے', 'ہوئے',
            'ریجن', 'ہوئے', 'کے', 'کی', 'کا', 'رہا', 'رہی', 'ہوں',
            'ہو', 'ہیں', 'تھا', 'تھی', 'تھے', 'تھیں', 'آپ', 'میں',
            'نے', 'کو', 'سے', 'پر', 'پہ', 'تک', 'بھی', 'ہی',
        ]
    
    def parse_message(self, text):
        """
        Extract name and field from transcribed text
        Supports ALL names and fields with variations
        """
        try:
            text = text.strip()
            if not text:
                return None
            
            words = text.split()
            if len(words) < 2:
                return None
            
            # Clean words
            cleaned = []
            for w in words:
                w = w.strip()
                if w and w.lower() not in self.skip_words and len(w) > 1:
                    cleaned.append(w)
            
            if not cleaned or len(cleaned) < 2:
                return None
            
            # Find where field starts - look for ANY keyword
            field_found = False
            field_start_index = 1
            
            for i, w in enumerate(cleaned):
                remaining_text = ' '.join(cleaned[i:]).lower()
                for keyword in self.urdu_keywords + self.english_keywords:
                    if keyword in remaining_text:
                        field_start_index = i
                        field_found = True
                        break
                if field_found:
                    break
            
            # If no keyword found, try last 2-3 words as field
            if not field_found and len(cleaned) >= 3:
                last_three = ' '.join(cleaned[-3:]).lower()
                for keyword in self.urdu_keywords + self.english_keywords:
                    if keyword in last_three:
                        field_start_index = len(cleaned) - 3
                        field_found = True
                        break
            
            if not field_found and len(cleaned) >= 2:
                last_two = ' '.join(cleaned[-2:]).lower()
                for keyword in self.urdu_keywords + self.english_keywords:
                    if keyword in last_two:
                        field_start_index = len(cleaned) - 2
                        field_found = True
                        break
            
            # If still no field found, try to find name in our list
            if not field_found:
                # Check if any word is a known name
                name = None
                field_start = 0
                for i, w in enumerate(cleaned):
                    if w in self.all_names or w in [n.lower() for n in self.all_names]:
                        name = w
                        field_start = i + 1
                        field_found = True
                        break
                
                if field_found and field_start < len(cleaned):
                    field = ' '.join(cleaned[field_start:])
                else:
                    name = cleaned[0]
                    field = ' '.join(cleaned[1:]) if len(cleaned) > 1 else ''
            else:
                name = cleaned[0]
                field = ' '.join(cleaned[field_start_index:])
                
                # Check if name contains a field keyword (rare case)
                for keyword in self.urdu_keywords:
                    if keyword in name.lower():
                        name = cleaned[0]
                        field = ' '.join(cleaned[1:])
                        break
            
            # Clean up
            name = name.strip()
            field = field.strip()
            
            # Validate
            if len(name) < 2 or len(field) < 2:
                return None
            
            # Fix field variations
            for variation, correct in self.field_mapping.items():
                if variation in field:
                    field = field.replace(variation, correct)
            
            # Check if field contains a valid keyword
            has_keyword = False
            for keyword in self.urdu_keywords + self.english_keywords:
                if keyword in field.lower():
                    has_keyword = True
                    break
            
            if not has_keyword:
                # Check if field has at least 3 characters (maybe it's a valid field)
                if len(field) < 3:
                    return None
            
            logger.info(f"📊 Parsed: Name='{name}', Field='{field}'")
            return {'name': name, 'field': field}
            
        except Exception as e:
            logger.error(f"❌ Parse failed: {e}")
            return None
    
    def is_voice_message(self, element):
        try:
            from selenium.webdriver.common.by import By
            play_btn = element.find_elements(By.CSS_SELECTOR, 'button[aria-label="Play voice message"]')
            if play_btn:
                return True
            text = element.text or ''
            if re.search(r'\d+:\d{2}', text):
                return True
            return False
        except:
            return False
