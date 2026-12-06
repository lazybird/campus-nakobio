import React from "react";
import { AbsoluteFill, Img, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { THEME } from "../theme";

interface IntroProps {
  title: string;
  category: string;
  summary: string;
}

export const Intro: React.FC<IntroProps> = ({ title, category, summary }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const badgeProgress = spring({ frame, fps, config: { damping: 18 } });
  const titleProgress = spring({ frame: frame - 12, fps, config: { damping: 16 } });
  const summaryOpacity = interpolate(frame, [28, 48], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const lineScale = interpolate(frame, [18, 42], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });

  return (
    <AbsoluteFill
      style={{
        backgroundColor: THEME.colors.primaryDark,
        color: THEME.colors.inkInverted,
        display: "flex",
        flexDirection: "column",
        justifyContent: "center",
        alignItems: "center",
        padding: "0 140px",
        textAlign: "center",
        fontFamily: THEME.fonts.sans,
      }}
    >
      {/* Liseré décoratif haut */}
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          right: 0,
          height: 10,
          background: `linear-gradient(90deg, ${THEME.colors.primary}, ${THEME.colors.accent}, ${THEME.colors.secondary})`,
        }}
      />

      {/* Logo Nakôbio */}
      <div
        style={{
          opacity: badgeProgress,
          transform: `scale(${0.9 + 0.1 * badgeProgress})`,
          backgroundColor: THEME.colors.surface,
          padding: "16px 32px",
          borderRadius: 18,
          boxShadow: "0 12px 32px rgba(0, 0, 0, 0.25)",
          marginBottom: 28,
        }}
      >
        <Img
          src={staticFile("brand/nakobio-logo.svg")}
          style={{ height: 64, width: "auto", display: "block" }}
        />
      </div>

      {/* Marque Nakôbio */}
      <div
        style={{
          opacity: badgeProgress,
          transform: `translateY(${(1 - badgeProgress) * 20}px)`,
          display: "inline-flex",
          alignItems: "center",
          gap: 14,
          padding: "10px 26px",
          borderRadius: 999,
          backgroundColor: "rgba(255, 253, 246, 0.1)",
          border: `1px solid rgba(224, 160, 48, 0.45)`,
          color: THEME.colors.accent,
          fontSize: 22,
          fontWeight: 700,
          letterSpacing: "0.1em",
          textTransform: "uppercase",
          marginBottom: 36,
        }}
      >
        <span>Production de Semences Paysannes</span>
        <span style={{ opacity: 0.4 }}>•</span>
        <span>{category}</span>
      </div>

      {/* Titre du cours */}
      <h1
        style={{
          fontFamily: THEME.fonts.serif,
          fontSize: 78,
          fontWeight: 700,
          lineHeight: 1.15,
          margin: 0,
          maxWidth: 1400,
          opacity: titleProgress,
          transform: `translateY(${(1 - titleProgress) * 28}px)`,
        }}
      >
        {title}
      </h1>

      {/* Séparateur doré */}
      <div
        style={{
          width: 140,
          height: 4,
          borderRadius: 2,
          backgroundColor: THEME.colors.accent,
          margin: "36px 0",
          transform: `scaleX(${lineScale})`,
        }}
      />

      {/* Résumé */}
      <p
        style={{
          fontSize: 28,
          lineHeight: 1.55,
          maxWidth: 1120,
          color: "rgba(255, 253, 246, 0.85)",
          opacity: summaryOpacity,
          margin: 0,
          fontWeight: 500,
        }}
      >
        {summary}
      </p>

      {/* Mention bas de page */}
      <div
        style={{
          position: "absolute",
          bottom: 48,
          fontSize: 20,
          letterSpacing: "0.06em",
          color: "rgba(255, 253, 246, 0.55)",
          fontWeight: 600,
        }}
      >
        FORMATION PRODUCTION DE SEMENCES — ASSOCIATION NAKÔBIO
      </div>
    </AbsoluteFill>
  );
};
