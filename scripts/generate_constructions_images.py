#!/usr/bin/env python3
"""Batch generator for the 4th cursus (Constructions) illustrations via OpenRouter.
Uses the official .agents/skills/nakobio-image-generation/scripts/generate_illustration.py
with parallel workers, automatic resume (skips existing files), and retries.
"""

import concurrent.futures
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path("/home/sylvain/Dev/nakobio/campus")
GEN_SCRIPT = ROOT / ".agents/skills/nakobio-image-generation/scripts/generate_illustration.py"
DATA_DIR = ROOT / "src/data/constructions"
OUT_ROOT = ROOT / "public"


def generate_one(task):
    cid, page_num, prompt, rel_img = task
    out_path = OUT_ROOT / rel_img
    if out_path.exists() and out_path.stat().st_size > 10_000:
        return (cid, page_num, "SKIP", "")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        sys.executable,
        str(GEN_SCRIPT),
        "--prompt",
        prompt,
        "--out",
        str(out_path),
    ]
    for attempt in range(1, 4):
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode == 0 and out_path.exists() and out_path.stat().st_size > 10_000:
            return (cid, page_num, "OK", "")
        err = (res.stderr or res.stdout or "").strip()[-200:]
        if attempt < 3:
            time.sleep(3 * attempt)
        else:
            return (cid, page_num, "FAIL", err)


def main():
    catalog = json.loads((DATA_DIR / "catalog.json").read_text(encoding="utf-8"))
    tasks = []
    for item in catalog:
        cid = item["id"]
        course = json.loads((DATA_DIR / f"{cid}.json").read_text(encoding="utf-8"))
        for pg in course["pages"]:
            tasks.append((cid, pg["page_number"], pg["illustration_description"], pg["image"]))

    print(f"Starting batch generation for {len(tasks)} illustrations (4 parallel workers)...", flush=True)
    ok = skip = fail = 0
    failures = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        for cid, pnum, status, err in ex.map(generate_one, tasks):
            if status == "OK":
                ok += 1
            elif status == "SKIP":
                skip += 1
            else:
                fail += 1
                failures.append((cid, pnum, err))
            done = ok + skip + fail
            if done % 10 == 0 or done == len(tasks) or status == "FAIL":
                print(f"[{done}/{len(tasks)}] ok={ok} skip={skip} fail={fail} (last: {cid} p{pnum:02d} {status})", flush=True)

    if failures:
        print("\nFAILURES:")
        for cid, pnum, err in failures:
            print(f"  - {cid} page {pnum:02d}: {err}")
        sys.exit(1)
    print("\nALL ILLUSTRATIONS GENERATED SUCCESSFULLY!", flush=True)


if __name__ == "__main__":
    main()
