import logging
import time
from datetime import datetime
import gspread
from oauth2client.service_account import ServiceAccountCredentials

logger = logging.getLogger(__name__)

REQUIRED_COLUMNS = [
    'Name', 'Field', 'Supervisor', 'Phone', 
    'Registration Date', 'Time', 'Commission', 
    'Salary', 'Joining Date', 'Additional Info'
]

class SheetManager:
    def __init__(self, credentials_file="credentials.json"):
        self.client = None
        self.sheet = None
        self.column_map = {}
        self._connect(credentials_file)
    
    def _connect(self, credentials_file):
        try:
            scope = ['https://spreadsheets.google.com/feeds', 'https://www.googleapis.com/auth/drive']
            creds = ServiceAccountCredentials.from_json_keyfile_name(credentials_file, scope)
            self.client = gspread.authorize(creds)
            logger.info("✅ Connected to Google Sheets")
        except Exception as e:
            logger.error(f"❌ Failed to connect: {e}")
    
    def open_sheet(self, sheet_id):
        try:
            self.sheet = self.client.open_by_key(sheet_id).sheet1
            logger.info(f"✅ Connected to: {self.sheet.title}")
            self._setup_columns()
            return True
        except Exception as e:
            logger.error(f"❌ Failed to open sheet: {e}")
            return False
    
    def _setup_columns(self):
        try:
            headers = self.sheet.row_values(1)
            if not headers or all(h == '' for h in headers):
                logger.info("📋 Creating columns...")
                for i, col_name in enumerate(REQUIRED_COLUMNS, 1):
                    self.sheet.update_cell(1, i, col_name)
                    time.sleep(0.3)
                    logger.info(f"➕ Added: {col_name}")
            else:
                current_len = len(headers)
                for i, col_name in enumerate(REQUIRED_COLUMNS, 1):
                    if i > current_len:
                        self.sheet.update_cell(1, i, col_name)
                        time.sleep(0.3)
                        logger.info(f"➕ Added: {col_name}")
            final_headers = self.sheet.row_values(1)
            for idx, col_name in enumerate(final_headers, 1):
                if col_name.strip():
                    self.column_map[col_name.strip()] = idx
            logger.info(f"📋 Columns ready: {list(self.column_map.keys())}")
        except Exception as e:
            logger.error(f"❌ Column setup failed: {e}")
    
    def check_duplicate(self, name, field):
        try:
            existing = self.sheet.get_all_values()
            for row in existing:
                if row and name.lower() in str(row[0]).lower():
                    if len(row) > 1 and field.lower() in str(row[1]).lower():
                        return True
            return False
        except:
            return False
    
    def save_entry(self, data):
        try:
            if not self.sheet:
                return False
            name = data.get('name', '').strip()
            field = data.get('field', '').strip()
            if not name or not field:
                return False
            from utils.supervisor_assigner import assign_supervisor
            supervisor = assign_supervisor(field)
            if self.check_duplicate(name, field):
                logger.info(f"⚠️ Duplicate: {name} - {field}")
                return False
            name_col = self.column_map.get('Name', 1)
            field_col = self.column_map.get('Field', 2)
            sup_col = self.column_map.get('Supervisor', 3)
            phone_col = self.column_map.get('Phone', 4)
            date_col = self.column_map.get('Registration Date', 5)
            time_col = self.column_map.get('Time', 6)
            max_col = max(self.column_map.values()) if self.column_map else 10
            row = [''] * max_col
            row[name_col - 1] = name
            row[field_col - 1] = field
            row[sup_col - 1] = supervisor
            row[phone_col - 1] = data.get('phone', '')
            row[date_col - 1] = datetime.now().strftime('%Y-%m-%d')
            row[time_col - 1] = datetime.now().strftime('%H:%M:%S')
            self.sheet.append_row(row)
            logger.info(f"✅ Saved: {name} - {field} (Supervisor: {supervisor})")
            return {'name': name, 'field': field, 'supervisor': supervisor}
        except Exception as e:
            logger.error(f"❌ Save failed: {e}")
            return False
