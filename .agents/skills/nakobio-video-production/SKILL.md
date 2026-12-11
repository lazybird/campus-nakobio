---
name: nakobio-video-production
description: Recette complète et automatisée pour produire les vidéos YouTube 1080p des cours du Campus Nakôbio (audit & ponctuation orale, voix off ElevenLabs v4 via OpenRouter, banque musicale Lyria 3 avec ducking, rendu Remotion, sous-titres SRT et chapitres YouTube).
---

# Pipeline de Production Vidéo — Campus Nakôbio

Ce skill documente la recette standard pour transformer n'importe quel cours JSON (`src/data/*.json`) en vidéo YouTube 1080p professionnelle aux couleurs de l'association Nakôbio.

## Principes fondamentaux

1. **Single Source of Truth** : le fichier JSON du cours (`src/data/<id>.json`) est la source unique. Le texte affiché à l'écran et le texte lu par la voix off sont **strictement identiques**. Si une formulation ne sonne pas naturelle à l'oral, on corrige le JSON source.
2. **Double voix ElevenLabs v4 (via OpenRouter `POST https://openrouter.ai/api/v1/audio/speech`)** :
   - **Voix Titres (Homme)** : `Guillaume` (`ohItIVrXTBI80RrUECOD`) — validé, natif français de France, naturel et fluide.
   - **Voix Narration (Femme)** : `Mimi` (`Y54PWsHC8udAjARe8URQ`) — validée, native français de France, naturelle et sans accent.
   - Modèle par défaut : `elevenlabs/eleven-v4` (~80 \$ / M caractères ≈ 0,85 \$ / cours).
   - Mode prototype gratuit : `--provider edge` (Microsoft Edge Neural TTS, 0 \$).
3. **Habillage visuel Remotion (`video/`)** :
   - Charte synchronisée avec `src/styles/design-system/tokens.css` (`#FFFDF6`, `#2F4A34`, `#C86832`, `#E0A030`, *Playfair Display* & *Quicksand*).
   - Logo officiel `video/public/brand/nakobio-logo.svg` dans l'Intro, l'Outro et l'angle supérieur gauche des diapositives.
   - Intro : label *« Production de Semences Paysannes »* + catégorie + titre + résumé.
   - Outro épurée : logo + *« Merci d'avoir suivi ce cours ! »* + `nako.bio`.
4. **Musique de fond non-répétitive** :
   - Banque de pistes originales libres de droits dans `video/public/audio/music/` (générées via `google/lyria-3-clip-preview` sur OpenRouter).
   - Playlist rotative en fondu croisé (2 s) dans `video/src/LessonVideo.tsx` : pistes joyeuses et entraînantes (`07`, `08`, `09`, `05`).
   - Ducking automatique : `26 %` sur l'Intro → descente douce sur 2,5 s jusqu'à `3,2 %` sous la narration → remontée à `24 %` sur l'Outro puis fade-out.

## Règles de ponctuation & lexique oral (`scripts/video/prepare_oral_punctuation.py`)

Exécuter **avant** toute génération audio :
- Supprime le HTML brut (`<p>`, `<ul>`, `<li>`, `<div>`) et les emojis.
- Corrige les mots tout en MAJUSCULES (hors sigles connus) pour éviter qu'ils soient épelés.
- Ajoute des points de respiration en fin d'items d'inventaire.
- Remplace les points d'exclamation (`!`) par des points simples (`.`) pour éviter l'excès d'enthousiasme en TTS.
- Applique le dictionnaire `ORAL_LEXICON_REPLACEMENTS` (ex. `resemer` → `semer de nouveau`).
- Convertit les listes numérotées courtes (2 à 4 éléments) en adverbes ordinaux : `Premièrement,`, `Deuxièmement,`, ..., et **`Enfin,`** pour le dernier élément dès qu'il y a plus de 2 éléments.
- Option `--llm` : passe chirurgicale (ponctuation uniquement) via OpenRouter (`openai/gpt-4o-mini`).

## Routine de production (3 commandes)

```bash
# 1. Préparer la ponctuation orale dans le JSON source
python3 scripts/video/prepare_oral_punctuation.py src/data/<lesson_id>.json --llm --apply

# 2. Générer les voix off (ElevenLabs v4 via OpenRouter), manifeste, SRT et chapitres YouTube
python3 scripts/video/generate_audio.py src/data/<lesson_id>.json --provider openrouter

# 3. Rendre la vidéo 1080p H.264
cd video && npx remotion render src/index.ts LessonVideo out/<lesson_id>.mp4 --props=public/courses/<lesson_id>/manifest.json
```

## Fichiers clés

- `scripts/video/audit_oral_text.py` : diagnostic rapide des points d'attention oraux.
- `scripts/video/prepare_oral_punctuation.py` : rectification automatique + LLM de la ponctuation.
- `scripts/video/generate_audio.py` : génération audio multi-fournisseurs (`openrouter`, `elevenlabs`, `openai`, `edge`) + `manifest.json` + `subtitles.srt` + `youtube_chapters.txt`.
- `scripts/video/generate_music_bank.py` : génération de pistes musicales originales via Lyria 3.
- `video/src/LessonVideo.tsx`, `Intro.tsx`, `Slide.tsx`, `Outro.tsx` : composants Remotion.
