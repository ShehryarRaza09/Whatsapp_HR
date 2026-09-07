"""
Bulk Extractor - Extracts multiple students from one voice note
"""

import logging
import re

logger = logging.getLogger(__name__)

class BulkExtractor:
    def __init__(self):
        # All names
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
        ]
        
        # All fields
        self.all_fields = [
            'web development', 'ویب ڈویلپمنٹ',
            'web design', 'ویب ڈیزائن',
            'software development', 'سافٹ ویئر ڈویلپمنٹ',
            'graphic design', 'گرافک ڈیزائن',
            'data science', 'ڈیٹا سائنس',
            'machine learning', 'مشین لرننگ',
            'ai engineering', 'اے آئی انجینئرنگ',
            'marketing', 'مارکیٹنگ',
            'blockchain', 'بلاک چین',
            'frontend', 'فرنٹ اینڈ',
            'backend', 'بیک اینڈ',
            'cloud computing', 'کلاؤڈ کمپیوٹنگ',
            'devops', 'ڈیوآپس',
            'cybersecurity', 'سائبر سیکیورٹی',
            'ui/ux design', 'یوآئی یوایکس ڈیزائن',
            'data analytics', 'ڈیٹا اینالیٹکس',
        ]
    
    def extract_multiple(self, text):
        """Extract multiple entries from text"""
        try:
            text = text.strip()
            if not text:
                return []
            
            results = []
            
            # Check for bulk patterns
            bulk_patterns = [
                r'(\d+)\s*(students|طلبا|students|register|رجسٹر)',
                r'students.*?register',
                r'طلبا.*?رجسٹر',
                r'register.*?students',
                r'رجسٹر.*?طلبا',
            ]
            
            for pattern in bulk_patterns:
                if re.search(pattern, text.lower()):
                    break
            
            pairs = self._find_name_field_pairs(text)
            if pairs:
                results.extend(pairs)
            else:
                single = self._extract_single(text)
                if single:
                    results.append(single)
            
            # Remove duplicates
            seen = set()
            unique_results = []
            for r in results:
                key = f"{r['name']}_{r['field']}"
                if key not in seen:
                    seen.add(key)
                    unique_results.append(r)
            
            return unique_results
            
        except Exception as e:
            logger.error(f"❌ Bulk extraction failed: {e}")
            return []
    
    def _find_name_field_pairs(self, text):
        """Find all name+field pairs in text"""
        results = []
        words = text.split()
        
        for i, word in enumerate(words):
            is_name = False
            name = word
            for n in self.all_names:
                if n.lower() == word.lower():
                    is_name = True
                    name = n
                    break
            
            if is_name:
                for j in range(i + 1, min(i + 5, len(words))):
                    field_candidate = ' '.join(words[i+1:j+1])
                    field = self._find_field(field_candidate)
                    if field:
                        results.append({
                            'name': name,
                            'field': field
                        })
                        break
        
        return results
    
    def _find_field(self, text):
        """Find field in text"""
        text_lower = text.lower()
        for field in self.all_fields:
            if field in text_lower:
                return field
        return None
    
    def _extract_single(self, text):
        """Extract single entry from text - WITHOUT using MessageParser"""
        try:
            text_lower = text.lower()
            
            # Find name
            found_name = None
            for name in self.all_names:
                if name.lower() in text_lower:
                    found_name = name
                    break
            
            if not found_name:
                return None
            
            # Find field after name
            name_index = text_lower.find(found_name.lower())
            after_name = text[name_index + len(found_name):].strip()
            
            skip_words = ['ma', 'میں', 'register', 'رجسٹر', 'registered', 'رجسٹرڈ', 
                         'ha', 'ہے', 'hai', 'hain', 'ہیں', 'ko', 'کو', 'ki', 'کی',
                         'ka', 'کا', 'ke', 'کے', 'aur', 'اور', 'and', 'with', 'mein']
            
            after_words = after_name.split()
            cleaned_after = []
            for w in after_words:
                if w.lower() not in skip_words:
                    cleaned_after.append(w)
            
            if not cleaned_after:
                return None
            
            # Try to find field
            field = None
            for i in range(len(cleaned_after), 0, -1):
                candidate = ' '.join(cleaned_after[:i])
                field = self._find_field(candidate)
                if field:
                    break
            
            if not field:
                for field_name in self.all_fields:
                    if field_name in text_lower:
                        field = field_name
                        break
            
            if field:
                return {'name': found_name, 'field': field}
            
            return None
            
        except Exception as e:
            logger.debug(f"Single extraction error: {e}")
            return None
