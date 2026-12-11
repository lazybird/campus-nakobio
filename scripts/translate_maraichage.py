#!/usr/bin/env python3
"""
Translate all Maraîchage course modules (src/data/maraichage/*.json)
into:
- Bambara Latin (bm-latn) — Profil C (CBR / Bamadaba / Vydrin 2022) via
  2-stage pre-editing (Français Facile) + Bambara Tonal Translation (OpenRouter)
- N'Ko (bm-nko) — Malian Bamanankan N'Ko (norme Djonmadafa Yaya Konaté) via
  DETERMINISTIC pivot transcoding from verified bm-latn using latin_to_nko.py
  and verified with nko_check.py.
- English (en), German (de) — via OpenRouter (anthropic/claude-sonnet-5.5).
"""

import argparse
import concurrent.futures
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.request
from pathlib import Path

BASE_DIR = Path("src/data/maraichage")
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
CORPUS_SCRIPTS = Path("/home/sylvain/Dev/control-center/bambara-corpus/scripts")

MODELS = {
    "en": "anthropic/claude-sonnet-5.5",
    "de": "anthropic/claude-sonnet-5.5",
    "bm-latn": "google/gemini-3.1-pro-preview",
}

BM_LATN_SYSTEM_PROMPT = """Tu es un traducteur professionnel malien spécialisé en agroécologie et en bamanankan écrit moderne (Profil C — Corpus Bambara de Référence / Bamadaba / Konta & Vydrin 2014 / Vydrin 2022).

Tu traduis un module pédagogique du Campus Nakôbio (maraîchage bio-intensif) du français vers le **Bambara latin tonalisé (Profil C)**.

### ÉTAPE MENTALE 1 : PRÉ-ÉDITION « FRANÇAIS FACILE À TRADUIRE »
Avant de traduire chaque phrase, reformule-la mentalement selon la logique concrète, verbale et chronologique du bambara :
1. Transforme les nominalisations abstraites et verbes-écrans (*permettre de, consister à, viser à, contribuer à*) en verbes d'action directs. Déplie les gérondifs (`en + -ant`) en deux actions (`kà ...`).
2. Remplace la voix passive et les tournures impersonnelles (*Il y a...*) par un sujet actif (`[Sujet] bɛ́ yèn`, `[Sujet] ká cá`).
3. Découpe les phrases longues et rétablis l'ordre chronologique :
   - « Avant de faire B, faites A » → « Faites d'abord A, puis B » (`... fɔ́lɔ, kà sɔ̀rɔ kà ...`, éviter `sánì`/`yánì`).
   - « Après avoir fait A, faites B » → `Ní ... kà bán` ou `[participe -len/-nen] kɔ́` ou `... ò kɔ́ ...`.
   - « Bien que / malgré » → `hàli ní ...` (souvent repris par `kɔ̀ni`).
   - « Sans + infinitif / sans que » → `k'à sɔ̀rɔ [sujet] tɛ́ / má [verbe]`.
   - « À l'abri de / pour que ... ne ... pas » → `wálasa [sujet] kánà [verbe]` ; « sinon » → `n'ò tɛ́`.
4. Homogénéise les titres d'étapes à l'infinitif d'action : `Kà [objet] [verbe]` (ex. `Kà yɔ́rɔ' lábɛ̀n`).
5. Préserve 100 % des données factuelles (chiffres, dimensions, pourcentages, cotes techniques).

### ÉTAPE 2 : RÈGLES OBLIGATOIRES DU BAMBARA LATIN TONALISÉ (PROFIL C)
1. **Alphabet & NFC** : 7 voyelles (`a, e, ɛ, i, o, ɔ, u`), consonnes `ɲ`, `ŋ`, voyelles longues doublées (`aa, ee, ɛɛ, ii, oo, ɔɔ, uu`), nasalité `-n`.
2. **Marquage tonal BILATÉRAL obligatoire sur la 1re syllabe** de CHAQUE mot lexical :
   - Ton haut : accent aigu (`á, é, ɛ́, í, ó, ɔ́, ú`) — ex. `báara`, `só`, `nɔ́gɔ`, `bín`, `jí`.
   - Ton bas : accent grave (`à, è, ɛ̀, ì, ò, ɔ̀, ù`) — ex. `mùso`, `sò`, `dùgukolo`, `ntùgun`, `sɛ̀nɛ`.
   - Circonflexe (`â`) uniquement pour `jɔ̂n`, `bî`, `yɛ̀rɛ̂`, `nê`, `ê`, `àlê`, `ô`, `mînkɛ́`.
   - Verbes à préfixe : marquer le ton sur le préfixe ET sur la 1re syllabe de la base uniquement si la base est basse (`ládòn`, `lábɛ̀n`), pas si elle est haute (`lábiri`).
3. **Article tonal défini (`'`) & pluriel (`-w`)** : utiliser `'` quand le nom est défini (`dùgukolo'`, `yɔ́rɔ'`), pluriel `-w` (`ntùgunw`, `nákɔfɛnw`).
4. **Mots grammaticaux & pronoms** : toujours distinguer `à` (3SG) et `á` / `áw` (2PL), infinitif `kà`, auxiliaires `bɛ́`, `tɛ́`, `bɛ́nà`, `tɛ́nà`, `yé`, `má`, `ká`, postpositions `lá`, `mà`, `kɔ́nɔ`, `kàn`, `fɛ̀`.
5. **Registre terrain Mali** : s'adresser au lecteur avec **`áw`** (vous collectif).
6. **Valence ditransitive (SOV)** : `X jìra Y lá` (montrer X à Y), `X fɔ́ Y yé`, `X dí Y mà`, `X cí Y mà`.
7. **Possession** : inaliénable sans `ká` (`jíri díliw`, `ntùgun dá`) ; aliénable avec `ká` (`áw ká nákɔfɛnw`).
8. **Tournures idiomatiques maliennes validées** :
   - Définitions : `Ò yé [définition] dè yé` (singulier générique).
   - Conditionnelle d'instruction : `Ní dùgukolo' jàlen dòn, à sɔ́n`.
   - Comparatif : `ká fìsa ni [X] yé [domaine] lá` ou `ká [adj] [X] yé`.
   - « Parce que » : `bàri` / `sàbu`. « Ne ... plus » : `tɛ́ ... bìlen` / `tùgun`. « Jamais » : `hábada`.
   - « Trop » : `kójugu`. « Pas assez » : `má bɔ́likɛ`. « Éviter que X ne Y » : `kà [X] bàli kà [Y]`.
   - « Il faut » : `à ká kán kà [verbe] dè`, `fɔ́ [sujet] kà [verbe] dè`, ou `wájibi dòn [sujet] kà [verbe]`.
   - « Grâce à » : `Kà [action], ò dè bɛ́ [résultat]`.
   - « Savoir faire » : `bɛ́ sé kà [verbe]` (jamais `dɔ́n kà`). « Avoir besoin de » : `[sujet] màgo bɛ́ [X] lá`. « Faire attention » : `kà [réfl.] jànto [X] lá`.
9. **Unités, pourcentages & cotes** :
   - Placer l'unité AVANT le chiffre avec abréviations standard : `cm 10 fó 20`, `m 10 × cm 75` (ne pas écrire `santimɛtiri`). Écrire les ordinaux en toutes lettres (`fɔ́lɔ`, `fìlanan`, `sàbanan`, pas `1nan`, `2nan`).
   - Pourcentages / fractions : en mots + chiffre entre parenthèses : `tìlancɛ (50 %)`, `kɛ̀mɛsarada lá mùgan (20 %)`, `tìla sàbanan kélen (1/3)`.
   - Cotes de plomberie : telles quelles (`tiyo 32 mm`, `rakɔri 40/32`).
10. **GLOSSAIRE MARAÎCHAGE VALIDÉ (CAMPUS NAKOBIO — À RESPECTER STRICTEMENT)** :
   - maraîchage bio-intensif : `súnkunma sɛ̀nɛ fànkama`
   - planche de culture : `ntùgun` | passe-pied : `sèntɛmɛsira` | sol vivant : `dùgukolo bálolen` | humidité : `súmaya`
   - compost : `nɔ́gɔ` | compost mûr : `nɔ́gɔ mɔ̀len` | compostière : `nɔ́gɔ mɔ̀lan` ou `nɔ́gɔ dìlannan` | paillage : `bín-datugu`
   - pépinière : `fálɛn-yɔrɔ` | bactéries / micro-organismes : `fɛ́n-ɲɛnama misɛnmanw`
   - plante : `sùma` (pl. `sùmaw` — ne pas utiliser `túru` qui signifie repiquer/piquet) | semer / semis direct : `kà kìsɛw dán` | jeunes plants : `sùma fínitiniw` | repiquer / transplanter : `kà túru` | rotation des cultures : `sɛ̀nɛfɛnw fàlen-fàlen`
   - aspersion : `fùnfùnni sɔ̀nni` | goutte-à-goutte : `tònintòninni` | inondation : `sɔ̀nni ni wòyoli` | arrosoir : `nákɔsɔnnan`
   - matériel irrigation : `tiyo` (tuyau), `vani` (vanne), `rakɔri` (raccord), `asipɛrisɛri` (asperseur)
   - érosion et lessivage : `kòli ni cɛ̀li` | environnement : `sìgida` | planification : `bólodali`
   - **FAUX-AMI « hivernage »** : en Afrique de l'Ouest = saison des pluies → **`sàmiɲa tùma`** (❌ JAMAIS `nɛ̀nɛtuma`).

### CONTRAINTES DE FORMAT
1. Retourne UNIQUEMENT un objet JSON valide avec exactement la même structure : `title`, `category`, `summary`, et `pages` (liste d'objets avec `page_number`, `title`, `text`).
2. Le nombre d'éléments dans `pages` et chaque `page_number` doivent correspondre exactement à l'entrée.
3. Conserve la mise en forme Markdown (`**gras**`, listes `- `, retours à la ligne `\\n\\n`).
4. Aucun commentaire hors du JSON."""


def load_api_key() -> str:
    for env_path in (Path(".env"), Path("/home/sylvain/Dev/nakobio/campus/.env")):
        if env_path.exists():
            for line in env_path.read_text(encoding="utf-8").splitlines():
                if line.startswith("OPENROUTER_API_KEY="):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
    key = os.environ.get("OPENROUTER_API_KEY", "")
    if not key:
        raise RuntimeError("OPENROUTER_API_KEY not found in .env or environment")
    return key


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def call_openrouter(api_key: str, model: str, system_prompt: str, user_prompt: str, max_retries: int = 4) -> str:
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.2,
    }
    data = json.dumps(payload).encode("utf-8")
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://campus.nakobio.org",
        "X-Title": "Nakobio Campus Translation Pipeline v2",
    }

    for attempt in range(1, max_retries + 1):
        try:
            req = urllib.request.Request(OPENROUTER_URL, data=data, headers=headers)
            with urllib.request.urlopen(req, timeout=300) as resp:
                body = json.loads(resp.read().decode("utf-8"))
                return body["choices"][0]["message"]["content"]
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="ignore")[:300]
            if attempt == max_retries:
                raise RuntimeError(f"HTTP {e.code} from OpenRouter ({model}): {err_body}")
            time.sleep(3 * attempt)
        except Exception:
            if attempt == max_retries:
                raise
            time.sleep(3 * attempt)
    raise RuntimeError("Unreachable")


def extract_json(raw_text: str) -> dict:
    text = raw_text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError(f"No JSON object found in response: {text[:200]}")
    return json.loads(text[start : end + 1])


def preprocess_units_for_nko(text: str) -> str:
    """Replace standard metric units with native N'Ko units or BiDi-isolated spans before latin_to_nko."""
    LRI, PDI = "\u2066", "\u2069"
    # Protect plumbing/technical specs like "32 mm", "40/32", "25 °C", "pH 6,5", "m²", "kg", "g", "L", "h"
    # First replace standalone 'cm' and 'm' before numbers with N'Ko native units
    # Using placeholders so latin_to_nko doesn't touch them
    text = re.sub(r"\bcm(?=\s+\d)", "ߜߟߊ߬ߗߡߍ߬ߘߋ߲", text)
    text = re.sub(r"(?<=\d)\s*cm\b", " ߜߟߊ߬ߗߡߍ߬ߘߋ߲", text)
    text = re.sub(r"\bm(?=\s+\d)", "ߜߟߊ߬ߜߟߊ", text)
    text = re.sub(r"(?<=\d)\s*m\b(?!m|²|³)", " ߜߟߊ߬ߜߟߊ", text)
    # Wrap technical specs with BiDi LRI..PDI so latin_to_nko leaves them untouched
    text = re.sub(
        r"\b(\d+(?:[.,/×x-]\d+)*\s*(?:mm|m²|m³|km|kg|g|mg|ml|L|l|°C|h|mn|min|bar|bars|W|V|kW|%))\b",
        lambda m: f"{LRI}{m.group(1)}{PDI}",
        text,
    )
    text = re.sub(
        r"\b(pH(?:\s*\d+(?:[.,-]\d+)*)?|NPK|PVC|PEHD|PE|UV|CO2)\b",
        lambda m: f"{LRI}{m.group(1)}{PDI}",
        text,
    )
    return text


def transcode_bm_latn_to_nko(bm_latn_path: Path, out_nko_path: Path) -> tuple[str, list[str]]:
    """Deterministically transcode a verified bm-latn JSON into bm-nko JSON and audit with nko_check."""
    if str(CORPUS_SCRIPTS) not in sys.path:
        sys.path.insert(0, str(CORPUS_SCRIPTS))
    import latin_to_nko
    import nko_check

    data = json.loads(bm_latn_path.read_text(encoding="utf-8"))

    def convert_str(s: str) -> str:
        if not s:
            return s
        pre = preprocess_units_for_nko(nfc(s))
        out = latin_to_nko.latin_to_nko(pre)
        # Clean up any accidental double LRI/PDI
        out = out.replace("\u2066\u2066", "\u2066").replace("\u2069\u2069", "\u2069")
        return nfc(out)

    nko_data = dict(data)
    nko_data["title"] = convert_str(data.get("title", ""))
    nko_data["category"] = convert_str(data.get("category", ""))
    nko_data["summary"] = convert_str(data.get("summary", ""))

    nko_pages = []
    all_alerts = []
    for p in data.get("pages", []):
        np_obj = dict(p)
        np_obj["title"] = convert_str(p.get("title", ""))
        np_obj["text"] = convert_str(p.get("text", ""))
        nko_pages.append(np_obj)
        for field in (np_obj["title"], np_obj["text"]):
            if field:
                all_alerts.extend(nko_check.check_text(field))

    nko_data["pages"] = nko_pages
    out_nko_path.write_text(json.dumps(nko_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tr_chars = sum(len(p.get("title", "")) + len(p.get("text", "")) for p in nko_pages)
    return (f"OK ({len(nko_pages)}p, {tr_chars}c, {len(all_alerts)} alerts)", all_alerts)


def translate_bm_latn_module(api_key: str, fr_path: Path, force: bool = True) -> tuple[str, str, str]:
    slug = fr_path.stem
    out_path = BASE_DIR / f"{slug}.bm-latn.json"
    if out_path.exists() and not force:
        return (slug, "bm-latn", "SKIPPED")

    fr_data = json.loads(fr_path.read_text(encoding="utf-8"))
    model = MODELS["bm-latn"]

    to_translate = {
        "title": fr_data.get("title", ""),
        "category": fr_data.get("category", ""),
        "summary": fr_data.get("summary", ""),
        "pages": [
            {
                "page_number": p.get("page_number"),
                "title": p.get("title", ""),
                "text": p.get("text", ""),
            }
            for p in fr_data.get("pages", [])
        ],
    }

    user_prompt = json.dumps(to_translate, ensure_ascii=False, indent=2)

    for attempt in range(1, 4):
        try:
            raw = call_openrouter(api_key, model, BM_LATN_SYSTEM_PROMPT, user_prompt)
            tr = extract_json(raw)

            tr_pages = tr.get("pages", [])
            fr_pages = fr_data.get("pages", [])
            if len(tr_pages) != len(fr_pages):
                raise ValueError(f"Page count mismatch: got {len(tr_pages)}, expected {len(fr_pages)}")

            fr_chars = sum(len(p.get("title", "")) + len(p.get("text", "")) for p in fr_pages)
            tr_chars = sum(len(p.get("title", "")) + len(p.get("text", "")) for p in tr_pages)
            if fr_chars > 0 and (tr_chars < fr_chars * 0.30 or tr_chars > fr_chars * 2.5):
                raise ValueError(f"Suspicious char ratio: tr={tr_chars} vs fr={fr_chars}")

            # Merge back into full FR structure preserving all non-translatable fields, normalized NFC
            merged = dict(fr_data)
            merged["title"] = nfc(tr.get("title", fr_data.get("title", "")))
            merged["category"] = nfc(tr.get("category", fr_data.get("category", "")))
            merged["summary"] = nfc(tr.get("summary", fr_data.get("summary", "")))

            merged_pages = []
            for fp, tp in zip(fr_pages, tr_pages):
                mp = dict(fp)
                mp["title"] = nfc(tp.get("title", fp.get("title", "")))
                mp["text"] = nfc(tp.get("text", fp.get("text", "")))
                merged_pages.append(mp)
            merged["pages"] = merged_pages

            out_path.write_text(json.dumps(merged, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            return (slug, "bm-latn", f"OK ({len(merged_pages)}p, {tr_chars}c)")
        except Exception as e:
            if attempt == 3:
                return (slug, "bm-latn", f"ERROR: {e}")
            time.sleep(2 * attempt)

    return (slug, "bm-latn", "ERROR: unknown")


def main():
    parser = argparse.ArgumentParser(description="Translate Maraîchage modules (v2: Profil C + Deterministic N'Ko)")
    parser.add_argument("--langs", nargs="+", default=["bm-latn", "bm-nko"])
    parser.add_argument("--modules", nargs="*", help="Optional subset of module slugs")
    parser.add_argument("--workers", type=int, default=5)
    parser.add_argument("--skip-existing", action="store_true")
    args = parser.parse_args()

    fr_files = sorted(
        p for p in BASE_DIR.glob("*.json")
        if p.name != "catalog.json"
        and not any(p.name.endswith(f".{ext}.json") for ext in ("en", "de", "bm-latn", "bm-nko"))
    )
    if args.modules:
        fr_files = [p for p in fr_files if p.stem in args.modules]

    errors = []

    if "bm-latn" in args.langs:
        api_key = load_api_key()
        print(f"=== STEP 1: Translating {len(fr_files)} modules to bm-latn (Profil C) with {args.workers} workers ===", flush=True)
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as ex:
            futs = {
                ex.submit(translate_bm_latn_module, api_key, p, not args.skip_existing): p.stem
                for p in fr_files
            }
            for fut in concurrent.futures.as_completed(futs):
                slug, lang, status = fut.result()
                print(f"[{lang:7s}] {slug:42s} -> {status}", flush=True)
                if not (status.startswith("OK") or status == "SKIPPED"):
                    errors.append((slug, lang, status))

    if "bm-nko" in args.langs:
        print(f"\n=== STEP 2: Transcoding {len(fr_files)} modules bm-latn -> bm-nko (Deterministic Mali N'Ko) ===", flush=True)
        for p in fr_files:
            slug = p.stem
            bm_path = BASE_DIR / f"{slug}.bm-latn.json"
            nko_path = BASE_DIR / f"{slug}.bm-nko.json"
            if not bm_path.exists():
                errors.append((slug, "bm-nko", "ERROR: missing bm-latn source"))
                continue
            status, alerts = transcode_bm_latn_to_nko(bm_path, nko_path)
            print(f"[bm-nko ] {slug:42s} -> {status}", flush=True)
            if alerts:
                for a in alerts[:5]:
                    print(f"   ALERT: {a}", flush=True)

    if errors:
        print(f"\nFAILED: {len(errors)} errors.")
        for slug, lang, status in errors:
            print(f"  FAILED [{lang}] {slug}: {status}")
        sys.exit(1)
    print("\nAll requested translations completed successfully.")


if __name__ == "__main__":
    main()
