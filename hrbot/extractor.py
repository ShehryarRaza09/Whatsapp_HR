"""Understands a message: is it new data (registrations) or a question?

Two engines:
- AI (Groq, free tier) when GROQ_API_KEY is set: handles free-form Urdu, Roman Urdu and English.
- Built-in rules otherwise (and as a fallback if the AI call fails).
"""
import json
import logging
import re
from dataclasses import dataclass, field as dc_field
from datetime import date, timedelta
from difflib import get_close_matches
from typing import Dict, List, Optional

from .fields import FieldCatalog, norm
from .store import canonical_column
from .textparse import (AMOUNT_RE, FULL_MONTHS, clean, find_date, format_day_month, month_range,
                        parse_amount, week_start, MONTHS)

logger = logging.getLogger(__name__)


@dataclass
class Record:
    name: str
    field: str = ""  # empty = update an existing person
    extra: Dict[str, str] = dc_field(default_factory=dict)


@dataclass
class Query:
    action: str = "count"  # count | lookup | sum
    target: Optional[str] = None  # column to read for lookup/sum (e.g. Salary); None = full details
    name: Optional[str] = None
    field: Optional[str] = None
    supervisor: Optional[str] = None
    date_from: Optional[date] = None
    date_to: Optional[date] = None
    date_label: Optional[str] = None


@dataclass
class Parsed:
    kind: str  # data | query | unknown
    records: List[Record] = dc_field(default_factory=list)
    query: Optional[Query] = None


# ---------------------------------------------------------------- rule vocabulary
QUESTION_RE = re.compile(
    r"\?|(?<!\w)(kitne|kitna|kitni|kitny|kitnay|ketne|kya|kon|kaun|koun|kis|kaise|kese|kahan|batao|btao|"
    r"bataen|bataein|bataiye|batayein|bataye|how many|how much|who|what|which|whose|tell me|show me|"
    r"کتنے|کتنا|کتنی|کون|کس|کونسی|کونسے|بتاؤ|بتاو|بتائیں|بتایں)(?!\w)",
    re.I,
)
SPLIT_RE = re.compile(r"[,;\n]|\.(?=\s|$)|(?<!\w)(?:aur|or|and|اور|نیز)(?!\w)", re.I)
TOKEN_RE = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)?")

STOPWORDS = {
    # Roman Urdu / English filler
    "aaj", "aj", "today", "kal", "yesterday", "student", "students", "candidate", "candidates", "register",
    "registered", "registration", "registrations", "hue", "hui", "huye", "huay", "hua", "howe", "hoye", "hain",
    "hai", "hy", "hen", "he", "ha", "hoa", "hoi", "hoe", "hwa", "hwe", "reguster", "rejister", "registr", "ka", "ki", "ke", "ko", "ne", "se", "mein", "main", "me", "mai", "ma", "mn",
    "field", "naam", "name", "new", "naya", "nayi", "naye", "wala", "wali", "wale", "sir", "the", "a", "an",
    "is", "are", "was", "were", "has", "have", "had", "joined", "join", "joining", "in", "for", "of", "as",
    "under", "supervisor", "also", "bhi", "aur", "and", "or", "ek", "do", "teen", "char", "paanch", "one",
    "two", "three", "four", "five", "admission", "admitted", "liya", "li", "le", "gaya", "gayi", "gaye",
    "kiya", "kia", "ho", "gya", "gai", "hogaya", "with", "to", "into", "at", "on", "his", "her", "their",
    "date", "salary", "commission", "phone", "email", "course", "department", "kar", "karwaya", "enroll",
    "enrolled", "added", "add", "please", "ok", "okay", "ji", "jee", "hello", "hi", "assalam", "alaikum",
    "salam", "brother", "bhai", "sab", "total", "people", "person", "persons", "log", "bande", "who",
    "today's", "this", "that", "these", "following", "pk", "rs", "pkr", "rupees", "rupay", "per", "month",
    "us", "unka", "uska", "iska", "inka", "jo", "hum", "we", "our", "team", "batch", "class",
    "kitne", "kitna", "kitni", "kitny", "kitnay", "kya", "kon", "kaun", "koun", "kis", "kaise", "kese",
    "kahan", "batao", "btao", "bataen", "bataein", "bataiye", "batayein", "bataye", "what", "which", "whose",
    "how", "many", "much", "tell", "me", "show", "list", "details", "detail", "info", "record",
    "کتنے", "کتنا", "کتنی", "کون", "کس", "بتاؤ", "بتائیں",
    # Urdu
    "آج", "طلبا", "طلباء", "طالب", "علم", "رجسٹر", "رجسٹرڈ", "ہوئے", "ہوا", "ہوئی", "ہیں", "ہے", "کا", "کی",
    "کے", "نے", "میں", "اور", "نام", "نیا", "نئے", "سٹوڈنٹ", "سٹوڈنٹس", "اسٹوڈنٹس", "کو", "سے", "بھی", "جی",
    "تاریخ", "تنخواہ", "کمیشن", "فیلڈ", "داخلہ", "لیا", "گیا", "کیا", "ہو", "گئے", "کل", "یہ", "وہ",
}
STOPWORDS |= set(MONTHS)

SALARY_WORDS = r"salary|salry|selary|tankhwah|tankhwa|tankha|tankhah|pay|تنخواہ|سیلری|سیلیری"
COMMISSION_WORDS = r"commission|comission|commision|commisson|کمیشن"
SALARY_RE = re.compile(rf"(?:{SALARY_WORDS})\D{{0,20}}?{AMOUNT_RE}", re.I)
SALARY_REV_RE = re.compile(rf"{AMOUNT_RE}\s*(?:pkr|rs|rupees|rupay|روپے)?\s*(?:ki|ka|ke|کی|کا)?\s*(?:{SALARY_WORDS})", re.I)
COMMISSION_RE = re.compile(rf"(?:{COMMISSION_WORDS})\D{{0,20}}?{AMOUNT_RE}", re.I)
COMMISSION_REV_RE = re.compile(rf"{AMOUNT_RE}\s*(?:pkr|rs|rupees|rupay|روپے)?\s*(?:ki|ka|ke|کی|کا)?\s*(?:{COMMISSION_WORDS})", re.I)
PHONE_RE = re.compile(r"(?<!\d)(\+?92[\s-]?3\d{2}[\s-]?\d{7}|03\d{2}[\s-]?\d{7})(?!\d)")
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
NAMED_DATE_RE = re.compile(r"(?<!\w)([A-Za-z]+)\s+(?:ki\s+|ka\s+|ke\s+)?date(?!\w)", re.I)
JOINING_RE = re.compile(r"joining|join|joined|start|shamooliyat|جوائننگ|جوائن|شمولیت", re.I)
COLON_RE = re.compile(r"(?<!\w)([A-Za-z][A-Za-z ]{1,24}?)\s*[:=]\s*([^,;\n]+)")

UNDER_RE = re.compile(
    r"(?<!\w)(?:ke|ki|k|کے|کی)\s+(?:under|undr|neeche|niche|supervision|team|ٹیم|انڈر|نیچے|نگرانی|سپرویژن)(?!\w)"
    r"|(?<!\w)under\s+(?:supervisor\s+)?(?=\w)|supervised by|supervisor\s+\w+\s+(?:ke|ki|ka)\s+(?:students|candidates)",
    re.I,
)
SUPERVISOR_WORD_RE = re.compile(r"supervisor|supervise|incharge|in charge|سپروائزر|سپر وائزر|انچارج", re.I)
FIELD_WORD_RE = re.compile(r"(?<!\w)(field|course|department|program|programme|kis field|فیلڈ|شعبہ|کورس)(?!\w)", re.I)
COUNT_WORD_RE = re.compile(r"(?<!\w)(kitne|kitni|kitna|kitny|kitnay|how many|count|number of|total|کتنے|کتنی|کل)(?!\w)", re.I)
TODAY_RE = re.compile(r"(?<!\w)(aaj|aj|today|آج)(?!\w)", re.I)
YESTERDAY_RE = re.compile(r"(?<!\w)(yesterday|guzishta kal|گزشتہ کل)(?!\w)", re.I)
THIS_MONTH_RE = re.compile(r"(?<!\w)(is|iss|this)\s+(mahine|maheene|mahinay|month)(?!\w)|اس مہینے", re.I)
LAST_MONTH_RE = re.compile(r"(?<!\w)(pichle|pichlay|last|previous)\s+(mahine|maheene|mahinay|month)(?!\w)|پچھلے مہینے", re.I)
THIS_WEEK_RE = re.compile(r"(?<!\w)(is|iss|this)\s+(hafte|haftay|week)(?!\w)|اس ہفتے", re.I)


def closest_supervisor(heard: Optional[str], supervisors: List[str]) -> Optional[str]:
    """Voice notes mishear names ("Usama"/"Osama ke under" for Usman): use the closest supervisor's spelling."""
    if not heard:
        return None

    def sound(name: str) -> str:  # Urdu names spelled differently in English sound the same
        s = norm(name)
        for a, b in (("aa", "a"), ("ee", "i"), ("oo", "u"), ("o", "u"), ("w", "v"), ("ph", "f")):
            s = s.replace(a, b)
        return s.rstrip("h")

    by_sound = {sound(s): s for s in supervisors}
    if norm(heard) in {norm(s) for s in supervisors}:
        return next(s for s in supervisors if norm(s) == norm(heard))
    close = get_close_matches(sound(heard), list(by_sound), n=1, cutoff=0.7)
    return by_sound[close[0]] if close else heard


class Extractor:
    def __init__(self, catalog: FieldCatalog, groq_client=None, model: str = "openai/gpt-oss-120b"):
        self.catalog = catalog
        self.client = groq_client
        self.model = model

    # ------------------------------------------------------------ public
    def parse(self, text: str, known_names: List[str], supervisors: List[str], headers: List[str],
              today: Optional[date] = None) -> Parsed:
        today = today or date.today()
        text = clean(text).strip()
        if not text:
            return Parsed("unknown")
        if self.client:
            try:
                parsed = self._parse_ai(text, known_names, supervisors, headers, today)
                if parsed:
                    return parsed
            except Exception as e:  # network error, bad JSON, rate limit...
                logger.warning("AI parsing failed, using rules instead: %s", e)
        return self.parse_rules(text, known_names, supervisors, headers, today)

    # ------------------------------------------------------------ rules
    def parse_rules(self, text, known_names, supervisors, headers, today) -> Parsed:
        text = clean(text).strip()
        if QUESTION_RE.search(text):
            return Parsed("query", query=self._query_rules(text, known_names, supervisors, headers, today))
        records = self._records_rules(text, known_names)
        if records:
            return Parsed("data", records=records)
        return Parsed("unknown")

    def _pick_name(self, chunk: str, last: bool = True) -> Optional[str]:
        tokens = [t for t in TOKEN_RE.findall(chunk)]
        good = [(i, t) for i, t in enumerate(tokens) if norm(t) not in STOPWORDS and len(t) >= 2]
        if not good:
            return None
        if last:
            i, tok = good[-1]
            parts = [tok]
            # Two-word names like "Muhammad Ali": previous token, adjacent and capitalised.
            if len(good) >= 2 and good[-2][0] == i - 1 and tok[:1].isupper() and good[-2][1][:1].isupper():
                parts.insert(0, good[-2][1])
        else:
            i, tok = good[0]
            parts = [tok]
            if len(good) >= 2 and good[1][0] == i + 1 and tok[:1].isupper() and good[1][1][:1].isupper():
                parts.append(good[1][1])
        return " ".join(p[:1].upper() + p[1:] if p.isascii() else p for p in parts)

    @staticmethod
    def _find_known(text: str, names: List[str]) -> Optional[str]:
        for name in sorted({n for n in names if n}, key=len, reverse=True):
            if re.search(r"(?<!\w)" + re.escape(name) + r"(?!\w)", text, re.I):
                return name
        return None

    def _attributes(self, seg: str):
        """Extra details in a piece of text. Returns ({column: value}, position of first keyword)."""
        attrs, first = {}, len(seg)
        for regex, rev, col in ((SALARY_RE, SALARY_REV_RE, "Salary"), (COMMISSION_RE, COMMISSION_REV_RE, "Commission")):
            m = regex.search(seg) or rev.search(seg)
            if m:
                attrs[col] = parse_amount(m.group(1), m.group(2))
                first = min(first, m.start())
        m = PHONE_RE.search(seg)
        if m:
            attrs["Phone"] = re.sub(r"[\s-]", "", m.group(1))
            first = min(first, m.start())
        m = EMAIL_RE.search(seg)
        if m:
            attrs["Email"] = m.group(0)
            first = min(first, m.start())
        found = find_date(seg)
        if found:
            day, mon, year, pos = found
            named = NAMED_DATE_RE.search(seg)
            if named and norm(named.group(1)) not in ("the", "ki", "ka", "ke"):
                col = canonical_column(f"{named.group(1)} date")
                first = min(first, named.start())
            elif JOINING_RE.search(seg):
                col = "Joining Date"
                first = min(first, JOINING_RE.search(seg).start())
            else:
                col = "Joining Date" if re.search(r"(?<!\w)(date|تاریخ)(?!\w)", seg, re.I) else None
            if col and col != "Registration Date":
                attrs[col] = format_day_month(day, mon, year)
                first = min(first, pos)
        for m in COLON_RE.finditer(seg):
            col = canonical_column(m.group(1))
            if col not in attrs and norm(col) not in ("name", "field", "naam"):
                attrs[col] = m.group(2).strip()
                first = min(first, m.start())
        return attrs, first

    def _records_rules(self, text: str, known_names: List[str]) -> List[Record]:
        records: List[Record] = []
        orphan = {}
        pending = None  # a name said on its own before its field: "Bilal, web development"
        for seg in SPLIT_RE.split(text):
            seg = (seg or "").strip()
            if not seg:
                continue
            matches = self.catalog.find_all(seg)
            attrs, first_attr = self._attributes(seg)
            if not matches and not attrs:
                pending = self._pick_name(seg) or pending
                continue
            if matches:
                prev_end = 0
                new_here = []
                for idx, (start, end, canonical) in enumerate(matches):
                    name = self._pick_name(seg[prev_end:start])
                    if not name and idx == 0 and pending:
                        name = pending
                    pending = None
                    if not name and idx == len(matches) - 1:
                        after = seg[end:first_attr] if first_attr > end else seg[end:]
                        name = self._pick_name(after, last=False)
                    if name:
                        rec = Record(name, canonical)
                        records.append(rec)
                        new_here.append(rec)
                    prev_end = end
                if attrs and new_here:
                    new_here[-1].extra.update(attrs)
                elif attrs:
                    orphan.update(attrs)
            elif attrs:
                if records:
                    records[-1].extra.update(attrs)
                    continue
                name = self._find_known(seg, known_names) or self._pick_name(seg[:first_attr])
                if name:
                    records.append(Record(name, "", attrs))
                else:
                    orphan.update(attrs)
        if orphan and len(records) == 1:
            records[0].extra.update(orphan)
        return records

    def _dates(self, text: str, today: date, q: Query):
        found = find_date(text)
        if found:
            day, mon, year, _ = found
            try:
                d = date(year or today.year, mon, day)
                q.date_from = q.date_to = d
                q.date_label = f"{format_day_month(day, mon)} ko"
                return
            except ValueError:
                pass
        if TODAY_RE.search(text):
            q.date_from = q.date_to = today
            q.date_label = "Aaj"
        elif YESTERDAY_RE.search(text):
            q.date_from = q.date_to = today - timedelta(days=1)
            q.date_label = "Kal"
        elif THIS_WEEK_RE.search(text):
            q.date_from, q.date_to = week_start(today), today
            q.date_label = "Is hafte"
        elif LAST_MONTH_RE.search(text):
            prev = today.replace(day=1) - timedelta(days=1)
            q.date_from, q.date_to = month_range(prev.month, today, prev.year)
            q.date_label = "Pichle mahine"
        elif THIS_MONTH_RE.search(text):
            q.date_from, q.date_to = today.replace(day=1), today
            q.date_label = "Is mahine"
        else:
            for word, month in FULL_MONTHS.items():
                if word == "may":
                    hit = re.search(r"(?<!\w)may\s+(mein|me|main|mai|ma|tak|se)(?!\w)|(?<!\w)in\s+may(?!\w)", text, re.I)
                else:
                    hit = re.search(r"(?<!\w)" + re.escape(word) + r"(?!\w)", text, re.I)
                if hit:
                    year_m = re.search(r"(?<!\d)(20\d\d)(?!\d)", text)
                    q.date_from, q.date_to = month_range(month, today, int(year_m.group(1)) if year_m else None)
                    from .textparse import month_name
                    q.date_label = f"{month_name(month)} mein"
                    break

    def _query_rules(self, text, known_names, supervisors, headers, today) -> Query:
        q = Query()
        if not self._find_known(text, known_names):
            text = self.catalog.with_supervisor_names(text)
        self._dates(text, today, q)
        fields = self.catalog.find_all(text)
        if fields:
            q.field = fields[0][2]

        under = UNDER_RE.search(text)
        name_hit = self._find_known(text, known_names)
        sup_hit = self._find_known(text, supervisors)
        if under and sup_hit:
            q.supervisor = sup_hit
        elif under:
            q.supervisor = closest_supervisor(self._pick_name(text[:under.start()]), supervisors)
        elif name_hit:
            q.name = name_hit
        elif sup_hit:
            q.supervisor = sup_hit

        salary = re.search(rf"(?<!\w)({SALARY_WORDS})(?!\w)", text, re.I)
        commission = re.search(rf"(?<!\w)({COMMISSION_WORDS})(?!\w)", text, re.I)
        wants_supervisor = SUPERVISOR_WORD_RE.search(text) and not under
        wants_field = FIELD_WORD_RE.search(text)
        other_col = None
        for h in headers:
            if h and norm(h) not in ("name", "field", "supervisor") and re.search(
                    r"(?<!\w)" + re.escape(h) + r"(?!\w)", text, re.I):
                other_col = h
                break

        lookup_target = None
        if salary:
            lookup_target = "Salary"
        elif commission:
            lookup_target = "Commission"
        elif wants_supervisor:
            lookup_target = "Supervisor"
        elif wants_field and not COUNT_WORD_RE.search(text):
            lookup_target = "Field"
        elif other_col and not COUNT_WORD_RE.search(text):
            lookup_target = other_col

        if lookup_target and not q.name and not under:
            if q.supervisor and lookup_target not in ("Salary", "Commission"):
                # "Fatima ka supervisor kon hai?" asks about Fatima as a person, even if she is also a supervisor.
                q.name, q.supervisor = q.supervisor, None
            elif not q.supervisor:
                # A person not in the sheet yet: answer "record nahi mila" instead of a total.
                keyword = min((m for m in (salary, commission, wants_supervisor, wants_field) if m),
                              key=lambda m: m.start(), default=None)
                if keyword:
                    q.name = self._pick_name(text[:keyword.start()])

        if lookup_target in ("Salary", "Commission"):
            q.action, q.target = ("lookup" if q.name else "sum"), lookup_target
        elif lookup_target:
            q.action, q.target = "lookup", lookup_target
        elif q.name and not COUNT_WORD_RE.search(text):
            q.action, q.target = "lookup", None
        else:
            q.action = "count"
        if q.action == "lookup" and q.target in ("Supervisor", "Field"):
            q.target = None  # full details answer both
        return q

    # ------------------------------------------------------------ AI
    def _parse_ai(self, text, known_names, supervisors, headers, today) -> Optional[Parsed]:
        prompt = AI_PROMPT.format(
            today=today.isoformat(),
            fields=", ".join(self.catalog.names()),
            supervisors=", ".join(supervisors) or "none",
            columns=", ".join(headers) or "Name, Field, Supervisor, Registration Date",
            names=", ".join(sorted(set(known_names))[:300]) or "none",
        )
        resp = self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "system", "content": prompt}, {"role": "user", "content": text}],
            temperature=0,
            max_tokens=800,
            response_format={"type": "json_object"},
            timeout=30,
        )
        data = json.loads(resp.choices[0].message.content)
        logger.debug("AI result: %s", data)
        kind = data.get("kind")
        if kind == "data":
            records = []
            for r in data.get("records") or []:
                name = str(r.get("name") or "").strip()
                if not name:
                    continue
                extra = {canonical_column(k): str(v).strip() for k, v in (r.get("extra") or {}).items()
                         if v not in (None, "", "unknown")}
                for col, value in extra.items():
                    # "joining date: aaj" -> the actual date
                    if "date" in norm(col) and TODAY_RE.fullmatch(value.strip(" .")):
                        extra[col] = today.isoformat()
                for col in ("Salary", "Commission"):
                    if col in extra:
                        m = re.match(AMOUNT_RE, clean(extra[col]).lower())
                        if m:
                            extra[col] = parse_amount(m.group(1), m.group(2))
                records.append(Record(name, self.catalog.normalize(r.get("field") or ""), extra))
            return Parsed("data", records=records) if records else Parsed("unknown")
        if kind == "query":
            raw = data.get("query") or {}
            q = Query(
                action=raw.get("action") if raw.get("action") in ("count", "lookup", "sum") else "count",
                target=canonical_column(raw["target"]) if raw.get("target") else None,
                name=raw.get("name") or None,
                field=self.catalog.normalize(raw["field"]) if raw.get("field") else None,
                supervisor=closest_supervisor(raw.get("supervisor"), supervisors),
            )
            if q.target in ("Supervisor", "Field", "Name"):
                q.target = None
            for key in ("date_from", "date_to"):
                if raw.get(key):
                    try:
                        setattr(q, key, date.fromisoformat(raw[key]))
                    except ValueError:
                        pass
            if q.date_from and not q.date_to:
                q.date_to = q.date_from
            q.date_label = raw.get("date_label") or None
            return Parsed("query", query=q)
        return Parsed("unknown")


AI_PROMPT = """You are the brain of an HR WhatsApp bot. Messages are in Urdu, Roman Urdu or English
(often transcribed from voice notes, so expect spelling mistakes). Today is {today}.

Decide if the message is DATA (registering people / adding details) or a QUERY (a question about stored data).

Known fields (use these exact names when the message means one of them): {fields}
Supervisors: {supervisors}
Existing sheet columns: {columns}
People already in the sheet: {names}

Reply with JSON only, in exactly this shape:
{{"kind": "data" | "query" | "unknown",
  "records": [{{"name": "...", "field": "...", "extra": {{"Column Name": "value"}}}}],
  "query": {{"action": "count" | "lookup" | "sum", "target": null | "Salary" | "Commission" | "<column>",
            "name": null | "...", "field": null | "...", "supervisor": null | "...",
            "date_from": null | "YYYY-MM-DD", "date_to": null | "YYYY-MM-DD", "date_label": null | "..."}}}}

Rules for DATA:
- One record per person. Write names in English letters with normal capitalisation (Urdu "بلال" -> "Bilal").
- field: map to a known field if it matches (e.g. "web developer" -> "Web Development"); otherwise a short English title.
- If the message only adds details for an existing person, set field to "".
- Every other detail goes in "extra" with a short Title Case column name: "Joining Date", "Salary", "Commission",
  "Phone", "Email", "City", etc. Reuse an existing column name when it means the same thing.
- Dates as "10 March" (add the year only if spoken). Money as plain numbers ("50 hazar" -> "50000"); keep "%" for percentages.
- Do not invent people or details. Ignore greetings and counts like "3 students".

Rules for QUERY:
- "count": how many people match the filters. "lookup": details about one person (target = the column asked about,
  or null for their field and supervisor). "sum": total of a numeric column (e.g. total commission) over the filters.
- "X ke under" / "X ki team" means supervisor = X. A question about a person's own salary/field/supervisor uses name = X.
- Registration-date filters go in date_from/date_to ("aaj" = today; "April mein" = whole April of the most recent April
  not in the future; "is mahine" = first of this month to today). date_label is a short Roman Urdu label such as
  "Aaj", "April mein", "Is mahine".

Examples:
"Aaj 3 students register hue hain. Bilal web development, Hamza graphic design, Sara data science."
-> {{"kind":"data","records":[{{"name":"Bilal","field":"Web Development","extra":{{}}}},{{"name":"Hamza","field":"Graphic Design","extra":{{}}}},{{"name":"Sara","field":"Data Science","extra":{{}}}}]}}
"Ali web development aur joining date 10 March hai."
-> {{"kind":"data","records":[{{"name":"Ali","field":"Web Development","extra":{{"Joining Date":"10 March"}}}}]}}
"Usman ke under kitne students hain?" -> {{"kind":"query","query":{{"action":"count","supervisor":"Usman"}}}}
"Daniel ki salary kitni hai?" -> {{"kind":"query","query":{{"action":"lookup","target":"Salary","name":"Daniel"}}}}
"Fatima ka supervisor kon hai?" -> {{"kind":"query","query":{{"action":"lookup","target":null,"name":"Fatima"}}}}
"""
