import logging
import time

logger = logging.getLogger(__name__)

class DynamicColumnCreator:
    def __init__(self, sheet_manager):
        self.sheet_manager = sheet_manager
        self.sheet = sheet_manager.sheet if sheet_manager else None
    
    def check_and_create_columns(self, text, extracted_data):
        try:
            if not self.sheet:
                return False
            
            column_keywords = {
                'joining date': ['joining date', 'start date', 'تاریخ شمولیت', 'شروع کی تاریخ'],
                'phone': ['phone', 'mobile', 'contact', 'فون', 'موبائل', 'رابطہ'],
                'commission': ['commission', 'کمیشن', 'bonus', 'بونس'],
                'salary': ['salary', 'تنخواہ', 'pay', 'پے', 'monthly', 'ماہانہ'],
                'address': ['address', 'پتہ', 'location', 'مقام'],
                'email': ['email', 'ای میل', 'mail', 'میل'],
                'experience': ['experience', 'تجربہ', 'years', 'سال'],
                'qualification': ['qualification', 'تعلیم', 'degree', 'ڈگری', 'education'],
            }
            
            new_columns = []
            current_headers = self.sheet.row_values(1)
            
            for col_name, keywords in column_keywords.items():
                exists = False
                for header in current_headers:
                    if col_name.lower() in header.lower():
                        exists = True
                        break
                if not exists:
                    for keyword in keywords:
                        if keyword in text.lower():
                            new_columns.append(col_name)
                            break
            
            if new_columns:
                logger.info(f"📋 Creating new columns: {new_columns}")
                for col_name in new_columns:
                    self._create_column(col_name)
                if extracted_data:
                    for key in extracted_data.keys():
                        if key not in current_headers and key not in new_columns:
                            self._create_column(key)
                return True
            return False
        except Exception as e:
            logger.error(f"❌ Dynamic column creation failed: {e}")
            return False
    
    def _create_column(self, col_name):
        try:
            self.sheet.add_cols(1)
            headers = self.sheet.row_values(1)
            self.sheet.update_cell(1, len(headers), col_name)
            logger.info(f"✅ Created new column: {col_name}")
            time.sleep(0.5)
            return True
        except Exception as e:
            logger.error(f"❌ Failed to create column {col_name}: {e}")
            return False
