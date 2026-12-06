#!/usr/bin/env python3
"""
Générateur de banque de musiques de fond originales (libres de droits) pour le
Campus Nakôbio via Google Lyria 3 sur OpenRouter.

Crée 5 ambiances acoustiques/organiques adaptées aux cours d'agroécologie et de
production de semences paysannes dans video/public/audio/music/.

Usage:
    python3 scripts/video/generate_music_bank.py
"""

import base64
import json
import os
import subprocess
import sys
from pathlib import Path
from urllib import request

REPO_ROOT = Path(__file__).resolve().parents[2]
MUSIC_DIR = REPO_ROOT / "video" / "public" / "audio" / "music"

TRACKS = [
    (
        "01_kora_matin_doux",
        "Gentle, warm West African kora and soft acoustic guitar instrumental background music for an organic farming educational video. Calm, peaceful, slow tempo, no vocals, no heavy drums, morning sunlight feeling.",
    ),
    (
        "02_guitare_jardin_calme",
        "Warm acoustic fingerstyle folk guitar instrumental background music for a calm gardening tutorial. Gentle, steady, soothing, minimalist, no vocals, easy to speak over.",
    ),
    (
        "03_balafon_terre_vivante",
        "Soft wooden balafon and delicate acoustic strings instrumental background music inspired by West African nature. Organic, peaceful, subtle rhythm, no vocals, educational documentary mood.",
    ),
    (
        "04_piano_graine_zen",
        "Minimalist soft felt piano and gentle warm pad instrumental background music for long-form educational narration. Very calm, spacious, unobtrusive, no vocals, peaceful.",
    ),
    (
        "05_jingle_nakobio_intro_outro",
        "Uplifting, warm 30-second acoustic intro and outro theme with gentle West African kora and bright acoustic guitar. Welcoming, inspiring, organic, clean ending, no vocals.",
    ),
    (
        "06_soleil_maraicher_joyeux",
        "Upbeat, joyful, energetic acoustic folk guitar and bright West African kora instrumental background music for a lively farming tutorial. Happy, sunny, rhythmic, motivating, no vocals.",
    ),
    (
        "07_rythme_kora_dynamique",
        "Lively, uplifting West African kora with light upbeat acoustic percussion and cheerful groove. Energetic yet clean enough to speak over, bright, inspiring, no vocals.",
    ),
    (
        "08_guitare_afro_optimiste",
        "Cheerful, rhythmic acoustic guitar and warm marimba instrumental background music. Positive, energetic, modern documentary vibe, steady upbeat tempo, no vocals.",
    ),
    (
        "09_balafon_recolte_entrainant",
        "Joyful, energetic West African balafon and upbeat acoustic strings instrumental background music. Celebratory, bright, dynamic, warm sunlight mood, no vocals.",
    ),
]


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


def generate_track(name: str, prompt: str, api_key: str, model: str) -> None:
    out_mp3 = MUSIC_DIR / f"{name}.mp3"
    if out_mp3.exists():
        print(f"⏭️  Déjà présent : {out_mp3.name}")
        return

    print(f"🎵 Génération de {name} via {model}...")
    payload = json.dumps(
        {
            "model": model,
            "stream": True,
            "modalities": ["text", "audio"],
            "messages": [{"role": "user", "content": prompt}],
        }
    ).encode("utf-8")

    req = request.Request(
        "https://openrouter.ai/api/v1/chat/completions",
        data=payload,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://nako.bio",
            "X-Title": "Campus Nakobio Music Bank",
        },
        method="POST",
    )

    audio_chunks = []
    audio_format = "mp3"

    with request.urlopen(req, timeout=180) as resp:
        for raw_line in resp:
            line = raw_line.decode("utf-8", errors="ignore").strip()
            if not line.startswith("data:"):
                continue
            data_str = line[5:].strip()
            if data_str == "[DONE]":
                break
            try:
                chunk = json.loads(data_str)
            except json.JSONDecodeError:
                continue
            choices = chunk.get("choices") or []
            if not choices:
                continue
            delta = choices[0].get("delta") or {}
            audio = delta.get("audio")
            if isinstance(audio, dict):
                if audio.get("data"):
                    audio_chunks.append(base64.b64decode(audio["data"]))
                if audio.get("format"):
                    audio_format = audio["format"]

    if not audio_chunks:
        print(f"⚠️  Aucun flux audio reçu pour {name}")
        return

    raw_bytes = b"".join(audio_chunks)
    if audio_format in ("pcm16", "wav"):
        tmp_raw = MUSIC_DIR / f"{name}.raw"
        tmp_raw.write_bytes(raw_bytes)
        cmd = (
            ["ffmpeg", "-y", "-f", "s16le", "-ar", "24000", "-ac", "1", "-i", str(tmp_raw), str(out_mp3)]
            if audio_format == "pcm16"
            else ["ffmpeg", "-y", "-i", str(tmp_raw), str(out_mp3)]
        )
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        tmp_raw.unlink(missing_ok=True)
    else:
        out_mp3.write_bytes(raw_bytes)

    print(f"✅ Sauvegardé : {out_mp3.name} ({out_mp3.stat().st_size // 1024} Ko)")


def main():
    load_dotenv()
    api_key = os.environ.get("OPENROUTER_API_KEY")
    if not api_key:
        sys.exit("Erreur : OPENROUTER_API_KEY manquante.")

    MUSIC_DIR.mkdir(parents=True, exist_ok=True)
    model = os.environ.get("OPENROUTER_MUSIC_MODEL", "google/lyria-3-clip-preview")

    for name, prompt in TRACKS:
        try:
            generate_track(name, prompt, api_key, model)
        except Exception as e:
            print(f"❌ Erreur sur {name} : {e}")


if __name__ == "__main__":
    main()
