#!/usr/bin/env python3
"""
Construit `src/data/course_videos.json` à partir de :
1. `data/video_inventory/priority_mapping.json` (Nakôbio + DIY Seeds)
2. `data/video_inventory/youtube_candidates.json` (vidéos externes avec status == "approved")

Usage :
  python3 scripts/build_course_videos.py
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PRIORITY_PATH = ROOT / "data" / "video_inventory" / "priority_mapping.json"
YOUTUBE_PATH = ROOT / "data" / "video_inventory" / "youtube_candidates.json"
OUTPUT_PATH = ROOT / "src" / "data" / "course_videos.json"


def load_json(path: Path) -> dict:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def clean_video_entry(v: dict) -> dict:
    entry = {
        "videoId": v["videoId"],
        "url": v.get("url") or f"https://www.youtube.com/watch?v={v['videoId']}",
        "title": v["title"],
        "category": v.get("category", "cours"),
    }
    if v.get("lang"):
        entry["lang"] = v["lang"]
    return entry


def main() -> None:
    priority_data = load_json(PRIORITY_PATH).get("courses", {})
    youtube_data = load_json(YOUTUBE_PATH).get("courses", {})

    all_course_ids = sorted(set(priority_data.keys()) | set(youtube_data.keys()))
    courses_out: dict[str, list[dict]] = {}
    total_videos = 0

    for course_id in all_course_ids:
        seen: set[str] = set()
        merged: list[dict] = []

        # 1. Priorité : Nakôbio & DIY Seeds
        for v in priority_data.get(course_id, []):
            vid = v.get("videoId")
            if not vid or vid in seen:
                continue
            seen.add(vid)
            merged.append(clean_video_entry(v))

        # 2. Compléments YouTube externes approuvés
        for v in youtube_data.get(course_id, []):
            if v.get("status") != "approved":
                continue
            vid = v.get("videoId")
            if not vid or vid in seen:
                continue
            seen.add(vid)
            merged.append(clean_video_entry(v))

        if merged:
            courses_out[course_id] = merged
            total_videos += len(merged)

    payload = {"courses": courses_out}
    OUTPUT_PATH.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"OK: {OUTPUT_PATH.relative_to(ROOT)} généré ({len(courses_out)} cours, {total_videos} vidéos).")


if __name__ == "__main__":
    main()
