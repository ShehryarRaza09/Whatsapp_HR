"""Answers questions using the rows in the sheet. Replies are in Roman Urdu."""
from typing import Dict, List

from .extractor import Query
from .fields import FieldCatalog, norm
from .textparse import fmt_number, format_day_month, parse_any_date, to_number

BASE_DETAIL_SKIP = {"name", "field", "supervisor", "registration date", "time"}


def _get(record: Dict[str, str], column: str) -> str:
    for k, v in record.items():
        if norm(k) == norm(column):
            return v
    return ""


def _plural(n: int, word: str = "student") -> str:
    return f"{n} {word}" + ("s" if n != 1 else "")


def _money(value: str, column: str) -> str:
    value = str(value).strip()
    if value.endswith("%"):
        return value
    n = to_number(value)
    return f"{fmt_number(n)} PKR" if n is not None else value


class QueryEngine:
    def __init__(self, catalog: FieldCatalog):
        self.catalog = catalog

    def _filter(self, q: Query, records: List[Dict[str, str]], use_name: bool = True) -> List[Dict[str, str]]:
        rows = records
        if use_name and q.name:
            target = norm(q.name)
            exact = [r for r in rows if norm(_get(r, "Name")) == target]
            # "Ali" also finds "Ali Khan" when there is no exact match.
            rows = exact or [r for r in rows if norm(_get(r, "Name")).split(" ")[:1] == target.split(" ")[:1]]
        if q.field:
            rows = [r for r in rows if self.catalog.normalize(_get(r, "Field")) == q.field]
        if q.supervisor:
            rows = [r for r in rows if norm(_get(r, "Supervisor")) == norm(q.supervisor)]
        if q.date_from or q.date_to:
            kept = []
            for r in rows:
                d = parse_any_date(_get(r, "Registration Date"))
                if d and (not q.date_from or d >= q.date_from) and (not q.date_to or d <= q.date_to):
                    kept.append(r)
            rows = kept
        return rows

    def _scope(self, q: Query) -> str:
        parts = []
        if q.date_label:
            parts.append(q.date_label)
        elif q.date_from and q.date_to:
            if q.date_from == q.date_to:
                parts.append(f"{format_day_month(q.date_from.day, q.date_from.month)} ko")
            else:
                parts.append(f"{q.date_from:%d %b} se {q.date_to:%d %b} tak")
        if q.supervisor:
            parts.append(f"Supervisor {q.supervisor} ke under")
        if q.field:
            parts.append(f"{q.field} field mein")
        text = " ".join(parts)
        return text[:1].upper() + text[1:] if text else ""

    def answer(self, q: Query, records: List[Dict[str, str]]) -> str:
        if q.action == "lookup" and q.name:
            return self._lookup(q, records)
        if q.action == "sum" or (q.action == "lookup" and q.target):
            return self._sum(q, records)
        return self._count(q, records)

    def _count(self, q: Query, records) -> str:
        rows = self._filter(q, records)
        scope = self._scope(q)
        one = len(rows) == 1
        if q.date_from or q.date_to:
            verb = "register hua" if one else "register hue"
        else:
            verb = "registered hai" if one else "registered hain"
        if q.name:
            return f"{q.name} naam ke {_plural(len(rows), 'record')} hain." if rows else f"{q.name} naam ka koi record nahi mila."
        if not rows:
            if not scope:
                return "Abhi tak koi student registered nahi hai."
            dated = q.date_from or q.date_to
            return f"{scope} koi student {'register nahi hua' if dated else 'registered nahi hai'}."
        prefix = f"{scope} total" if scope else "Total"
        return f"{prefix} {_plural(len(rows))} {verb}."

    def _lookup(self, q: Query, records) -> str:
        rows = self._filter(q, records)
        if not rows:
            return f"{q.name} naam ka koi record nahi mila."
        answers = []
        for r in rows:
            name = _get(r, "Name") or q.name
            if q.target:
                value = _get(r, q.target)
                col = q.target.lower()
                if not value:
                    answers.append(f"{name} ki {col} sheet mein darj nahi hai.")
                elif norm(q.target) in ("salary", "commission"):
                    gender_word = "ki" if norm(q.target) == "salary" else "ka"
                    answers.append(f"{name} {gender_word} {col} {_money(value, q.target)} hai.")
                else:
                    answers.append(f"{name} ki {col}: {value}.")
            else:
                field, sup = _get(r, "Field") or "?", _get(r, "Supervisor") or "?"
                line = f"{name} {field} field mein registered hai aur supervisor {sup} hai."
                extras = [f"{k}: {v}" for k, v in r.items() if v and norm(k) not in BASE_DETAIL_SKIP]
                reg = _get(r, "Registration Date")
                if reg:
                    extras.insert(0, f"Registration Date: {reg}")
                if extras:
                    line += " (" + ", ".join(extras) + ")"
                answers.append(line)
        return "\n".join(answers)

    def _sum(self, q: Query, records) -> str:
        col = q.target or "Commission"
        rows = self._filter(q, records)
        scope = self._scope(q)
        who = f"{q.name} ka" if q.name else (f"{scope} total" if scope else "Total")
        if not rows:
            return f"{scope or 'Is filter'} ke liye koi record nahi mila."
        numbers = [to_number(_get(r, col)) for r in rows]
        numbers = [n for n in numbers if n is not None]
        if not numbers:
            return f"{who} {col.lower()} ka data sheet mein nahi hai."
        return f"{who} {col.lower()} {fmt_number(sum(numbers))} PKR hai ({_plural(len(numbers), 'record')})."
