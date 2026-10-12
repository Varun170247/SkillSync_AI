from __future__ import annotations

from pathlib import Path
import re
from typing import Any
import yaml

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TAXONOMY_PATH = ROOT / "config" / "skill_taxonomy.yaml"


class SkillExtractor:
    def __init__(self, taxonomy_path: Path = DEFAULT_TAXONOMY_PATH) -> None:
        self.taxonomy_path = taxonomy_path
        self.version = "1.0.0"
        self.compiled_skills: list[dict[str, Any]] = []
        self._load_taxonomy()

    def _load_taxonomy(self) -> None:
        if self.taxonomy_path.exists():
            with self.taxonomy_path.open("r", encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
                self.version = str(data.get("version", "1.0.0"))
                raw_skills = data.get("skills", [])
        else:
            raw_skills = []

        self.compiled_skills = []
        for item in raw_skills:
            name = item["name"]
            normalized = item["normalized"]
            category = item.get("category", "General")
            patterns = item.get("patterns", [rf"\b{re.escape(name)}\b"])
            compiled_regexes = [re.compile(p, re.IGNORECASE) for p in patterns]

            # Fast keywords for instant rejection
            aliases = item.get("aliases", [name.lower()])
            keywords = [a.lower() for a in aliases]

            self.compiled_skills.append({
                "name": name,
                "normalized": normalized,
                "category": category,
                "regexes": compiled_regexes,
                "keywords": keywords,
            })

    def extract(self, text: str | None) -> list[dict[str, Any]]:
        if not text or not isinstance(text, str):
            return []

        text_lower = text.lower()
        matched_names: set[str] = set()
        results: list[dict[str, Any]] = []

        for skill in self.compiled_skills:
            name = skill["name"]
            if name in matched_names:
                continue

            # Instant rejection if none of the skill keywords are present
            if not any(kw in text_lower for kw in skill["keywords"]):
                continue

            for regex in skill["regexes"]:
                if regex.search(text):
                    matched_names.add(name)
                    results.append({
                        "name": name,
                        "normalized": skill["normalized"],
                        "category": skill["category"],
                        "confidence": 1.0,
                    })
                    break

        return results


_DEFAULT_EXTRACTOR = None


def get_default_extractor() -> SkillExtractor:
    global _DEFAULT_EXTRACTOR
    if _DEFAULT_EXTRACTOR is None:
        _DEFAULT_EXTRACTOR = SkillExtractor()
    return _DEFAULT_EXTRACTOR
