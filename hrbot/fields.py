"""Field catalog: canonical field names, their spoken variations, and supervisor assignment.

Edit config/supervisor_mapping.json to change fields or supervisors; no code change needed.
"""
import json
import re
from difflib import SequenceMatcher
from pathlib import Path
from typing import List, Optional, Tuple

from .config import ROOT

MAPPING_FILE = ROOT / "config" / "supervisor_mapping.json"
UNASSIGNED = "Unassigned"


def norm(text) -> str:
    """Case-insensitive, whitespace-normalised form used for comparisons."""
    return re.sub(r"\s+", " ", str(text or "")).strip().casefold()


class FieldCatalog:
    def __init__(self, path: Path = MAPPING_FILE):
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        self.fields = {}  # canonical -> supervisor
        self.supervisor_spellings = {}  # other spelling -> supervisor name ("عثمان" -> "Usman")
        aliases = []
        for canonical, info in data.items():
            self.fields[canonical] = info.get("supervisor") or UNASSIGNED
            for spelling in info.get("supervisor_spellings", []):
                self.supervisor_spellings[spelling] = self.fields[canonical]
            for alias in [canonical] + list(info.get("aliases", [])):
                aliases.append((norm(alias), canonical))
        # Longest aliases first, so "digital marketing" wins over "marketing".
        aliases.sort(key=lambda a: len(a[0]), reverse=True)
        # Multi-word spellings that are long enough to match misspellings safely.
        self._fuzzy_aliases = [(a, c) for a, c in aliases if " " in a and len(a) >= 9]
        self._patterns = [
            (re.compile(r"(?<!\w)" + re.escape(alias).replace(r"\ ", r"\s+") + r"(?!\w)", re.IGNORECASE), canonical)
            for alias, canonical in aliases
        ]

    def find_all(self, text: str) -> List[Tuple[int, int, str]]:
        """All non-overlapping field mentions in text, as (start, end, canonical), in text order.

        Exact spellings first; then close misspellings ("we development", "grafic design").
        """
        taken = []
        for pattern, canonical in self._patterns:
            for m in pattern.finditer(text):
                if any(m.start() < e and s < m.end() for s, e, _ in taken):
                    continue
                taken.append((m.start(), m.end(), canonical))
        words = [(m.start(), m.end(), m.group(0).casefold()) for m in re.finditer(r"[^\s,;.]+", text)]
        for size in (3, 2):
            for i in range(len(words) - size + 1):
                start, end = words[i][0], words[i + size - 1][1]
                if any(start < e and s < end for s, e, _ in taken):
                    continue
                phrase = " ".join(w for _, _, w in words[i:i + size])
                best = max(((SequenceMatcher(None, phrase, alias).ratio(), canonical)
                            for alias, canonical in self._fuzzy_aliases if alias.count(" ") == size - 1),
                           default=(0, None))
                if best[0] >= 0.88:
                    taken.append((start, end, best[1]))
        return sorted(taken)

    def normalize(self, raw: Optional[str]) -> str:
        """Map any spelling ("web developer", "ویب ڈویلپمنٹ") to its canonical field name."""
        if not raw:
            return ""
        found = self.find_all(raw)
        if found:
            return found[0][2]
        cleaned = re.sub(r"\s+", " ", raw).strip()
        return cleaned.title() if cleaned.isascii() else cleaned

    def with_supervisor_names(self, text: str) -> str:
        """Replace other spellings of supervisor names with the sheet spelling."""
        for spelling, name in sorted(self.supervisor_spellings.items(), key=lambda kv: len(kv[0]), reverse=True):
            text = re.sub(r"(?<!\w)" + re.escape(spelling) + r"(?!\w)", name, text, flags=re.IGNORECASE)
        return text

    def supervisor_for(self, field: str) -> str:
        return self.fields.get(self.normalize(field), UNASSIGNED)

    def supervisors(self) -> List[str]:
        return sorted({s for s in self.fields.values() if s != UNASSIGNED})

    def names(self) -> List[str]:
        return list(self.fields)
