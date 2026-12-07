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

  // Léger mouvement organique sans jamais rogner l'illustration
  const subtleScale = interpolate(frame, [0, durationInFrames], [1.0, 1.025], {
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

  const totalChars = page.text.length;
  const textFontSize = totalChars > 380 ? 22 : totalChars > 240 ? 25 : 28;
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

      {/* En-tête compact avec logo Nakôbio */}
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          padding: "16px 56px 12px",
          borderBottom: `1px solid ${THEME.colors.border}`,
          backgroundColor: THEME.colors.surface,
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 18 }}>
          <Img
            src={staticFile("brand/nakobio-logo.svg")}
            style={{ height: 36, width: "auto", display: "block" }}
          />
          <div
            style={{
              width: 1,
              height: 24,
              backgroundColor: THEME.colors.border,
            }}
          />
          <span
            style={{
              fontSize: 20,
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
            fontSize: 18,
            fontWeight: 700,
            color: THEME.colors.inkFaint,
            backgroundColor: THEME.colors.surfaceSunken,
            padding: "5px 16px",
            borderRadius: 999,
          }}
        >
          Page {page.page_number} / {totalPages}
        </div>
      </div>

      {/* Corps vertical fidèle au Campus : Titre + Grande illustration 0% recadrage + Bandeau texte */}
      <div
        style={{
          flex: 1,
          minHeight: 0,
          display: "flex",
          flexDirection: "column",
          padding: "20px 56px 24px",
          gap: 18,
        }}
      >
        {/* Titre de la diapositive */}
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            gap: 16,
            opacity: titleSpring,
            transform: `translateY(${(1 - titleSpring) * 12}px)`,
          }}
        >
          <div
            style={{
              width: 36,
              height: 4,
              borderRadius: 2,
              backgroundColor: THEME.colors.secondary,
              flexShrink: 0,
            }}
          />
          <h2
            style={{
              fontFamily: THEME.fonts.serif,
              fontSize: 40,
              fontWeight: 700,
              lineHeight: 1.15,
              color: THEME.colors.primary,
              margin: 0,
              textAlign: "center",
            }}
          >
            {page.title}
          </h2>
          <div
            style={{
              width: 36,
              height: 4,
              borderRadius: 2,
              backgroundColor: THEME.colors.secondary,
              flexShrink: 0,
            }}
          />
        </div>

        {/* Illustration panoramique (0% recadrage) */}
        <div
          style={{
            flex: 1,
            minHeight: 0,
            borderRadius: 18,
            overflow: "hidden",
            backgroundColor: THEME.colors.surfaceCard,
            boxShadow: "0 10px 28px rgba(27, 35, 24, 0.08)",
            border: `1px solid ${THEME.colors.border}`,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            padding: 12,
          }}
        >
          {page.image ? (
            <Img
              src={staticFile(page.image)}
              style={{
                maxWidth: "100%",
                maxHeight: "100%",
                width: "100%",
                height: "100%",
                objectFit: "contain",
                transform: `scale(${subtleScale})`,
              }}
            />
          ) : null}
        </div>

        {/* Bandeau texte exact en bas */}
        <div
          style={{
            backgroundColor: THEME.colors.surfaceCard,
            borderRadius: 16,
            border: `1px solid ${THEME.colors.border}`,
            borderLeft: `6px solid ${THEME.colors.secondary}`,
            padding: "20px 36px",
            boxShadow: "0 4px 16px rgba(27, 35, 24, 0.05)",
            opacity: bodyOpacity,
            display: "flex",
            flexDirection: "column",
            gap: paragraphs.length > 4 ? 8 : 12,
          }}
        >
          {paragraphs.map((p, idx) => (
            <p
              key={idx}
              style={{
                fontSize: textFontSize,
                lineHeight: 1.42,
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
