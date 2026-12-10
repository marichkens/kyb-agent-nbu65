"""Ukrainian -> Latin transliteration per Cabinet of Ministers Resolution No.55
of 27.01.2010, plus a few Russian letters that appear in foreign lists."""

from __future__ import annotations

import re

_BASE = {
    "а": "a", "б": "b", "в": "v", "г": "h", "ґ": "g", "д": "d", "е": "e", "є": "ie", "ж": "zh",
    "з": "z", "и": "y", "і": "i", "ї": "i", "й": "i", "к": "k", "л": "l", "м": "m", "н": "n",
    "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u", "ф": "f", "х": "kh", "ц": "ts",
    "ч": "ch", "ш": "sh", "щ": "shch", "ь": "", "ю": "iu", "я": "ia", "'": "", "’": "", "ʼ": "",
    # Russian-only letters (foreign lists)
    "ы": "y", "э": "e", "ъ": "", "ё": "e",
}
_INITIAL = {"є": "ye", "ї": "yi", "й": "y", "ю": "yu", "я": "ya"}


def _word(w: str) -> str:
    w = w.lower().replace("зг", "zgh")
    out = []
    for i, ch in enumerate(w):
        if i == 0 and ch in _INITIAL:
            out.append(_INITIAL[ch])
        else:
            out.append(_BASE.get(ch, ch))
    return "".join(out)


def translit(text: str) -> str:
    return " ".join(_word(w) for w in re.split(r"\s+", text.strip()) if w)


def name_key(text: str) -> str:
    """Lower-case Latin key without punctuation, for fuzzy comparison."""
    t = translit(text) if re.search(r"[А-Яа-яІіЇїЄєҐґ]", text) else text.lower()
    t = re.sub(r"[^a-z0-9 ]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()
