#!/usr/bin/env python3
"""
Audit visuel automatisé de toutes les illustrations du Campus Nakôbio
(Maraîchage + Semences) via OpenRouter (google/gemini-2.5-flash).

Vérifie :
1. Personnages / mains : représentation ouest-africaine (peau brun clair à brun chaud)
2. Planches de culture : pleine terre vivante paillée (zéro coffrage/planche en bois/briques)
3. Compostières : cohérence grillage (obligatoire dans les modules compost 303 / 303a) vs bois
4. Zéro texte résiduel dans l'illustration

Produit :
- .dev/audit_illustrations.json (manifeste structuré + checkpoint incrémental)
- .dev/audit_illustrations.html (galerie interactive filtrable)
"""

import base64
import concurrent.futures
import html
import io
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from PIL import Image

ROOT = Path("/home/sylvain/Dev/nakobio/campus")
IMAGES_DIR = ROOT / "public/assets/images"
OUT_JSON = ROOT / ".dev/audit_illustrations.json"
OUT_HTML = ROOT / ".dev/audit_illustrations.html"

MODEL = "google/gemini-2.5-flash"
MAX_WORKERS = 15
ENDPOINT = "https://openrouter.ai/api/v1/chat/completions"

EXCLUDED_DIRS = {"maraichage", "photos", "brand"}
EXCLUDED_FILES = {"placeholder.jpg", "style_reference.jpg"}
COMPOST_MODULES = {"303_realiser_un_compost", "303a_construction_de_la_compostiere"}


def load_api_key() -> str:
    key = os.environ.get("OPENROUTER_API_KEY")
    if key:
        return key.strip()
    env_file = ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line.startswith("OPENROUTER_API_KEY="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise RuntimeError("OPENROUTER_API_KEY introuvable dans l'environnement ou .env")


def collect_images() -> list[dict]:
    items = []
    # 1. Maraîchage
    maraichage_dir = IMAGES_DIR / "maraichage"
    if maraichage_dir.exists():
        for mod_dir in sorted(maraichage_dir.iterdir()):
            if not mod_dir.is_dir():
                continue
            for img in sorted(mod_dir.iterdir()):
                if img.is_file() and img.suffix.lower() in {".jpg", ".jpeg", ".png"} and img.name not in EXCLUDED_FILES:
                    rel = img.relative_to(ROOT).as_posix()
                    items.append({
                        "id": rel,
                        "cursus": "maraichage",
                        "module": mod_dir.name,
                        "filename": img.name,
                        "path": str(img),
                        "rel_path": rel,
                    })

    # 2. Semences
    for mod_dir in sorted(IMAGES_DIR.iterdir()):
        if not mod_dir.is_dir() or mod_dir.name in EXCLUDED_DIRS:
            continue
        for img in sorted(mod_dir.iterdir()):
            if img.is_file() and img.suffix.lower() in {".jpg", ".jpeg", ".png"} and img.name not in EXCLUDED_FILES:
                rel = img.relative_to(ROOT).as_posix()
                items.append({
                    "id": rel,
                    "cursus": "semences",
                    "module": mod_dir.name,
                    "filename": img.name,
                    "path": str(img),
                    "rel_path": rel,
                })
    return items


def encode_image_resized(path: str, max_width: int = 640) -> str:
    with Image.open(path) as im:
        im = im.convert("RGB")
        if im.width > max_width:
            ratio = max_width / float(im.width)
            im = im.resize((max_width, int(im.height * ratio)), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, format="JPEG", quality=75, optimize=True)
        return base64.b64encode(buf.getvalue()).decode("ascii")


def build_prompt(cursus: str, module: str) -> str:
    is_compost_mod = module in COMPOST_MODULES
    compost_rule = (
        "IMPORTANT : Cette image appartient à un module dédié au COMPOST (303 / 303a). "
        "Notre méthode Nakôbio utilise une COMPOSTIÈRE EN GRILLAGE (cylindre ou enclos en grillage métallique maintenu par des piquets). "
        "Si une compostière est dessinée en BOIS (planches/palettes/caisson en bois) au lieu de grillage, signale compost_issue=true."
        if is_compost_mod
        else "Si une compostière apparaît, indique son type (grillage, bois, tas_libre, autre). Ne signale compost_issue=true que si c'est incohérent ou un caisson en bois manifestement hors-contexte ouest-africain."
    )

    return f"""Tu es un auditeur qualité pour les illustrations pédagogiques aquarelle du Campus Nakôbio (agroécologie en Afrique de l'Ouest).
Contexte de l'image : cursus="{cursus}", module="{module}".

Analyse attentivement cette illustration selon 4 critères stricts et réponds UNIQUEMENT en JSON valide :

1. PERSONNAGES / MAINS (skin_issue) :
   - Y a-t-il des personnes, visages, agriculteurs ou mains visibles ?
   - Si oui, doivent être d'authentiques personnes ouest-africaines (peau brun clair à brun chaud, traits africains naturels).
   - Signale skin_issue=true si les personnages ou mains ont la peau clairement blanche/européenne/rose pâle ou des traits manifestement européens.

2. PLANCHES DE CULTURE (wood_bed_issue) :
   - En maraîchage Nakôbio, une planche de culture est TOUJOURS en pleine terre vivante paillée directement au sol, séparée par de simples passe-pieds en terre.
   - Signale wood_bed_issue=true si tu vois des planches de culture entourées de coffrages en bois, bordures en bois, caissons surélevés en bois ou murets de briques.
   - Ne confonds pas avec une table de pépinière, des caisses de récolte, des outils ou des piquets.

3. COMPOSTIÈRE (compost_issue) :
   - {compost_rule}

4. TEXTE RÉSIDUEL (has_text_issue) :
   - L'image ne doit contenir aucun MOT, PHRASE, TITRE ou ÉTIQUETTE TEXTUELLE lisible (cours multilingues).
   - IMPORTANT : NE signale PAS has_text_issue=true pour les symboles pédagogiques universels et éléments graphiques communs : coches vertes (✓), croix rouges (✗), flèches, icônes météo (soleil, nuage), cadran d'horloge, grille de calendrier sans mots lisibles, ou traits/gribouillis illisibles. Ces symboles sont volontaires et doivent être conservés.

Format JSON attendu (strict) :
{{
  "has_people_or_hands": false,
  "skin_issue": false,
  "skin_detail": "",
  "has_crop_beds": false,
  "wood_bed_issue": false,
  "wood_bed_detail": "",
  "has_compost": false,
  "compost_type": "none",
  "compost_issue": false,
  "compost_detail": "",
  "has_text_issue": false,
  "text_detail": "",
  "severity": "ok",
  "suggested_fix_prompt": ""
}}

Règles pour "severity" :
- "ok" : aucun des 4 problèmes (skin_issue, wood_bed_issue, compost_issue, has_text_issue tous false).
- "minor" : petit défaut (ex: léger texte résiduel ou peau légèrement trop claire).
- "major" : défaut net sur la peau/personnage, coffrage bois sur planche de culture, ou compostière bois dans un module grillage.
Si severity != "ok", rédige dans "suggested_fix_prompt" une instruction courte et précise en anglais pour corriger UNIQUEMENT les défauts détectés (pour --edit)."""


def audit_one(item: dict, api_key: str) -> dict:
    b64 = encode_image_resized(item["path"])
    prompt = build_prompt(item["cursus"], item["module"])

    payload = {
        "model": MODEL,
        "temperature": 0.1,
        "response_format": {"type": "json_object"},
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:image/jpeg;base64,{b64}"},
                    },
                ],
            }
        ],
    }

    data = json.dumps(payload).encode("utf-8")
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://campus.nakobio.org",
        "X-Title": "Nakobio Campus Image Audit",
    }

    last_err = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(ENDPOINT, data=data, headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=60) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            content = body["choices"][0]["message"]["content"]
            # Strip markdown fences if any
            content = content.strip()
            if content.startswith("```"):
                content = content.split("\n", 1)[1].rsplit("```", 1)[0].strip()
            parsed = json.loads(content)
            result = {**item, "audit": parsed, "error": None}
            return result
        except Exception as e:
            last_err = str(e)
            time.sleep(1.5 * (attempt + 1))

    return {**item, "audit": None, "error": last_err}


def generate_html(results: list[dict]) -> None:
    # Sort: issues first (major, minor, error, ok), then cursus, module, filename
    sev_order = {"major": 0, "minor": 1, "error": 2, "ok": 3}

    def sort_key(r):
        if r.get("error") or not r.get("audit"):
            return (2, r["cursus"], r["module"], r["filename"])
        sev = r["audit"].get("severity", "ok")
        return (sev_order.get(sev, 3), r["cursus"], r["module"], r["filename"])

    results_sorted = sorted(results, key=sort_key)

    total = len(results_sorted)
    skin_cnt = sum(1 for r in results_sorted if r.get("audit") and r["audit"].get("skin_issue"))
    wood_cnt = sum(1 for r in results_sorted if r.get("audit") and r["audit"].get("wood_bed_issue"))
    compost_cnt = sum(1 for r in results_sorted if r.get("audit") and r["audit"].get("compost_issue"))
    text_cnt = sum(1 for r in results_sorted if r.get("audit") and r["audit"].get("has_text_issue"))
    any_issue_cnt = sum(
        1 for r in results_sorted
        if r.get("audit") and (
            r["audit"].get("skin_issue")
            or r["audit"].get("wood_bed_issue")
            or r["audit"].get("compost_issue")
            or r["audit"].get("has_text_issue")
        )
    )
    ok_cnt = total - any_issue_cnt

    cards_html = []
    for r in results_sorted:
        a = r.get("audit") or {}
        skin = bool(a.get("skin_issue"))
        wood = bool(a.get("wood_bed_issue"))
        compost = bool(a.get("compost_issue"))
        txt = bool(a.get("has_text_issue"))
        has_any = skin or wood or compost or txt
        sev = "error" if r.get("error") else (a.get("severity", "ok") if has_any else "ok")

        badges = []
        if skin:
            badges.append('<span class="badge badge-skin">Peau / Personnage</span>')
        if wood:
            badges.append('<span class="badge badge-wood">Planche bois</span>')
        if compost:
            badges.append('<span class="badge badge-compost">Compostière</span>')
        if txt:
            badges.append('<span class="badge badge-text">Texte résiduel</span>')
        if not badges and not r.get("error"):
            badges.append('<span class="badge badge-ok">Conforme</span>')
        if r.get("error"):
            badges.append('<span class="badge badge-error">Erreur API</span>')

        details = []
        if skin and a.get("skin_detail"):
            details.append(f"<b>Peau :</b> {html.escape(str(a['skin_detail']))}")
        if wood and a.get("wood_bed_detail"):
            details.append(f"<b>Planche :</b> {html.escape(str(a['wood_bed_detail']))}")
        if compost and a.get("compost_detail"):
            details.append(f"<b>Compostière ({html.escape(str(a.get('compost_type', '')))}) :</b> {html.escape(str(a['compost_detail']))}")
        if txt and a.get("text_detail"):
            details.append(f"<b>Texte :</b> {html.escape(str(a['text_detail']))}")
        if r.get("error"):
            details.append(f"<b>Erreur :</b> {html.escape(str(r['error']))}")

        fix = a.get("suggested_fix_prompt", "")
        fix_block = f'<div class="fix"><b>Correctif suggéré :</b> {html.escape(str(fix))}</div>' if fix and has_any else ""

        # Relative path from .dev/audit_illustrations.html to public/assets/...
        img_src = "../" + r["rel_path"]
        file_url = "file://" + r["path"]

        cards_html.append(f"""
        <div class="card sev-{sev}"
             data-cursus="{r['cursus']}"
             data-module="{r['module']}"
             data-skin="{'1' if skin else '0'}"
             data-wood="{'1' if wood else '0'}"
             data-compost="{'1' if compost else '0'}"
             data-text="{'1' if txt else '0'}"
             data-issue="{'1' if has_any else '0'}">
          <a href="{file_url}" target="_blank" title="Ouvrir l'image originale">
            <img src="{img_src}" loading="lazy" alt="{html.escape(r['rel_path'])}" />
          </a>
          <div class="meta">
            <div class="path"><a href="{file_url}" target="_blank">{html.escape(r['cursus'])} / {html.escape(r['module'])} / {html.escape(r['filename'])}</a></div>
            <div class="badges">{''.join(badges)}</div>
            <div class="details">{'<br>'.join(details)}</div>
            {fix_block}
          </div>
        </div>""")

    modules = sorted({r["module"] for r in results_sorted})
    module_options = "\n".join(f'<option value="{m}">{m}</option>' for m in modules)

    page = f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8" />
<title>Audit Illustrations — Campus Nakôbio</title>
<style>
  body {{ font-family: system-ui, -apple-system, sans-serif; margin: 0; background: #f7f4ef; color: #2b2118; }}
  header {{ position: sticky; top: 0; z-index: 10; background: #fffdf9; border-bottom: 1px solid #e2d6c5; padding: 14px 20px; }}
  h1 {{ margin: 0 0 8px; font-size: 20px; }}
  .stats {{ display: flex; flex-wrap: wrap; gap: 10px; margin-bottom: 10px; font-size: 13px; }}
  .stat {{ background: #f2ebe0; padding: 4px 10px; border-radius: 999px; }}
  .controls {{ display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }}
  .controls button, .controls select {{ padding: 6px 12px; border-radius: 6px; border: 1px solid #cbbba6; background: #fff; cursor: pointer; font-size: 13px; }}
  .controls button.active {{ background: #4a6741; color: #fff; border-color: #4a6741; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(360px, 1fr)); gap: 16px; padding: 20px; }}
  .card {{ background: #fff; border: 1px solid #e2d6c5; border-radius: 10px; overflow: hidden; display: flex; flex-direction: column; }}
  .card.sev-major {{ border-left: 5px solid #c0392b; }}
  .card.sev-minor {{ border-left: 5px solid #d68910; }}
  .card.sev-ok {{ border-left: 5px solid #528a49; }}
  .card img {{ width: 100%; aspect-ratio: 16/9; object-fit: cover; display: block; background: #fbf5ed; }}
  .meta {{ padding: 12px; font-size: 13px; display: flex; flex-direction: column; gap: 6px; }}
  .path {{ font-family: monospace; font-size: 12px; word-break: break-all; }}
  .path a {{ color: #5c4632; text-decoration: none; }}
  .path a:hover {{ text-decoration: underline; }}
  .badges {{ display: flex; flex-wrap: wrap; gap: 6px; }}
  .badge {{ font-size: 11px; font-weight: 600; padding: 2px 8px; border-radius: 999px; }}
  .badge-skin {{ background: #fdebd0; color: #9c640c; }}
  .badge-wood {{ background: #fadbd8; color: #922b21; }}
  .badge-compost {{ background: #e8daef; color: #6c3483; }}
  .badge-text {{ background: #d6eaf8; color: #1b4f72; }}
  .badge-ok {{ background: #d4efdf; color: #1e8449; }}
  .badge-error {{ background: #f2d7d5; color: #78281f; }}
  .details {{ color: #4a3d31; line-height: 1.4; }}
  .fix {{ background: #faf5ee; border: 1px dashed #cbbba6; padding: 6px 8px; border-radius: 6px; font-size: 12px; color: #3d3126; }}
  .hidden {{ display: none !important; }}
</style>
</head>
<body>
<header>
  <h1>Audit Visuel des Illustrations — Campus Nakôbio</h1>
  <div class="stats">
    <span class="stat">Total : <b>{total}</b></span>
    <span class="stat">À corriger : <b>{any_issue_cnt}</b></span>
    <span class="stat">Conformes : <b>{ok_cnt}</b></span>
    <span class="stat">Peau/Personnage : <b>{skin_cnt}</b></span>
    <span class="stat">Planche bois : <b>{wood_cnt}</b></span>
    <span class="stat">Compostière : <b>{compost_cnt}</b></span>
    <span class="stat">Texte résiduel : <b>{text_cnt}</b></span>
    <span class="stat">Affichées : <b id="visible-count">0</b></span>
  </div>
  <div class="controls">
    <button class="filter-btn active" data-filter="issues">À corriger ({any_issue_cnt})</button>
    <button class="filter-btn" data-filter="skin">Peau ({skin_cnt})</button>
    <button class="filter-btn" data-filter="wood">Planches bois ({wood_cnt})</button>
    <button class="filter-btn" data-filter="compost">Compostière ({compost_cnt})</button>
    <button class="filter-btn" data-filter="text">Texte ({text_cnt})</button>
    <button class="filter-btn" data-filter="all">Tout ({total})</button>
    <select id="cursus-select">
      <option value="">Tous les cursus</option>
      <option value="maraichage">Maraîchage</option>
      <option value="semences">Semences</option>
    </select>
    <select id="module-select">
      <option value="">Tous les modules</option>
      {module_options}
    </select>
  </div>
</header>
<div class="grid" id="grid">
{''.join(cards_html)}
</div>
<script>
  let activeFilter = 'issues';
  const cards = Array.from(document.querySelectorAll('.card'));
  const cursusSel = document.getElementById('cursus-select');
  const moduleSel = document.getElementById('module-select');
  const countEl = document.getElementById('visible-count');

  function applyFilters() {{
    const c = cursusSel.value;
    const m = moduleSel.value;
    let shown = 0;
    for (const card of cards) {{
      let ok = true;
      if (activeFilter === 'issues') ok = card.dataset.issue === '1';
      else if (activeFilter === 'skin') ok = card.dataset.skin === '1';
      else if (activeFilter === 'wood') ok = card.dataset.wood === '1';
      else if (activeFilter === 'compost') ok = card.dataset.compost === '1';
      else if (activeFilter === 'text') ok = card.dataset.text === '1';
      if (ok && c && card.dataset.cursus !== c) ok = false;
      if (ok && m && card.dataset.module !== m) ok = false;
      card.classList.toggle('hidden', !ok);
      if (ok) shown++;
    }}
    countEl.textContent = shown;
  }}

  document.querySelectorAll('.filter-btn').forEach(btn => {{
    btn.addEventListener('click', () => {{
      document.querySelectorAll('.filter-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      activeFilter = btn.dataset.filter;
      applyFilters();
    }});
  }});
  cursusSel.addEventListener('change', applyFilters);
  moduleSel.addEventListener('change', applyFilters);
  applyFilters();
</script>
</body>
</html>"""

    OUT_HTML.parent.mkdir(parents=True, exist_ok=True)
    OUT_HTML.write_text(page, encoding="utf-8")


def main():
    api_key = load_api_key()
    items = collect_images()
    print(f"Catalogue trouvé : {len(items)} images", flush=True)

    # Load checkpoint if exists
    done_map: dict[str, dict] = {}
    if OUT_JSON.exists():
        try:
            existing = json.loads(OUT_JSON.read_text(encoding="utf-8"))
            for r in existing:
                if r.get("audit") and not r.get("error"):
                    done_map[r["id"]] = r
            print(f"Reprise depuis checkpoint : {len(done_map)} images déjà auditées", flush=True)
        except Exception:
            pass

    todo = [it for it in items if it["id"] not in done_map]
    print(f"À auditer : {len(todo)} images (workers={MAX_WORKERS}, model={MODEL})", flush=True)

    lock = threading.Lock()
    completed = len(done_map)
    t0 = time.time()

    def save_checkpoint():
        OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
        tmp = OUT_JSON.with_suffix(".tmp.json")
        tmp.write_text(json.dumps(list(done_map.values()), ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(OUT_JSON)

    if todo:
        with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
            futures = {ex.submit(audit_one, it, api_key): it for it in todo}
            for fut in concurrent.futures.as_completed(futures):
                res = fut.result()
                with lock:
                    done_map[res["id"]] = res
                    completed += 1
                    if completed % 25 == 0 or completed == len(items):
                        elapsed = time.time() - t0
                        print(f"[{completed}/{len(items)}] ({elapsed:.1f}s)", flush=True)
                        save_checkpoint()

    all_results = [done_map[it["id"]] for it in items if it["id"] in done_map]
    save_checkpoint()
    generate_html(all_results)

    # Print summary
    skin = sum(1 for r in all_results if r.get("audit") and r["audit"].get("skin_issue"))
    wood = sum(1 for r in all_results if r.get("audit") and r["audit"].get("wood_bed_issue"))
    compost = sum(1 for r in all_results if r.get("audit") and r["audit"].get("compost_issue"))
    txt = sum(1 for r in all_results if r.get("audit") and r["audit"].get("has_text_issue"))
    errs = sum(1 for r in all_results if r.get("error"))
    any_iss = sum(
        1 for r in all_results
        if r.get("audit") and (
            r["audit"].get("skin_issue")
            or r["audit"].get("wood_bed_issue")
            or r["audit"].get("compost_issue")
            or r["audit"].get("has_text_issue")
        )
    )
    print("\n=== RÉSUMÉ AUDIT ===", flush=True)
    print(f"Total : {len(all_results)} | À corriger : {any_iss} | Erreurs : {errs}", flush=True)
    print(f"  - Peau / Personnages : {skin}", flush=True)
    print(f"  - Planches en bois   : {wood}", flush=True)
    print(f"  - Compostières       : {compost}", flush=True)
    print(f"  - Texte résiduel     : {txt}", flush=True)
    print(f"JSON : {OUT_JSON}", flush=True)
    print(f"HTML : {OUT_HTML}", flush=True)


if __name__ == "__main__":
    main()
