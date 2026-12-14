"""Case 7, the language layer: Sinhala in and out around the English agents.

detect_language decides by script, with no model call. The translator is a model call with
the glossary. numbers_missing is the safety check: a translation may not change a number or a field ID.
"""

import json
import re
from pathlib import Path
from typing import Literal, Protocol

from langchain_core.language_models import BaseChatModel

Language = Literal["en", "si"]
GLOSSARY_FILE = Path(__file__).parent / "glossary.json"
SINHALA = re.compile(r"[඀-෿]")  # the Sinhala block of Unicode
LETTER = re.compile(r"[^\W\d_]")  # any letter, in any script
# What must survive translation: field IDs first (so their parts are not read as words), then numbers.
KEEP = re.compile(r"SL-PADDY-[A-Z-]+|\d+(?:[.,]\d+)?")
SINHALA_SHARE = 0.2  # 20% of the letters in Sinhala script -> Sinhala. Less -> English (the safe default)


def detect_language(text: str) -> Language:
    """Sinhala if at least 20% of the letters are Sinhala script, else English.

    Vowel signs are not letters, so "මගේ" counts 2 letters. Examples:
    "මගේ Minneriya field එකට rain ද?" -> 6 Sinhala of 24 letters (25%) -> "si" (mixed, still Sinhala)
    "Minneriya field rain ok? ද"     -> 1 of 21 (5%) -> "en" (unsure, so English)
    """
    letters = LETTER.findall(text)
    if not letters:
        return "en"
    share = sum(1 for ch in letters if SINHALA.match(ch)) / len(letters)
    return "si" if share >= SINHALA_SHARE else "en"


def numbers_missing(english: str, translated: str) -> list[str]:
    """Numbers and field IDs in the English answer that the translation lost or changed.

    Example: english "20 mm on SL-PADDY-MINNERIYA", translated "... 25 mm ..." -> ["20", "SL-PADDY-MINNERIYA"].
    """
    return [token for token in dict.fromkeys(KEEP.findall(english)) if token not in translated]


def load_glossary(path: Path = GLOSSARY_FILE) -> dict[str, str]:
    """The editable glossary: English term -> Sinhala term."""
    return json.loads(path.read_text(encoding="utf-8"))["terms"]


class Translator(Protocol):
    """Anything that translates. The real one calls a model; tests use a fake."""

    async def translate(self, text: str, source: Language, target: Language) -> str: ...


PROMPT = """Translate the farmer's message from {source} to {target}. Return only the translation.
Rules:
- Copy every number, unit, date and week exactly, in Western digits (20 mm stays 20 mm).
- Copy field IDs such as SL-PADDY-MINNERIYA, and passage ids in [brackets], unchanged.
- Use these farm terms: {glossary}"""

NAMES = {"en": "English", "si": "Sinhala"}


class LlmTranslator:
    """Translates with the chat model and the glossary."""

    def __init__(self, model: BaseChatModel, glossary: dict[str, str] | None = None):
        self.model = model
        self.glossary = glossary if glossary is not None else load_glossary()

    async def translate(self, text: str, source: Language, target: Language) -> str:
        terms = "; ".join(f"{en} = {si}" for en, si in self.glossary.items())
        system = PROMPT.format(source=NAMES[source], target=NAMES[target], glossary=terms)
        reply = await self.model.ainvoke([{"role": "system", "content": system}, {"role": "user", "content": text}])
        return reply.text.strip()