import React from "react";
import { AbsoluteFill, Audio, Sequence, Series, interpolate, staticFile, useVideoConfig } from "remotion";
import { Intro } from "./components/Intro";
import { Outro } from "./components/Outro";
import { Slide } from "./components/Slide";
import type { LessonManifest } from "./types";

// Playlist variée (évite la répétition d'un seul clip court sur 7+ minutes)
const DEFAULT_PLAYLIST = [
  { src: "audio/music/07_rythme_kora_dynamique.mp3", durationS: 30 },
  { src: "audio/music/08_guitare_afro_optimiste.mp3", durationS: 30 },
  { src: "audio/music/09_balafon_recolte_entrainant.mp3", durationS: 30 },
  { src: "audio/music/05_jingle_nakobio_intro_outro.mp3", durationS: 30 },
];

export const LessonVideo: React.FC<LessonManifest> = (manifest) => {
  const { fps } = manifest;
  const { durationInFrames } = useVideoConfig();
  const introFrames = Math.ceil(manifest.intro_duration_s * fps);
  const outroFrames = Math.ceil(manifest.outro_duration_s * fps);
  const outroStartFrame = Math.max(introFrames, durationInFrames - outroFrames);

  // Construit les segments de playlist sur toute la durée de la narration avec fondu croisé (2s)
  const crossfadeFrames = fps * 2;
  const segments: Array<{ src: string; from: number; durationInFrames: number }> = [];
  let cursor = 0;
  let idx = 0;
  while (cursor < durationInFrames) {
    const track = DEFAULT_PLAYLIST[idx % DEFAULT_PLAYLIST.length];
    const segDur = Math.min(Math.ceil(track.durationS * fps), durationInFrames - cursor);
    segments.push({ src: track.src, from: cursor, durationInFrames: segDur });
    cursor += Math.max(fps, segDur - crossfadeFrames);
    idx += 1;
  }

  // Enveloppe globale du volume : présent sur Intro/Outro, très discret (3.2 %) sous la voix
  const globalMusicEnvelope = (globalFrame: number) => {
    if (globalFrame < fps * 1.5) {
      return interpolate(globalFrame, [0, fps * 1.5], [0, 0.26], { extrapolateRight: "clamp" });
    }
    if (globalFrame < introFrames + fps * 2.5) {
      return interpolate(globalFrame, [introFrames - fps * 0.5, introFrames + fps * 2.5], [0.26, 0.032], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
      });
    }
    if (globalFrame >= outroStartFrame - fps) {
      if (globalFrame > durationInFrames - fps * 1.5) {
        return interpolate(globalFrame, [durationInFrames - fps * 1.5, durationInFrames], [0.24, 0], {
          extrapolateLeft: "clamp",
          extrapolateRight: "clamp",
        });
      }
      return interpolate(globalFrame, [outroStartFrame - fps, outroStartFrame + fps], [0.032, 0.24], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
      });
    }
    return 0.032;
  };

  return (
    <AbsoluteFill>
      {/* Playlist musicale multi-pistes avec fondus croisés et ducking doux */}
      {segments.map((seg, i) => (
        <Sequence key={i} from={seg.from} durationInFrames={seg.durationInFrames}>
          <Audio
            src={staticFile(seg.src)}
            volume={(localFrame) => {
              const globalFrame = seg.from + localFrame;
              const env = globalMusicEnvelope(globalFrame);
              const fadeIn = i === 0 ? 1 : interpolate(localFrame, [0, crossfadeFrames], [0, 1], { extrapolateRight: "clamp" });
              const fadeOut = interpolate(
                localFrame,
                [seg.durationInFrames - crossfadeFrames, seg.durationInFrames],
                [1, 0],
                { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
              );
              return env * fadeIn * fadeOut;
            }}
          />
        </Sequence>
      ))}

      <Series>
        <Series.Sequence durationInFrames={introFrames}>
          <Intro title={manifest.title} category={manifest.category} summary={manifest.summary} />
        </Series.Sequence>

        {manifest.pages.map((page) => {
          const slideFrames = Math.max(fps, Math.ceil(page.duration_s * fps));
          return (
            <Series.Sequence key={page.page_number} durationInFrames={slideFrames}>
              <Slide page={page} totalPages={manifest.pages.length} lessonTitle={manifest.title} />
            </Series.Sequence>
          );
        })}

        <Series.Sequence durationInFrames={outroFrames}>
          <Outro lessonTitle={manifest.title} />
        </Series.Sequence>
      </Series>
    </AbsoluteFill>
  );
};
