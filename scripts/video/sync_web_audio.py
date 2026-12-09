#!/usr/bin/env python3
"""
Synchronise les pistes audio générées (video/public/courses/<id>/audio/*.mp3)
et un manifeste léger vers public/audio/courses/<id>/ pour le lecteur audio web.
"""
import json
import shutil
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SRC_DIR = REPO_ROOT / "video" / "public" / "courses"
DST_DIR = REPO_ROOT / "public" / "audio" / "courses"


def sync_all() -> None:
    if not SRC_DIR.exists():
        print("Aucun dossier video/public/courses/ trouvé.")
        return

    DST_DIR.mkdir(parents=True, exist_ok=True)
    synced = 0

    for course_dir in sorted(SRC_DIR.iterdir()):
        manifest_path = course_dir / "manifest.json"
        audio_dir = course_dir / "audio"
        if not course_dir.is_dir() or not manifest_path.exists() or not audio_dir.exists():
            continue

        course_id = course_dir.name
        out_course_dir = DST_DIR / course_id
        out_audio_dir = out_course_dir / "audio"
        out_audio_dir.mkdir(parents=True, exist_ok=True)

        # Copier les MP3
        mp3_count = 0
        for mp3 in sorted(audio_dir.glob("*.mp3")):
            shutil.copy2(mp3, out_audio_dir / mp3.name)
            mp3_count += 1

        # Créer un manifeste web léger
        with open(manifest_path, "r", encoding="utf-8") as f:
            raw = json.load(f)

        pages = []
        total_audio_s = 0.0
        for p in raw.get("pages", []):
            title_rel = p.get("title_audio", "")
            body_rel = p.get("body_audio", "")
            title_name = Path(title_rel).name if title_rel else ""
            body_name = Path(body_rel).name if body_rel else ""
            dur = float(p.get("duration_s", 0.0))
            total_audio_s += dur
            pages.append(
                {
                    "page_number": p.get("page_number"),
                    "title": p.get("title", ""),
                    "title_audio": f"/audio/courses/{course_id}/audio/{title_name}" if title_name else None,
                    "body_audio": f"/audio/courses/{course_id}/audio/{body_name}" if body_name else None,
                    "title_duration_s": p.get("title_duration_s", 0),
                    "pause_after_title_s": p.get("pause_after_title_s", 0.65),
                    "body_duration_s": p.get("body_duration_s", 0),
                    "pause_after_body_s": p.get("pause_after_body_s", 1.1),
                    "duration_s": dur,
                }
            )

        web_manifest = {
            "id": course_id,
            "lang": "fr",
            "title": raw.get("title", ""),
            "total_duration_s": round(total_audio_s, 2),
            "pages": pages,
        }

        with open(out_course_dir / "manifest.json", "w", encoding="utf-8") as f:
            json.dump(web_manifest, f, ensure_ascii=False, indent=2)

        synced += 1
        print(f"✓ {course_id}: {mp3_count} MP3 synchronisés ({round(total_audio_s)} s)")

    print(f"\nTerminé : {synced} cours synchronisés dans public/audio/courses/")


if __name__ == "__main__":
    sync_all()
