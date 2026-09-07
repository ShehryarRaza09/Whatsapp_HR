import logging
import re
from datetime import datetime
from utils.supervisor_assigner import SUPERVISOR_MAPPING, assign_supervisor
from query_handler import QueryHandler
from dynamic_columns import DynamicColumnCreator
from bulk_extractor import BulkExtractor

logger = logging.getLogger(__name__)

class TextProcessor:
    def __init__(self, sheet_manager, driver=None):
        self.sheet_manager = sheet_manager
        self.sheet = sheet_manager.sheet if sheet_manager else None
        self.driver = driver
        self.query_handler = QueryHandler(sheet_manager)
        self.dynamic_columns = DynamicColumnCreator(sheet_manager)
        self.bulk_extractor = BulkExtractor()
        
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
            'Khizer', 'خضر',
            'Rayan', 'ریان',
            'Hira', 'ہیرا',
            'Mahnoor', 'ماہ نور',
            'Eman', 'ایمان',
            'Roha', 'روحا',
        ]
        
        self.all_fields = {
            'web development': ['web development', 'ویب ڈویلپمنٹ', 'web dev', 'ویب ڈیو'],
            'web design': ['web design', 'ویب ڈیزائن', 'web designing'],
            'software development': ['software development', 'سافٹ ویئر ڈویلپمنٹ', 'software dev'],
            'frontend': ['frontend', 'فرنٹ اینڈ', 'front end'],
            'backend': ['backend', 'بیک اینڈ', 'back end'],
            'full stack': ['full stack', 'فل سٹیک', 'fullstack'],
            'cloud computing': ['cloud computing', 'کلاؤڈ کمپیوٹنگ', 'cloud'],
            'devops': ['devops', 'ڈیوآپس'],
            'networking': ['networking', 'نیٹ ورکنگ'],
            'graphic design': ['graphic design', 'گرافک ڈیزائن', 'graphic designing'],
            'ui/ux design': ['ui/ux design', 'یوآئی یوایکس ڈیزائن', 'ui ux', 'ux ui'],
            'data science': ['data science', 'ڈیٹا سائنس', 'data scientist'],
            'machine learning': ['machine learning', 'مشین لرننگ', 'ml'],
            'data analytics': ['data analytics', 'ڈیٹا اینالیٹکس', 'data analysis'],
            'ai engineering': ['ai engineering', 'اے آئی انجینئرنگ', 'artificial intelligence engineering'],
            'marketing': ['marketing', 'مارکیٹنگ', 'مارکٹین', 'مارکٹنگ', 'مارکٹ'],
            'digital marketing': ['digital marketing', 'ڈیجیٹل مارکیٹنگ', 'digital'],
            'blockchain': ['blockchain', 'بلاک چین', 'block chain'],
            'crypto': ['crypto', 'کرپٹو', 'cryptocurrency'],
            'cybersecurity': ['cybersecurity', 'سائبر سیکیورٹی', 'cyber security'],
        }
    
    def process(self, text, msg_id=None):
        try:
            text = text.strip()
            if not text:
                return None
            
            logger.info(f"📝 Processing text: {text[:100]}...")
            
            query_response = self.query_handler.handle_query(text)
            if query_response:
                logger.info(f"❓ Query answered: {query_response}")
                return query_response
            
            bulk_entries = self._extract_bulk(text)
            if bulk_entries and len(bulk_entries) > 1:
                logger.info(f"📊 Found {len(bulk_entries)} entries in bulk message")
                saved_count = 0
                results = []
                for entry in bulk_entries:
                    result = self._save_single_entry(entry, text)
                    if result:
                        saved_count += 1
                        results.append(result)
                if saved_count > 0:
                    response = f"✅ Saved {saved_count} entries:\n"
                    for r in results:
                        response += f"• {r['name']} → {r['field']} (Supervisor: {r['supervisor']})\n"
                    return response.strip()
            
            single_entry = self._extract_single(text)
            if single_entry:
                result = self._save_single_entry(single_entry, text)
                if result:
                    return f"✅ Saved {result['name']}\n📚 Field: {result['field']}\n👤 Supervisor: {result['supervisor']}"
                else:
                    return "❌ Could not save data. Check if it already exists."
            
            return "❌ Not sure what you mean. Send a query like 'Usman ke under kitne students hain?' or data like 'Ali web development'"
            
        except Exception as e:
            logger.error(f"❌ Text processing error: {e}")
            return f"❌ Error processing: {e}"
    
    def _extract_bulk(self, text):
        try:
            entries = []
            separators = [',', '،', 'and', 'اور', '&', ';']
            parts = [text]
            for sep in separators:
                new_parts = []
                for part in parts:
                    new_parts.extend(part.split(sep))
                parts = new_parts
            for part in parts:
                part = part.strip()
                if not part:
                    continue
                entry = self._extract_single(part)
                if entry:
                    entries.append(entry)
            if len(entries) > 1:
                return entries
            return None
        except Exception as e:
            logger.debug(f"Bulk extraction error: {e}")
            return None
    
    def _extract_single(self, text):
        try:
            found_name = None
            for name in self.all_names:
                if name.lower() in text.lower():
                    found_name = name
                    break
            if not found_name:
                return None
            name_index = text.lower().find(found_name.lower())
            after_name = text[name_index + len(found_name):].strip()
            skip_words = ['ma', 'میں', 'register', 'رجسٹر', 'registered', 'رجسٹرڈ', 
                         'ha', 'ہے', 'hai', 'hain', 'ہیں', 'ko', 'کو', 'ki', 'کی',
                         'ka', 'کا', 'ke', 'کے', 'aur', 'اور', 'and', 'with']
            field = None
            after_words = after_name.split()
            for i in range(len(after_words), 0, -1):
                candidate = ' '.join(after_words[:i])
                candidate_lower = candidate.lower()
                for field_name, variations in self.all_fields.items():
                    for var in variations:
                        if var in candidate_lower or candidate_lower in var:
                            field = field_name
                            break
                    if field:
                        break
                if field:
                    break
            if not field:
                for i in range(len(after_words), 0, -1):
                    candidate = ' '.join(after_words[:i])
                    candidate_lower = candidate.lower()
                    for field_name, variations in self.all_fields.items():
                        for var in variations:
                            if var in candidate_lower or candidate_lower in var:
                                field = field_name
                                break
                        if field:
                            break
                    if field:
                        break
            if field:
                return {'name': found_name, 'field': field}
            return None
        except Exception as e:
            logger.debug(f"Single extraction error: {e}")
            return None
    
    def _save_single_entry(self, entry, original_text):
        try:
            name = entry.get('name', '').strip()
            field = entry.get('field', '').strip()
            if not name or not field:
                return None
            supervisor = assign_supervisor(field)
            if self.sheet:
                existing = self.sheet.get_all_values()
                for row in existing:
                    if row and name.lower() in str(row[0]).lower():
                        if len(row) > 1 and field.lower() in str(row[1]).lower():
                            logger.info(f"⚠️ Duplicate: {name} - {field}")
                            return None
            self.dynamic_columns.check_and_create_columns(original_text, entry)
            if self.sheet_manager:
                result = self.sheet_manager.save_entry(entry)
                if result:
                    return {'name': name, 'field': field, 'supervisor': supervisor}
            return None
        except Exception as e:
            logger.error(f"❌ Save entry error: {e}")
            return None
