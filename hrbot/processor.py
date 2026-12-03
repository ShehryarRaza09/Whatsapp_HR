"""Turns one message (typed, or a transcribed voice note) into a reply."""
import logging
from datetime import date
from typing import Optional

from .extractor import Extractor, Parsed
from .fields import FieldCatalog, UNASSIGNED
from .queries import QueryEngine
from .store import Store

logger = logging.getLogger(__name__)

HELP = (
    "Main samajh nahi saka. Aise bhejein:\n"
    "• Data: \"Bilal web development, Hamza graphic design\"\n"
    "• Detail: \"Ali joining date 10 March salary 50000\"\n"
    "• Sawal: \"Usman ke under kitne students hain?\" / \"April mein kitne students register hue?\""
)


class MessageProcessor:
    def __init__(self, store: Store, extractor: Extractor, catalog: FieldCatalog):
        self.store = store
        self.extractor = extractor
        self.catalog = catalog
        self.engine = QueryEngine(catalog)

    def handle(self, text: str, today: Optional[date] = None) -> str:
        today = today or date.today()
        records = self.store.records()
        headers = self.store.headers()
        names = [r.get("Name", "") for r in records if r.get("Name")]
        supervisors = sorted(set(self.catalog.supervisors()) | {r.get("Supervisor", "") for r in records} - {"", UNASSIGNED})
        parsed: Parsed = self.extractor.parse(text, names, supervisors, headers, today)
        logger.info("Understood as %s: %s", parsed.kind, parsed.records or parsed.query)
        if parsed.kind == "data":
            return self._save(parsed, today)
        if parsed.kind == "query" and parsed.query:
            return self.engine.answer(parsed.query, records)
        return HELP

    def _save(self, parsed: Parsed, today: date) -> str:
        added, updated, skipped, missing, new_cols = [], [], [], [], []
        for rec in parsed.records:
            row = {"Name": rec.name, **rec.extra}
            if rec.field:
                field = self.catalog.normalize(rec.field)
                row.update({"Field": field, "Supervisor": self.catalog.supervisor_for(field),
                            "Registration Date": today.isoformat()})
            status, created = self.store.upsert(row)
            new_cols += [c for c in created if c not in new_cols]
            details = ", ".join(f"{k}: {v}" for k, v in rec.extra.items())
            if status == "added":
                line = f"• {rec.name} → {row['Field']} (Supervisor: {row['Supervisor']})"
                added.append(line + (f" — {details}" if details else ""))
            elif status == "updated":
                updated.append(f"• {rec.name}: {details}")
            elif status == "duplicate":
                skipped.append(f"• {rec.name}" + (f" ({row.get('Field')})" if row.get("Field") else ""))
            else:
                missing.append(f"• {rec.name}")

        parts = []
        if added:
            parts.append(f"✅ {len(added)} entr{'y' if len(added) == 1 else 'ies'} save ho gayi:\n" + "\n".join(added))
        if updated:
            parts.append("✏️ Update ho gaya:\n" + "\n".join(updated))
        if skipped:
            parts.append("⚠️ Pehle se mojood (dobara save nahi kiya):\n" + "\n".join(skipped))
        if missing:
            parts.append("❓ Ye naam sheet mein nahi mile — field bhi batayein:\n" + "\n".join(missing))
        if new_cols:
            parts.append("➕ Nayi column bani: " + ", ".join(new_cols))
        return "\n\n".join(parts) or HELP
