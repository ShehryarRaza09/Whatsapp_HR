"""
Supervisor Assignment - COMPLETE VERSION with ALL Fields
"""

import logging
logger = logging.getLogger(__name__)

SUPERVISOR_MAPPING = {
    # ====== Web Development ======
    'web development': 'Usman',
    'ویب ڈویلپمنٹ': 'Usman',
    'web design': 'Usman',
    'ویب ڈیزائن': 'Usman',
    'software development': 'Usman',
    'سافٹ ویئر ڈویلپمنٹ': 'Usman',
    'frontend': 'Usman',
    'فرنٹ اینڈ': 'Usman',
    'backend': 'Usman',
    'بیک اینڈ': 'Usman',
    'full stack': 'Usman',
    'فل سٹیک': 'Usman',
    'cloud computing': 'Usman',
    'کلاؤڈ کمپیوٹنگ': 'Usman',
    'devops': 'Usman',
    'ڈیوآپس': 'Usman',
    'networking': 'Usman',
    'نیٹ ورکنگ': 'Usman',
    'programming': 'Usman',
    'پروگرامنگ': 'Usman',
    'coding': 'Usman',
    'کوڈنگ': 'Usman',
    'java': 'Usman',
    'پائتھون': 'Usman',
    'javascript': 'Usman',
    'react': 'Usman',
    'android': 'Usman',
    'ios': 'Usman',
    'website': 'Usman',
    'application': 'Usman',
    'api': 'Usman',
    'docker': 'Usman',
    'kubernetes': 'Usman',
    'aws': 'Usman',
    'azure': 'Usman',
    'gcp': 'Usman',
    
    # ====== Graphic Design ======
    'graphic design': 'Sara',
    'گرافک ڈیزائن': 'Sara',
    'ui/ux design': 'Sara',
    'یوآئی یوایکس ڈیزائن': 'Sara',
    'ui design': 'Sara',
    'ux design': 'Sara',
    'visual design': 'Sara',
    'ویژوئل ڈیزائن': 'Sara',
    'graphic': 'Sara',
    'گرافک': 'Sara',
    'design': 'Sara',
    'ڈیزائن': 'Sara',
    'art': 'Sara',
    'فن': 'Sara',
    'adobe': 'Sara',
    'photoshop': 'Sara',
    'illustrator': 'Sara',
    'figma': 'Sara',
    'branding': 'Sara',
    'logo': 'Sara',
    'typography': 'Sara',
    'animation': 'Sara',
    
    # ====== Data Science ======
    'data science': 'Hamza',
    'ڈیٹا سائنس': 'Hamza',
    'machine learning': 'Hamza',
    'مشین لرننگ': 'Hamza',
    'deep learning': 'Hamza',
    'ڈیپ لرننگ': 'Hamza',
    'data analytics': 'Hamza',
    'ڈیٹا اینالیٹکس': 'Hamza',
    'artificial intelligence': 'Hamza',
    'مصنوعی ذہانت': 'Hamza',
    'ai': 'Hamza',
    'database': 'Hamza',
    'ڈیٹابیس': 'Hamza',
    'statistics': 'Hamza',
    'شماریات': 'Hamza',
    'big data': 'Hamza',
    'بگ ڈیٹا': 'Hamza',
    'hadoop': 'Hamza',
    'spark': 'Hamza',
    'pandas': 'Hamza',
    'numpy': 'Hamza',
    'sql': 'Hamza',
    'nosql': 'Hamza',
    
    # ====== AI Engineering ======
    'ai engineering': 'Ali',
    'اے آئی انجینئرنگ': 'Ali',
    'artificial intelligence engineering': 'Ali',
    'مصنوعی ذہانت انجینئرنگ': 'Ali',
    'robotics': 'Ali',
    'روبٹکس': 'Ali',
    'automation': 'Ali',
    'آٹومیشن': 'Ali',
    'cybersecurity': 'Ali',
    'سائبر سیکیورٹی': 'Ali',
    'security': 'Ali',
    'سیکیورٹی': 'Ali',
    'robotics engineering': 'Ali',
    'robotics': 'Ali',
    'machinery': 'Ali',
    'electronics': 'Ali',
    'sensor': 'Ali',
    'control': 'Ali',
    'system': 'Ali',
    'computer vision': 'Ali',
    'کمپیوٹر وژن': 'Ali',
    
    # ====== Marketing - ALL VARIATIONS ======
    'marketing': 'Fatima',
    'مارکیٹنگ': 'Fatima',
    'مارکٹین': 'Fatima',
    'مارکٹنگ': 'Fatima',
    'مارکٹ': 'Fatima',
    'مارکیٹ': 'Fatima',
    'مارکٹینگ': 'Fatima',
    'مارکیٹینگ': 'Fatima',
    'digital marketing': 'Fatima',
    'ڈیجیٹل مارکیٹنگ': 'Fatima',
    'social media': 'Fatima',
    'سوشل میڈیا': 'Fatima',
    'content marketing': 'Fatima',
    'کانٹینٹ مارکیٹنگ': 'Fatima',
    'seo': 'Fatima',
    'sem': 'Fatima',
    'project management': 'Fatima',
    'پروجیکٹ مینجمنٹ': 'Fatima',
    'business': 'Fatima',
    'بزنس': 'Fatima',
    'finance': 'Fatima',
    'فنانس': 'Fatima',
    'sales': 'Fatima',
    'سیلز': 'Fatima',
    'advertising': 'Fatima',
    'ایڈورٹائزنگ': 'Fatima',
    'promotion': 'Fatima',
    'پروموشن': 'Fatima',
    'brand': 'Fatima',
    'برانڈ': 'Fatima',
    'email marketing': 'Fatima',
    'influencer marketing': 'Fatima',
    'affiliate marketing': 'Fatima',
    'ppc': 'Fatima',
    
    # ====== Blockchain ======
    'blockchain': 'Bilal',
    'بلاک چین': 'Bilal',
    'crypto': 'Bilal',
    'کرپٹو': 'Bilal',
    'web3': 'Bilal',
    'smart contracts': 'Bilal',
    'سمارٹ کنٹریکٹس': 'Bilal',
    'defi': 'Bilal',
    'nft': 'Bilal',
    'ڈی فائی': 'Bilal',
    'token': 'Bilal',
    'ٹوکن': 'Bilal',
    'bitcoin': 'Bilal',
    'بٹ کوئن': 'Bilal',
    'ethereum': 'Bilal',
    'ایتھیرئم': 'Bilal',
    'proof of stake': 'Bilal',
    'node': 'Bilal',
    'mining': 'Bilal',
    'wallet': 'Bilal',
    'distributed ledger': 'Bilal',
}

def assign_supervisor(field):
    """Assign supervisor based on field mapping - handles ALL variations"""
    field_lower = field.lower().strip()
    
    # Check exact matches
    if field_lower in SUPERVISOR_MAPPING:
        return SUPERVISOR_MAPPING[field_lower]
    
    # Check partial matches
    for key, supervisor in SUPERVISOR_MAPPING.items():
        if key in field_lower or field_lower in key:
            return supervisor
    
    return 'TBD'

def get_supervisor_for_field(field):
    """Get supervisor for a field (alias for assign_supervisor)"""
    return assign_supervisor(field)
