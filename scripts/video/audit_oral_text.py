#!/usr/bin/env python3
"""
Audit de lisibilité orale pour les cours du Campus Nakôbio.
Détecte les éléments qui posent problème en lecture directe (TTS) afin de
corriger directement le JSON source du cours (Single Source of Truth).

Usage:
    python3 scripts/video/audit_oral_text.py src/data/a1_cest_quoi_une_graine.json
    python3 scripts/video/audit_oral_text.py --all
"""

import argparse
import glob
import json
import re
import sys
from html import unescape
from pathlib import Path

EMOJI_RE = re.compile(
    "["
    "\U0001F300-\U0001F9FF"
    "\U00002600-\U000027BF"
    "\U0001FA00-\U0001FAFF"
    "\u26A0\uFE0F\u2705\u274C"
    "]+",
    flags=re.UNICODE,
)

ABBREV_RE = re.compile(
    r"\b(ex\.|etc\.|env\.|min\.|max\.|nb\.|cf\.|cm|mm|km|kg|ml|cl|dl|°C|m²|m2|%)\b",
    flags=re.IGNORECASE,
)

HTML_TAG_RE = re.compile(r"<[^>]+>")


def strip_markup_for_speech(text: str) -> str:
    """Nettoie uniquement le balisage technique (HTML, Markdown, emojis) sans altérer les mots."""
    # Remplace les fins de blocs HTML par des retours à la ligne
    s = re.sub(r"</(p|li|div|h[1-6]|br)\s*>", "\n", text, flags=re.IGNORECASE)
    s = re.sub(r"<br\s*/?>", "\n", s, flags=re.IGNORECASE)
    s = HTML_TAG_RE.sub("", s)
    s = unescape(s)
    # Supprime le gras/italique Markdown
    s = re.sub(r"\*\*(.+?)\*\*", r"\1", s)
    s = re.sub(r"\*(.+?)\*", r"\1", s)
    # Supprime les puces en début de ligne
    s = re.sub(r"(?m)^\s*[-•]\s+", "", s)
    # Supprime les emojis
    s = EMOJI_RE.sub("", s)
    # Nettoie les espaces multiples
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r"\n{2,}", "\n", s)
    return s.strip()


def audit_lesson(path: Path) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        data = json.load(f)

    if not isinstance(data, dict) or "pages" not in data:
        return []

    issues = []
    for page in data["pages"]:
        pnum = page.get("page_number", "?")
        title = page.get("title", "")
        raw_text = page.get("text", "")
        page_issues = []

        if EMOJI_RE.search(title) or EMOJI_RE.search(raw_text):
            found = set(EMOJI_RE.findall(title + " " + raw_text))
            page_issues.append(f"Emojis détectés (seront ignorés à l'oral) : {' '.join(found)}")

        if HTML_TAG_RE.search(raw_text):
            page_issues.append("Contient du HTML brut (<p>, <ul>, <div>...) — vérifiez la fluidité des phrases")

        abbrevs = set(ABBREV_RE.findall(raw_text))
        if abbrevs:
            page_issues.append(f"Abréviations/symboles : {', '.join(sorted(abbrevs))}")

        if re.search(r"\b[A-ZÉÈÊËÀÂÄÔÖÙÛÜÇ]{4,}\b", raw_text):
            caps = set(re.findall(r"\b[A-ZÉÈÊËÀÂÄÔÖÙÛÜÇ]{4,}\b", raw_text))
            page_issues.append(f"Mots en MAJUSCULES (peuvent être épelés par le TTS) : {', '.join(sorted(caps))}")

        if "/" in raw_text and not re.search(r"https?://", raw_text):
            page_issues.append("Contient des barres obliques '/' (ex: '8/10' ou 'et/ou') — préférer 'sur' ou 'ou'")

        clean_text = strip_markup_for_speech(raw_text)
        word_count = len(clean_text.split())
        if word_count > 120:
            page_issues.append(f"Page longue ({word_count} mots ≈ {word_count / 145 * 60:.0f}s) — envisager de scinder")

        if page_issues:
            issues.append(
                {
                    "page": pnum,
                    "title": title,
                    "words": word_count,
                    "issues": page_issues,
                    "speech_preview": clean_text,
                }
            )

    return issues


def main():
    parser = argparse.ArgumentParser(description="Audit oral des cours Nakôbio")
    parser.add_argument("files", nargs="*", help="Fichiers JSON de cours à auditer")
    parser.add_argument("--all", action="store_true", help="Auditer tous les cours FR de src/data/")
    args = parser.parse_args()

    if args.all:
        paths = [
            Path(p)
            for p in sorted(glob.glob("src/data/*.json"))
            if not any(p.endswith(ext) for ext in (".en.json", ".bm.json", ".bm-nko.json"))
            and Path(p).name not in ("catalog.json", "course_videos.json")
        ]
    elif args.files:
        paths = [Path(p) for p in args.files]
    else:
        parser.print_help()
        sys.exit(1)

    total_issues = 0
    for path in paths:
        issues = audit_lesson(path)
        if not issues:
            print(f"✅ {path.name} : aucun problème détecté")
            continue

        print(f"\n{'=' * 72}")
        print(f"📄 {path.name} ({len(issues)} page(s) à vérifier)")
        print(f"{'=' * 72}")
        for item in issues:
            total_issues += len(item["issues"])
            print(f"\n  Page {item['page']} — « {item['title']} » ({item['words']} mots)")
            for msg in item["issues"]:
                print(f"    • {msg}")

    print(f"\nRésumé : {total_issues} point(s) d'attention sur {len(paths)} cours.")


if __name__ == "__main__":
    main()
