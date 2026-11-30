#!/usr/bin/env python3
"""
Correction batch automatisée des illustrations auditées du Campus Nakôbio.
- Lit .dev/audit_illustrations.json
- Exclut les images ignorées par l'utilisateur
- Sauvegarde chaque original dans .dev/backup_audit_20261125/
- Appelle .agents/skills/nakobio-image-generation/scripts/generate_illustration.py --edit
- Génère une galerie HTML avant/après (.dev/audit_before_after.html)
"""

import concurrent.futures
import html
import json
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path("/home/sylvain/Dev/nakobio/campus")
AUDIT_JSON = ROOT / ".dev/audit_illustrations.json"
PROGRESS_JSON = ROOT / ".dev/batch_fix_progress.json"
BACKUP_DIR = ROOT / ".dev/backup_audit_20261125"
OUT_HTML = ROOT / ".dev/audit_before_after.html"
GEN_SCRIPT = ROOT / ".agents/skills/nakobio-image-generation/scripts/generate_illustration.py"

MAX_WORKERS = 6

IGNORED_IDS = {
    "public/assets/images/maraichage/101_fondamentaux_maraichage_sol_vivant/page_30.jpg",
    "public/assets/images/maraichage/201_sols_vivants/page_15.jpg",
    "public/assets/images/maraichage/201_sols_vivants/page_16.jpg",
    "public/assets/images/maraichage/101_fondamentaux_maraichage_sol_vivant/page_11.jpg",
    "public/assets/images/maraichage/301_realiser_les_planches_de_cultures/page_29.jpg",
}


def build_extra_prompt(r: dict) -> str:
    a = r["audit"]
    parts = []
    if a.get("suggested_fix_prompt"):
        parts.append(a["suggested_fix_prompt"].strip())
    else:
        if a.get("skin_issue"):
            parts.append("Change all visible people and hands to authentic West African people with natural light-brown to warm-brown skin tones and African facial features.")
        if a.get("wood_bed_issue"):
            parts.append("Remove all wooden planks, wooden borders, raised boxes, or brick borders around crop beds; replace with flat living mulched soil directly on the ground with simple earth pathways.")
        if a.get("compost_issue"):
            parts.append("Replace the wooden compost bin with a West African wire-mesh compost enclosure (grillage métallique supported by wooden stakes).")
        if a.get("has_text_issue"):
            parts.append("Remove all readable words, letters, titles, and text labels.")

    parts.append("IMPORTANT: Preserve all non-text pedagogical symbols (green checkmarks, red X marks, arrows, weather icons, clock faces) intact.")
    return " ".join(parts)


def fix_one(r: dict) -> dict:
    src = Path(r["path"])
    backup = BACKUP_DIR / r["rel_path"]
    if not backup.exists():
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, backup)

    extra = build_extra_prompt(r)
    cmd = [
        sys.executable,
        str(GEN_SCRIPT),
        "--edit", str(backup),
        "--extra", extra,
        "--out", str(src),
    ]
    t0 = time.time()
    proc = subprocess.run(cmd, capture_output=True, text=True, cwd=str(ROOT))
    dt = round(time.time() - t0, 1)
    return {
        "id": r["id"],
        "cursus": r["cursus"],
        "module": r["module"],
        "filename": r["filename"],
        "rel_path": r["rel_path"],
        "backup_rel": backup.relative_to(ROOT).as_posix(),
        "extra": extra,
        "audit": r["audit"],
        "ok": proc.returncode == 0,
        "seconds": dt,
        "error": None if proc.returncode == 0 else (proc.stderr.strip() or proc.stdout.strip())[-400:],
    }


def generate_before_after_html(results: list[dict]) -> None:
    results_sorted = sorted(results, key=lambda x: (0 if not x["ok"] else 1, x["cursus"], x["module"], x["filename"]))
    ok_cnt = sum(1 for x in results_sorted if x["ok"])
    err_cnt = len(results_sorted) - ok_cnt

    rows = []
    for x in results_sorted:
        status = '<span class="ok">OK</span>' if x["ok"] else f'<span class="err">ERREUR: {html.escape(str(x["error"]))}</span>'
        rows.append(f"""
        <div class="item">
          <div class="head">
            <b>{html.escape(x['cursus'])} / {html.escape(x['module'])} / {html.escape(x['filename'])}</b>
            {status} ({x['seconds']}s)
          </div>
          <div class="prompt">{html.escape(x['extra'])}</div>
          <div class="pair">
            <div><div class="lbl">AVANT (backup)</div><img src="../{x['backup_rel']}" loading="lazy" /></div>
            <div><div class="lbl">APRÈS (corrigé)</div><img src="../{x['rel_path']}" loading="lazy" /></div>
          </div>
        </div>""")

    page = f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8" />
<title>Avant / Après — Corrections Batch Nakôbio</title>
<style>
  body {{ font-family: system-ui, sans-serif; margin: 0; background: #f7f4ef; color: #2b2118; padding: 20px; }}
  h1 {{ margin: 0 0 12px; }}
  .item {{ background: #fff; border: 1px solid #e2d6c5; border-radius: 10px; padding: 14px; margin-bottom: 18px; }}
  .head {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px; font-family: monospace; font-size: 13px; }}
  .prompt {{ font-size: 12px; color: #5c4632; background: #faf5ee; padding: 6px 8px; border-radius: 6px; margin-bottom: 10px; }}
  .pair {{ display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }}
  .pair img {{ width: 100%; aspect-ratio: 16/9; object-fit: cover; border-radius: 6px; border: 1px solid #e2d6c5; }}
  .lbl {{ font-size: 11px; font-weight: 700; color: #6e5a46; margin-bottom: 4px; }}
  .ok {{ background: #d4efdf; color: #1e8449; padding: 2px 8px; border-radius: 999px; font-weight: 700; }}
  .err {{ background: #fadbd8; color: #922b21; padding: 2px 8px; border-radius: 999px; font-weight: 700; }}
</style>
</head>
<body>
<h1>Avant / Après — Corrections Batch ({ok_cnt} OK / {err_cnt} erreurs)</h1>
{''.join(rows)}
</body>
</html>"""
    OUT_HTML.write_text(page, encoding="utf-8")


def main():
    audit_data = json.loads(AUDIT_JSON.read_text(encoding="utf-8"))
    targets = []
    for r in audit_data:
        if r["id"] in IGNORED_IDS:
            continue
        a = r.get("audit") or {}
        if a.get("skin_issue") or a.get("wood_bed_issue") or a.get("compost_issue") or a.get("has_text_issue"):
            targets.append(r)

    done_map: dict[str, dict] = {}
    if PROGRESS_JSON.exists():
        try:
            for item in json.loads(PROGRESS_JSON.read_text(encoding="utf-8")):
                if item.get("ok"):
                    done_map[item["id"]] = item
        except Exception:
            pass

    todo = [r for r in targets if r["id"] not in done_map]
    print(f"Cibles totales : {len(targets)} (5 ignorées) | Déjà faites : {len(done_map)} | Restantes : {len(todo)}", flush=True)

    lock = threading.Lock()
    completed = len(done_map)
    t0 = time.time()

    def save_progress():
        tmp = PROGRESS_JSON.with_suffix(".tmp.json")
        tmp.write_text(json.dumps(list(done_map.values()), ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(PROGRESS_JSON)

    if todo:
        with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
            futures = {ex.submit(fix_one, r): r for r in todo}
            for fut in concurrent.futures.as_completed(futures):
                res = fut.result()
                with lock:
                    done_map[res["id"]] = res
                    completed += 1
                    status = "OK" if res["ok"] else f"ERR({res['error']})"
                    elapsed = time.time() - t0
                    if completed % 10 == 0 or completed == len(targets) or not res["ok"]:
                        print(f"[{completed}/{len(targets)}] ({elapsed:.1f}s) {res['rel_path']} -> {status}", flush=True)
                        save_progress()

    all_res = [done_map[r["id"]] for r in targets if r["id"] in done_map]
    save_progress()
    generate_before_after_html(all_res)

    ok_cnt = sum(1 for x in all_res if x["ok"])
    err_cnt = len(all_res) - ok_cnt
    print(f"\n=== TERMINÉ : {ok_cnt} OK / {err_cnt} erreurs ===", flush=True)
    print(f"Backups : {BACKUP_DIR}", flush=True)
    print(f"Galerie Avant/Après : {OUT_HTML}", flush=True)


if __name__ == "__main__":
    main()
