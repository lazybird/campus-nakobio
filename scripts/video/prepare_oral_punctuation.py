#!/usr/bin/env python3
"""
Préparation et rectification de la ponctuation orale avant génération TTS.

Garantit que le texte du cours (Single Source of Truth) est fluide à la lecture
directe : pauses naturelles dans les inventaires/listes, suppression du HTML brut,
des emojis et des majuscules épelées, tout en gardant une synchronisation 100 %
exacte entre le texte affiché et l'audio.

Usage:
    # Aperçu des corrections recommandées (sans modifier le fichier)
    python3 scripts/video/prepare_oral_punctuation.py src/data/a1_cest_quoi_une_graine.json

    # Appliquer les corrections directement dans le JSON source
    python3 scripts/video/prepare_oral_punctuation.py src/data/a1_cest_quoi_une_graine.json --apply

    # Activer en plus une passe chirurgicale LLM (ponctuation uniquement) via OpenRouter
    python3 scripts/video/prepare_oral_punctuation.py src/data/a1_cest_quoi_une_graine.json --llm --apply
"""

import argparse
import difflib
import glob
import json
import os
import re
import sys
from html import unescape
from pathlib import Path
from urllib import request

REPO_ROOT = Path(__file__).resolve().parents[2]

EMOJI_RE = re.compile(
    "["
    "\U0001F300-\U0001F9FF"
    "\U00002600-\U000027BF"
    "\U0001FA00-\U0001FAFF"
    "\u26A0\uFE0F\u2705\u274C"
    "]+",
    flags=re.UNICODE,
)


def load_dotenv() -> None:
    env_file = REPO_ROOT / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


# Substitutions lexicales pour éviter les pièges de prononciation TTS (ex: "resemer")
ORAL_LEXICON_REPLACEMENTS: list[tuple[str, str]] = [
    (r"\bResemer\b", "Semer de nouveau"),
    (r"\bresemer\b", "semer de nouveau"),
    (r"\bResème\b", "Sème de nouveau"),
    (r"\bresème\b", "sème de nouveau"),
    (r"\bResèment\b", "Sèment de nouveau"),
    (r"\bresèment\b", "sèment de nouveau"),
    (r"\bResemez\b", "Semez de nouveau"),
    (r"\bresemez\b", "semez de nouveau"),
]

ORDINALS_FR = {
    1: "Premièrement",
    2: "Deuxièmement",
    3: "Troisièmement",
    4: "Quatrièmement",
}


def convert_short_numbered_lists(lines: list[str]) -> list[str]:
    """Convertit les listes numérotées de moins de 5 éléments (1. 2. 3. 4.) en adverbes ordinaux."""
    num_re = re.compile(r"^(\d+)\.\s+(.*)$")
    result: list[str] = []
    i = 0
    while i < len(lines):
        m = num_re.match(lines[i])
        if m and int(m.group(1)) == 1:
            # Collecte toute la séquence numérotée contiguë
            block = []
            j = i
            expected = 1
            while j < len(lines):
                mj = num_re.match(lines[j])
                if mj and int(mj.group(1)) == expected:
                    block.append((expected, mj.group(2)))
                    expected += 1
                    j += 1
                else:
                    break
            if 2 <= len(block) <= 4:
                for idx_item, (num, rest) in enumerate(block):
                    # Met une minuscule au premier mot sauf s'il s'agit d'un sigle
                    if rest and rest[0].isupper() and not (len(rest) > 1 and rest[1].isupper()):
                        rest = rest[0].lower() + rest[1:]
                    prefix = "Enfin" if len(block) > 2 and idx_item == len(block) - 1 else ORDINALS_FR[num]
                    result.append(f"{prefix}, {rest}")
                i = j
                continue
        result.append(lines[i])
        i += 1
    return result


def fix_ordinal_list_endings(lines: list[str]) -> list[str]:
    """Remplace le dernier ordinal ('Troisièmement,' ou 'Quatrièmement,') par 'Enfin,' dans une liste déjà convertie."""
    ordinal_seq = ["Premièrement", "Deuxièmement", "Troisièmement", "Quatrièmement"]
    result = list(lines)
    i = 0
    while i < len(result):
        if result[i].startswith("Premièrement, "):
            j = i + 1
            expected_idx = 1
            while j < len(result) and expected_idx < len(ordinal_seq):
                if result[j].startswith(f"{ordinal_seq[expected_idx]}, "):
                    expected_idx += 1
                    j += 1
                else:
                    break
            block_len = j - i
            if block_len >= 3:
                last_idx = j - 1
                last_ord = ordinal_seq[block_len - 1]
                result[last_idx] = result[last_idx].replace(f"{last_ord}, ", "Enfin, ", 1)
            i = j
            continue
        i += 1
    return result


def deterministic_oral_cleanup(text: str) -> str:
    """Nettoyage déterministe : HTML -> texte propre, pauses de listes, emojis, majuscules, lexique oral."""
    s = text

    # 1. Convertir les balises HTML de structure en sauts de ligne propres
    s = re.sub(r"<li[^>]*>\s*", "- ", s, flags=re.IGNORECASE)
    s = re.sub(r"</(p|li|div|h[1-6])\s*>", "\n", s, flags=re.IGNORECASE)
    s = re.sub(r"<br\s*/?>", "\n", s, flags=re.IGNORECASE)
    s = re.sub(r"<[^>]+>", "", s)
    s = unescape(s)

    # 2. Convertir les keycap emojis (1⃣, 2⃣...) en numérotation standard puis supprimer les emojis
    s = re.sub(r"(\d)\uFE0F?\u20E3", r"\1.", s)
    s = EMOJI_RE.sub("", s)
    s = s.replace("\u20E3", "")

    # 3. Corriger les mots tout en MAJUSCULES (>= 4 lettres, hors sigles connus)
    KNOWN_ACRONYMS = {"NPK", "FAO", "ONG", "ADN", "GPS", "PDF"}

    def _lower_caps(m: re.Match) -> str:
        w = m.group(0)
        return w if w in KNOWN_ACRONYMS else w.lower()

    s = re.sub(r"\b[A-ZÉÈÊËÀÂÄÔÖÙÛÜÇ]{4,}\b", _lower_caps, s)

    # 4. Substitutions lexicales (ex: "resemer" -> "semer de nouveau")
    for pattern, repl in ORAL_LEXICON_REPLACEMENTS:
        s = re.sub(pattern, repl, s)

    # 5. Assurer une ponctuation de pause en fin de chaque ligne d'inventaire / paragraphe
    cleaned_lines = []
    for raw_line in s.splitlines():
        line = re.sub(r"[ \t]+", " ", raw_line).strip()
        if not line:
            continue
        line = re.sub(r"\s+([.,;!?])", r"\1", line)
        # Remplacer les points d'exclamation par des points simples (évite l'excès d'enthousiasme en TTS)
        line = re.sub(r"!+", ".", line)
        if not re.search(r"[.!?:;…»\"]$", line):
            line += "."
        cleaned_lines.append(line)

    # 6. Convertir les listes numérotées courtes (< 5 éléments) en "Premièrement, Deuxièmement..., Enfin,"
    cleaned_lines = convert_short_numbered_lists(cleaned_lines)
    cleaned_lines = fix_ordinal_list_endings(cleaned_lines)

    return "\n".join(cleaned_lines)


def llm_punctuation_polish(text: str) -> str:
    """Passe chirurgicale via OpenRouter : ajuste UNIQUEMENT la ponctuation pour la fluidité orale."""
    api_key = os.environ.get("OPENROUTER_API_KEY")
    if not api_key:
        sys.exit("Erreur : OPENROUTER_API_KEY manquante pour --llm.")

    model = os.environ.get("OPENROUTER_PUNCT_MODEL", "openai/gpt-4o-mini")
    prompt = (
        "Tu es un ingénieur du son et correcteur éditorial français. "
        "Ta mission : améliorer UNIQUEMENT la ponctuation du texte ci-dessous pour qu'il soit "
        "parfaitement fluide, naturel et bien rythmé lorsqu'il est lu à voix haute par une voix off.\n"
        "RÈGLES STRICTES :\n"
        "- Ne change PAS le sens, ne réécris PAS les phrases, ne supprime AUCUNE information.\n"
        "- Ajoute des virgules ou des points pour créer des respirations naturelles, surtout dans les listes/inventaires.\n"
        "- Conserve les sauts de ligne et le formatage **gras** existant.\n"
        "- Réponds UNIQUEMENT avec le texte corrigé, sans commentaire.\n\n"
        f"TEXTE :\n{text}"
    )

    payload = json.dumps(
        {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.1,
        }
    ).encode("utf-8")

    req = request.Request(
        "https://openrouter.ai/api/v1/chat/completions",
        data=payload,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://nako.bio",
            "X-Title": "Campus Nakobio Punctuation Polish",
        },
        method="POST",
    )
    with request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read())
    return data["choices"][0]["message"]["content"].strip()


def process_lesson(path: Path, use_llm: bool, apply: bool) -> None:
    with open(path, encoding="utf-8") as f:
        lesson = json.load(f)

    changes = 0
    for page in lesson.get("pages", []):
        pnum = page.get("page_number", "?")
        old_title = page.get("title", "")
        new_title = old_title
        for pattern, repl in ORAL_LEXICON_REPLACEMENTS:
            new_title = re.sub(pattern, repl, new_title)
        if new_title != old_title:
            changes += 1
            print(f"\n--- Page {pnum} (Titre) : « {old_title} » -> « {new_title} » ---")
            if apply:
                page["title"] = new_title

        old_text = page.get("text", "")
        new_text = deterministic_oral_cleanup(old_text)
        if use_llm:
            new_text = llm_punctuation_polish(new_text)

        if new_text != old_text:
            changes += 1
            print(f"\n--- Page {pnum} : {page.get('title', '')} ---")
            diff = difflib.unified_diff(
                old_text.splitlines(),
                new_text.splitlines(),
                fromfile="avant",
                tofile="après",
                lineterm="",
            )
            for line in diff:
                print(line)
            if apply:
                page["text"] = new_text

    if changes == 0:
        print(f"✅ {path.name} : ponctuation déjà optimale.")
        return

    if apply:
        path.write_text(json.dumps(lesson, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"\n✅ {changes} page(s) mise(s) à jour dans {path}")
    else:
        print(f"\nℹ️  {changes} page(s) à ajuster. Relancez avec --apply pour enregistrer.")


def main():
    load_dotenv()
    parser = argparse.ArgumentParser(description="Préparation de la ponctuation orale Nakôbio")
    parser.add_argument("lesson", nargs="?", help="Chemin vers le JSON du cours")
    parser.add_argument("--all", action="store_true", help="Traiter tous les cours FR de src/data/")
    parser.add_argument("--llm", action="store_true", help="Activer la passe chirurgicale LLM (OpenRouter)")
    parser.add_argument("--apply", action="store_true", help="Enregistrer les modifications dans le JSON")
    args = parser.parse_args()

    if args.all:
        paths = [
            Path(p)
            for p in sorted(glob.glob(str(REPO_ROOT / "src/data/*.json")))
            if len(Path(p).suffixes) == 1
            and Path(p).name not in ("catalog.json", "course_videos.json")
        ]
        for path in paths:
            process_lesson(path, use_llm=args.llm, apply=args.apply)
    elif args.lesson:
        process_lesson(Path(args.lesson), use_llm=args.llm, apply=args.apply)
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
