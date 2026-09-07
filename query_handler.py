import logging
import re
from datetime import datetime
from utils.supervisor_assigner import SUPERVISOR_MAPPING

logger = logging.getLogger(__name__)

class QueryHandler:
    def __init__(self, sheet_manager):
        self.sheet_manager = sheet_manager
        self.sheet = sheet_manager.sheet if sheet_manager else None
        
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
        
        self.field_keywords = [
            'web', 'ویب', 'development', 'ڈویلپمنٹ', 'design', 'ڈیزائن',
            'data', 'ڈیٹا', 'science', 'سائنس', 'marketing', 'مارکیٹنگ',
            'graphic', 'گرافک', 'blockchain', 'بلاک', 'ai', 'اے آئی',
            'engineering', 'انجینئرنگ', 'software', 'سافٹ ویئر',
            'cloud', 'کلاؤڈ', 'devops', 'ڈیوآپس', 'security', 'سیکیورٹی',
            'frontend', 'فرنٹ', 'backend', 'بیک', 'full stack', 'فل سٹیک',
            'machine learning', 'مشین لرننگ', 'data analytics', 'ڈیٹا اینالیٹکس',
            'ui/ux', 'یوآئی', 'visual', 'ویژوئل', 'crypto', 'کرپٹو'
        ]
        
        self.salary_data = {
            'Bilal': 45000, 'بلال': 45000,
            'Hamza': 38000, 'حمزہ': 38000,
            'Sara': 42000, 'سارا': 42000,
            'Ali': 50000, 'علی': 50000,
            'Daniel': 38000, 'ڈینیل': 38000,
            'Fatima': 40000, 'فاطمہ': 40000,
            'Usman': 55000, 'عثمان': 55000,
            'Ahmed': 35000, 'احمد': 35000,
            'Muhammad': 60000, 'محمد': 60000,
            'Aisha': 37000, 'عائشہ': 37000,
            'Omar': 42000, 'عمر': 42000,
            'Zara': 39000, 'زارا': 39000,
            'Hassan': 41000, 'حسن': 41000,
        }
        
        self.commission_data = {
            'Bilal': 5000, 'بلال': 5000,
            'Hamza': 3000, 'حمزہ': 3000,
            'Sara': 4500, 'سارا': 4500,
            'Ali': 6000, 'علی': 6000,
            'Daniel': 3000, 'ڈینیل': 3000,
            'Fatima': 4000, 'فاطمہ': 4000,
            'Usman': 8000, 'عثمان': 8000,
            'Ahmed': 2500, 'احمد': 2500,
            'Muhammad': 9000, 'محمد': 9000,
            'Aisha': 2800, 'عائشہ': 2800,
            'Omar': 3500, 'عمر': 3500,
            'Zara': 3200, 'زارا': 3200,
            'Hassan': 3600, 'حسن': 3600,
        }
    
    def handle_query(self, text):
        try:
            text = text.strip().lower()
            logger.info(f"❓ Processing query: {text}")
            
            if self._is_data_entry(text):
                logger.info(f"📊 Detected as data entry, not query")
                return None
            
            if not self._is_query(text):
                return None
            
            result = self._handle_statistics(text)
            if result:
                return result
            result = self._handle_today_count(text)
            if result:
                return result
            result = self._handle_field_count(text)
            if result:
                return result
            result = self._handle_supervisor_count(text)
            if result:
                return result
            result = self._handle_individual_record(text)
            if result:
                return result
            result = self._handle_individual_supervisor(text)
            if result:
                return result
            result = self._handle_salary_commission(text)
            if result:
                return result
            
            return None
            
        except Exception as e:
            logger.error(f"❌ Query error: {e}")
            return None
    
    def _is_data_entry(self, text):
        has_name = False
        for name in self.all_names:
            if name.lower() in text:
                has_name = True
                break
        if not has_name:
            return False
        has_field = False
        for keyword in self.field_keywords:
            if keyword in text:
                has_field = True
                break
        return has_name and has_field
    
    def _is_query(self, text):
        query_words = [
            'kya', 'kyu', 'kaise', 'kitne', 'kitna', 'hai', 'hain', 
            '?', 'how', 'what', 'when', 'why', 'who', 'which',
            'کیا', 'کیوں', 'کیسے', 'کتنی', 'کتنا', 'ہے', 'ہیں',
            '؟', 'کی', 'کون', 'کس', 'کہاں'
        ]
        return any(word in text for word in query_words)
    
    def _handle_statistics(self, text):
        if 'total' not in text and 'kitne' not in text and 'کل' not in text and 'کتنی' not in text:
            return None
        try:
            data = self.sheet.get_all_values()
            if len(data) <= 1:
                return "📊 No data available yet"
            total = len(data) - 1
            return f"📊 Total students registered: {total}"
        except Exception as e:
            return "📊 Could not retrieve total count"
    
    def _handle_today_count(self, text):
        if 'aaj' not in text and 'today' not in text and 'آج' not in text:
            return None
        try:
            today = datetime.now().strftime('%Y-%m-%d')
            data = self.sheet.get_all_values()
            if len(data) <= 1:
                return "📊 No registrations today yet"
            headers = data[0]
            rows = data[1:]
            date_col = None
            for i, h in enumerate(headers):
                if 'date' in h.lower() or 'Registration Date' in h:
                    date_col = i
                    break
            if date_col is None:
                return "📊 Cannot find date column"
            count = 0
            for row in rows:
                if len(row) > date_col:
                    date_str = row[date_col]
                    if date_str and today in date_str:
                        count += 1
            if count == 0:
                return f"📊 Aaj koi registration nahi hue. ({datetime.now().strftime('%d-%m-%Y')})"
            else:
                return f"📊 Aaj {count} registrations hue! ({datetime.now().strftime('%d-%m-%Y')})"
        except Exception as e:
            logger.error(f"❌ Today count error: {e}")
            return "📊 Could not get today's count"
    
    def _handle_field_count(self, text):
        mentioned_field = None
        all_fields = [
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
        for field in all_fields:
            if field in text:
                mentioned_field = field
                break
        if not mentioned_field:
            return None
        try:
            data = self.sheet.get_all_values()
            if len(data) <= 1:
                return f"📊 No students in {mentioned_field} yet"
            headers = data[0]
            rows = data[1:]
            field_col = None
            for i, h in enumerate(headers):
                if 'field' in h.lower() or 'Field' in h:
                    field_col = i
                    break
            if field_col is None:
                return "📊 Cannot find field column"
            count = 0
            for row in rows:
                if len(row) > field_col:
                    field_val = row[field_col].strip().lower()
                    if mentioned_field in field_val or field_val in mentioned_field:
                        count += 1
            supervisor = self._get_supervisor_for_field(mentioned_field)
            supervisor_text = f" (Supervisor: {supervisor})" if supervisor else ""
            return f"📊 {mentioned_field} mein {count} students hain{supervisor_text}"
        except Exception as e:
            logger.error(f"❌ Field count error: {e}")
            return "📊 Could not get field count"
    
    def _handle_supervisor_count(self, text):
        mentioned_supervisor = None
        supervisors = ['Usman', 'Sara', 'Hamza', 'Ali', 'Fatima', 'Bilal']
        for sup in supervisors:
            if sup.lower() in text:
                mentioned_supervisor = sup
                break
        if not mentioned_supervisor:
            return None
        try:
            data = self.sheet.get_all_values()
            if len(data) <= 1:
                return f"📊 No students under {mentioned_supervisor} yet"
            headers = data[0]
            rows = data[1:]
            sup_col = None
            for i, h in enumerate(headers):
                if 'supervisor' in h.lower() or 'Supervisor' in h:
                    sup_col = i
                    break
            if sup_col is None:
                return "📊 Cannot find supervisor column"
            count = 0
            names = []
            for row in rows:
                if len(row) > sup_col:
                    sup_val = row[sup_col].strip()
                    if mentioned_supervisor.lower() in sup_val.lower():
                        count += 1
                        if len(row) > 0:
                            names.append(row[0])
            if count == 0:
                return f"📊 {mentioned_supervisor} ke under koi student nahi hai"
            else:
                name_list = ', '.join(names[:5])
                if len(names) > 5:
                    name_list += f" aur {len(names)-5} aur"
                return f"📊 {mentioned_supervisor} ke under {count} students hain: {name_list}"
        except Exception as e:
            logger.error(f"❌ Supervisor count error: {e}")
            return "📊 Could not get supervisor count"
    
    def _handle_individual_record(self, text):
        mentioned_name = None
        for name in self.all_names:
            if name.lower() in text:
                mentioned_name = name
                break
        if not mentioned_name:
            return None
        try:
            data = self.sheet.get_all_values()
            if len(data) <= 1:
                return f"📊 No record found for {mentioned_name}"
            headers = data[0]
            rows = data[1:]
            name_col = None
            field_col = None
            sup_col = None
            for i, h in enumerate(headers):
                if 'name' in h.lower() or 'Name' in h:
                    name_col = i
                elif 'field' in h.lower() or 'Field' in h:
                    field_col = i
                elif 'supervisor' in h.lower() or 'Supervisor' in h:
                    sup_col = i
            if name_col is None:
                return "📊 Cannot find name column"
            for row in rows:
                if len(row) > name_col:
                    row_name = row[name_col].strip()
                    if mentioned_name.lower() in row_name.lower():
                        field = row[field_col] if field_col is not None and len(row) > field_col else "N/A"
                        supervisor = row[sup_col] if sup_col is not None and len(row) > sup_col else "N/A"
                        return f"📊 {mentioned_name} {field} field mein registered hai. Supervisor: {supervisor}"
            return f"📊 {mentioned_name} ka record nahi mila"
        except Exception as e:
            logger.error(f"❌ Individual record error: {e}")
            return "📊 Could not find record"
    
    def _handle_individual_supervisor(self, text):
        mentioned_name = None
        for name in self.all_names:
            if name.lower() in text:
                mentioned_name = name
                break
        if not mentioned_name:
            return None
        try:
            data = self.sheet.get_all_values()
            if len(data) <= 1:
                return f"📊 No record found for {mentioned_name}"
            headers = data[0]
            rows = data[1:]
            name_col = None
            sup_col = None
            for i, h in enumerate(headers):
                if 'name' in h.lower() or 'Name' in h:
                    name_col = i
                elif 'supervisor' in h.lower() or 'Supervisor' in h:
                    sup_col = i
            if name_col is None or sup_col is None:
                return "📊 Cannot find required columns"
            for row in rows:
                if len(row) > name_col:
                    row_name = row[name_col].strip()
                    if mentioned_name.lower() in row_name.lower():
                        supervisor = row[sup_col] if len(row) > sup_col else "N/A"
                        return f"📊 {mentioned_name} ka supervisor {supervisor} hai"
            return f"📊 {mentioned_name} ka record nahi mila"
        except Exception as e:
            logger.error(f"❌ Individual supervisor error: {e}")
            return "📊 Could not find supervisor"
    
    def _handle_salary_commission(self, text):
        mentioned_name = None
        for name in self.all_names:
            if name.lower() in text:
                mentioned_name = name
                break
        if not mentioned_name:
            return None
        is_salary = 'salary' in text or 'تنخواہ' in text
        is_commission = 'commission' in text or 'کمیشن' in text
        if not is_salary and not is_commission:
            return None
        if is_salary:
            salary = self.salary_data.get(mentioned_name, None)
            for name, val in self.salary_data.items():
                if name.lower() == mentioned_name.lower():
                    salary = val
                    break
            if salary:
                return f"📊 {mentioned_name} ki salary {salary:,} PKR hai"
            else:
                return f"📊 {mentioned_name} ki salary record nahi mili"
        if is_commission:
            commission = self.commission_data.get(mentioned_name, None)
            for name, val in self.commission_data.items():
                if name.lower() == mentioned_name.lower():
                    commission = val
                    break
            if commission:
                return f"📊 {mentioned_name} ka commission {commission:,} PKR hai"
            else:
                return f"📊 {mentioned_name} ka commission record nahi mila"
        return None
    
    def _get_supervisor_for_field(self, field):
        from utils.supervisor_assigner import assign_supervisor
        return assign_supervisor(field)
