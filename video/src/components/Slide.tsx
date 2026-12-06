import React from "react";
import {
  AbsoluteFill,
  Audio,
  Img,
  Sequence,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { THEME } from "../theme";
import type { ManifestPage } from "../types";

interface SlideProps {
  page: ManifestPage;
  totalPages: number;
  lessonTitle: string;
}

export const Slide: React.FC<SlideProps> = ({ page, totalPages, lessonTitle }) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();

  const titleFrames = Math.ceil(page.title_duration_s * fps);
  const pauseAfterTitleFrames = Math.ceil(page.pause_after_title_s * fps);
  const bodyStartFrame = titleFrames + pauseAfterTitleFrames;

  // Effet Ken Burns subtil sur l'illustration aquarelle
  const kenBurnsScale = interpolate(frame, [0, durationInFrames], [1.0, 1.06], {
    extrapolateRight: "clamp",
  });

  const titleSpring = spring({ frame, fps, config: { damping: 18 } });
  const bodyOpacity = interpolate(frame, [bodyStartFrame - 6, bodyStartFrame + 12], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const paragraphs = page.text
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean);

  const progressPct = (page.page_number / totalPages) * 100;

  return (
    <AbsoluteFill
      style={{
        backgroundColor: THEME.colors.surface,
        color: THEME.colors.ink,
        fontFamily: THEME.fonts.sans,
        display: "flex",
        flexDirection: "column",
      }}
    >
      {/* Audio Voix 1 : Titre */}
      {page.title_audio && (
        <Sequence from={0} durationInFrames={Math.max(1, titleFrames + 10)}>
          <Audio src={staticFile(page.title_audio)} />
        </Sequence>
      )}

      {/* Audio Voix 2 : Narration principale */}
      {page.body_audio && (
        <Sequence from={bodyStartFrame}>
          <Audio src={staticFile(page.body_audio)} />
        </Sequence>
      )}

      {/* En-tête discret avec logo Nakôbio */}
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          padding: "22px 64px 16px",
          borderBottom: `1px solid ${THEME.colors.border}`,
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 20 }}>
          <Img
            src={staticFile("brand/nakobio-logo.svg")}
            style={{ height: 40, width: "auto", display: "block" }}
          />
          <div
            style={{
              width: 1,
              height: 28,
              backgroundColor: THEME.colors.border,
            }}
          />
          <span
            style={{
              fontSize: 22,
              fontWeight: 700,
              color: THEME.colors.primary,
              letterSpacing: "0.02em",
            }}
          >
            {lessonTitle}
          </span>
        </div>
        <div
          style={{
            fontSize: 20,
            fontWeight: 700,
            color: THEME.colors.inkFaint,
            backgroundColor: THEME.colors.surfaceSunken,
            padding: "6px 18px",
            borderRadius: 999,
          }}
        >
          Page {page.page_number} / {totalPages}
        </div>
      </div>

      {/* Corps en 2 colonnes : Illustration (gauche) + Texte exact (droite) */}
      <div
        style={{
          flex: 1,
          display: "flex",
          gap: 56,
          padding: "44px 64px 52px",
          alignItems: "center",
        }}
      >
        {/* Illustration aquarelle */}
        <div
          style={{
            flex: "0 0 48%",
            height: "100%",
            borderRadius: 20,
            overflow: "hidden",
            backgroundColor: THEME.colors.surfaceCard,
            boxShadow: "0 14px 36px rgba(27, 35, 24, 0.10)",
            border: `1px solid ${THEME.colors.border}`,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
          }}
        >
          {page.image ? (
            <Img
              src={staticFile(page.image)}
              style={{
                width: "100%",
                height: "100%",
                objectFit: "cover",
                transform: `scale(${kenBurnsScale})`,
              }}
            />
          ) : null}
        </div>

        {/* Contenu texte */}
        <div
          style={{
            flex: 1,
            display: "flex",
            flexDirection: "column",
            justifyContent: "center",
            gap: 28,
          }}
        >
          <h2
            style={{
              fontFamily: THEME.fonts.serif,
              fontSize: 48,
              fontWeight: 700,
              lineHeight: 1.2,
              color: THEME.colors.primary,
              margin: 0,
              opacity: titleSpring,
              transform: `translateY(${(1 - titleSpring) * 18}px)`,
            }}
          >
            {page.title}
          </h2>

          <div
            style={{
              width: 84,
              height: 4,
              borderRadius: 2,
              backgroundColor: THEME.colors.secondary,
            }}
          />

          <div
            style={{
              display: "flex",
              flexDirection: "column",
              gap: 18,
              opacity: bodyOpacity,
            }}
          >
            {paragraphs.map((p, idx) => (
              <p
                key={idx}
                style={{
                  fontSize: paragraphs.length > 5 ? 25 : 29,
                  lineHeight: 1.55,
                  color: THEME.colors.ink,
                  margin: 0,
                  fontWeight: 500,
                }}
              >
                {p}
              </p>
            ))}
          </div>
        </div>
      </div>

      {/* Barre de progression en bas */}
      <div
        style={{
          height: 8,
          width: "100%",
          backgroundColor: THEME.colors.surfaceSunken,
        }}
      >
        <div
          style={{
            height: "100%",
            width: `${progressPct}%`,
            backgroundColor: THEME.colors.primary,
          }}
        />
      </div>
    </AbsoluteFill>
  );
};
