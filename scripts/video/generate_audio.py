#!/usr/bin/env python3
"""
Générateur de voix off multi-voix + manifeste vidéo pour le Campus Nakôbio.

Lit le texte EXACT du cours (après nettoyage technique uniquement : balises HTML,
Markdown et emojis) afin de garantir une synchronisation parfaite entre le cours
affiché et l'audio.

Fournisseurs supportés :
  - elevenlabs : qualité studio (recommandé pour la production finale)
  - openai     : très bon rapport qualité/prix (gpt-4o-mini-tts avec consignes de ton)
  - edge       : gratuit (Microsoft Edge Neural TTS — idéal pour prototyper à 0 $)

Usage:
    python3 scripts/video/generate_audio.py src/data/a1_cest_quoi_une_graine.json --provider edge
    python3 scripts/video/generate_audio.py src/data/a1_cest_quoi_une_graine.json --provider openai
    python3 scripts/video/generate_audio.py src/data/a1_cest_quoi_une_graine.json --provider elevenlabs
"""

import argparse
import asyncio
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from urllib import request

from audit_oral_text import strip_markup_for_speech

REPO_ROOT = Path(__file__).resolve().parents[2]
VIDEO_PUBLIC_COURSES = REPO_ROOT / "video" / "public" / "courses"

# Durations (en secondes) des respirations / transitions
INTRO_DURATION_S = 5.0
OUTRO_DURATION_S = 6.0
PAUSE_AFTER_TITLE_S = 0.65
PAUSE_AFTER_BODY_S = 1.1


def get_audio_duration(audio_path: Path) -> float:
    """Mesure la durée exacte d'un fichier audio via ffprobe."""
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(audio_path),
    ]
    out = subprocess.check_output(cmd, text=True).strip()
    return round(float(out), 3)


def format_srt_time(seconds: float) -> str:
    ms = int(round(seconds * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def format_yt_time(seconds: float) -> str:
    total_s = int(seconds)
    m, s = divmod(total_s, 60)
    h, m = divmod(m, 60)
    if h > 0:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"


def resolve_image_path(image_rel: str) -> Path | None:
    """Trouve l'image source dans public/ ou à la racine du dépôt."""
    candidates = [
        REPO_ROOT / "public" / image_rel,
        REPO_ROOT / image_rel,
    ]
    for c in candidates:
        if c.exists():
            return c
    return None


# ---------------------------------------------------------------------------
# Fournisseurs TTS
# ---------------------------------------------------------------------------

def synthesize_edge(text: str, voice: str, out_path: Path) -> None:
    try:
        import edge_tts
    except ImportError:
        sys.exit("Erreur : installez edge-tts (`pip install edge-tts`) pour utiliser --provider edge.")

    async def _run():
        communicate = edge_tts.Communicate(text, voice=voice, rate="-4%")
        await communicate.save(str(out_path))

    asyncio.run(_run())


def synthesize_openai(text: str, role: str, out_path: Path) -> None:
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        sys.exit("Erreur : variable OPENAI_API_KEY manquante dans l'environnement.")

    voice = (
        os.environ.get("OPENAI_VOICE_TITLE", "ash")
        if role == "title"
        else os.environ.get("OPENAI_VOICE_NARRATOR", "sage")
    )
    instructions = (
        "Annonce clairement et sobrement un titre de chapitre pédagogique en français, voix posée et chaleureuse."
        if role == "title"
        else "Lis ce cours d'agronomie en français avec une voix calme, bienveillante, pédagogue et un rythme naturel modéré."
    )
    payload = json.dumps(
        {
            "model": os.environ.get("OPENAI_TTS_MODEL", "gpt-4o-mini-tts"),
            "voice": voice,
            "input": text,
            "instructions": instructions,
            "response_format": "mp3",
        }
    ).encode("utf-8")

    req = request.Request(
        "https://api.openai.com/v1/audio/speech",
        data=payload,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with request.urlopen(req, timeout=60) as resp:
        out_path.write_bytes(resp.read())


def synthesize_elevenlabs(text: str, role: str, out_path: Path) -> None:
    api_key = os.environ.get("ELEVENLABS_API_KEY")
    if not api_key:
        sys.exit("Erreur : variable ELEVENLABS_API_KEY manquante dans l'environnement.")

    # Voix par défaut (remplaçables via variables d'environnement)
    voice_id = (
        os.environ.get("ELEVENLABS_VOICE_TITLE", "pNInz6obpgDQGcFmaJgB")
        if role == "title"
        else os.environ.get("ELEVENLABS_VOICE_NARRATOR", "EXAVITQu4vr4xnSDxMaL")
    )
    model_id = os.environ.get("ELEVENLABS_MODEL_ID", "eleven_multilingual_v2")

    payload = json.dumps(
        {
            "text": text,
            "model_id": model_id,
            "voice_settings": {
                "stability": 0.65 if role == "title" else 0.55,
                "similarity_boost": 0.78,
                "style": 0.15,
                "use_speaker_boost": True,
            },
        }
    ).encode("utf-8")

    req = request.Request(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}",
        data=payload,
        headers={
            "xi-api-key": api_key,
            "Content-Type": "application/json",
            "Accept": "audio/mpeg",
        },
        method="POST",
    )
    with request.urlopen(req, timeout=60) as resp:
        out_path.write_bytes(resp.read())


def load_dotenv() -> None:
    """Charge automatiquement les variables de .env à la racine du projet."""
    env_file = REPO_ROOT / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def synthesize_openrouter(text: str, role: str, out_path: Path) -> None:
    api_key = os.environ.get("OPENROUTER_API_KEY")
    if not api_key:
        sys.exit("Erreur : variable OPENROUTER_API_KEY manquante dans .env ou l'environnement.")

    model = os.environ.get("OPENROUTER_TTS_MODEL", "elevenlabs/eleven-v4")
    # Voix ElevenLabs par défaut : Guillaume (Titres, natif FR) + Mimi (Narration, native FR)
    voice = (
        os.environ.get("OPENROUTER_VOICE_TITLE", "ohItIVrXTBI80RrUECOD")
        if role == "title"
        else os.environ.get("OPENROUTER_VOICE_NARRATOR", "Y54PWsHC8udAjARe8URQ")
    )

    payload = json.dumps(
        {
            "model": model,
            "input": text,
            "voice": voice,
            "response_format": "mp3",
        }
    ).encode("utf-8")

    req = request.Request(
        "https://openrouter.ai/api/v1/audio/speech",
        data=payload,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://nako.bio",
            "X-Title": "Campus Nakobio Video Pipeline",
        },
        method="POST",
    )
    with request.urlopen(req, timeout=90) as resp:
        out_path.write_bytes(resp.read())


def synthesize(text: str, role: str, provider: str, out_path: Path, force: bool = False) -> float:
    if out_path.exists() and not force:
        return get_audio_duration(out_path)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    if provider == "edge":
        voice = "fr-FR-HenriNeural" if role == "title" else "fr-FR-DeniseNeural"
        synthesize_edge(text, voice, out_path)
    elif provider == "openrouter":
        synthesize_openrouter(text, role, out_path)
    elif provider == "openai":
        synthesize_openai(text, role, out_path)
    elif provider == "elevenlabs":
        synthesize_elevenlabs(text, role, out_path)
    else:
        sys.exit(f"Fournisseur inconnu : {provider}")

    return get_audio_duration(out_path)


def build_course_assets(lesson_path: Path, provider: str, force: bool = False) -> None:
    with open(lesson_path, encoding="utf-8") as f:
        lesson = json.load(f)

    lesson_id = lesson["id"]
    out_dir = VIDEO_PUBLIC_COURSES / lesson_id
    audio_dir = out_dir / "audio"
    images_dir = out_dir / "images"
    audio_dir.mkdir(parents=True, exist_ok=True)
    images_dir.mkdir(parents=True, exist_ok=True)

    print(f"🎬 Préparation du cours : {lesson['title']} ({lesson_id}) via {provider}")

    manifest_pages = []
    srt_entries = []
    yt_chapters = [f"00:00 Introduction — {lesson['title']}"]

    cursor = INTRO_DURATION_S
    srt_idx = 1

    for page in lesson["pages"]:
        pnum = page["page_number"]
        title_raw = page.get("title", "")
        body_raw = page.get("text", "")

        title_speech = strip_markup_for_speech(title_raw)
        body_speech = strip_markup_for_speech(body_raw)

        # Copie l'image dans video/public/courses/<id>/images/ pour Remotion staticFile()
        img_rel = ""
        src_img = resolve_image_path(page.get("image", ""))
        if src_img:
            dst_img = images_dir / f"page_{pnum:02d}{src_img.suffix}"
            shutil.copy2(src_img, dst_img)
            img_rel = f"courses/{lesson_id}/images/{dst_img.name}"

        print(f"  • Page {pnum:02d}/{len(lesson['pages'])} : {title_speech[:60]}")

        title_audio_file = audio_dir / f"page_{pnum:02d}_title.mp3"
        body_audio_file = audio_dir / f"page_{pnum:02d}_body.mp3"

        title_dur = synthesize(title_speech, "title", provider, title_audio_file, force=force) if title_speech else 0.0
        body_dur = synthesize(body_speech, "body", provider, body_audio_file, force=force) if body_speech else 0.0

        yt_chapters.append(f"{format_yt_time(cursor)} {title_speech}")

        # Sous-titres SRT
        if title_speech:
            srt_entries.append(
                f"{srt_idx}\n{format_srt_time(cursor)} --> {format_srt_time(cursor + title_dur)}\n{title_speech}\n"
            )
            srt_idx += 1

        body_start = cursor + title_dur + PAUSE_AFTER_TITLE_S
        if body_speech:
            srt_entries.append(
                f"{srt_idx}\n{format_srt_time(body_start)} --> {format_srt_time(body_start + body_dur)}\n{body_speech}\n"
            )
            srt_idx += 1

        slide_duration = round(title_dur + PAUSE_AFTER_TITLE_S + body_dur + PAUSE_AFTER_BODY_S, 3)

        manifest_pages.append(
            {
                "page_number": pnum,
                "title": title_speech,
                "text": body_speech,
                "image": img_rel,
                "title_audio": f"courses/{lesson_id}/audio/{title_audio_file.name}" if title_speech else None,
                "body_audio": f"courses/{lesson_id}/audio/{body_audio_file.name}" if body_speech else None,
                "title_duration_s": title_dur,
                "pause_after_title_s": PAUSE_AFTER_TITLE_S,
                "body_duration_s": body_dur,
                "pause_after_body_s": PAUSE_AFTER_BODY_S,
                "duration_s": slide_duration,
            }
        )
        cursor += slide_duration

    total_duration = round(cursor + OUTRO_DURATION_S, 3)

    manifest = {
        "id": lesson_id,
        "title": lesson["title"],
        "category": lesson.get("category", "Production de semences"),
        "summary": lesson.get("summary", ""),
        "fps": 30,
        "width": 1920,
        "height": 1080,
        "intro_duration_s": INTRO_DURATION_S,
        "outro_duration_s": OUTRO_DURATION_S,
        "total_duration_s": total_duration,
        "pages": manifest_pages,
    }

    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    (out_dir / "subtitles.srt").write_text("\n".join(srt_entries), encoding="utf-8")
    (out_dir / "youtube_chapters.txt").write_text("\n".join(yt_chapters) + "\n", encoding="utf-8")

    print(f"\n✅ Terminé ! Durée totale : {format_yt_time(total_duration)}")
    print(f"   • Manifeste : {out_dir / 'manifest.json'}")
    print(f"   • Sous-titres : {out_dir / 'subtitles.srt'}")
    print(f"   • Chapitres YouTube : {out_dir / 'youtube_chapters.txt'}")


def main():
    load_dotenv()
    parser = argparse.ArgumentParser(description="Génération audio & manifeste vidéo Nakôbio")
    parser.add_argument("lesson", help="Chemin vers le JSON du cours (ex: src/data/a1_cest_quoi_une_graine.json)")
    parser.add_argument("--provider", choices=["edge", "openrouter", "openai", "elevenlabs"], default="edge")
    parser.add_argument("--force", action="store_true", help="Régénérer les fichiers audio existants")
    args = parser.parse_args()

    build_course_assets(Path(args.lesson), provider=args.provider, force=args.force)


if __name__ == "__main__":
    main()
