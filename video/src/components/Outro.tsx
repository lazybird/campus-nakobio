import React from "react";
import { AbsoluteFill, Img, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { THEME } from "../theme";

interface OutroProps {
  lessonTitle: string;
}

export const Outro: React.FC<OutroProps> = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const cardSpring = spring({ frame, fps, config: { damping: 16 } });
  const subOpacity = interpolate(frame, [18, 36], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });

  return (
    <AbsoluteFill
      style={{
        backgroundColor: THEME.colors.primaryDark,
        color: THEME.colors.inkInverted,
        fontFamily: THEME.fonts.sans,
        display: "flex",
        flexDirection: "column",
        justifyContent: "center",
        alignItems: "center",
        textAlign: "center",
        padding: "0 160px",
      }}
    >
      <div
        style={{
          opacity: cardSpring,
          transform: `scale(${0.92 + 0.08 * cardSpring})`,
          padding: "56px 96px",
          borderRadius: 24,
          backgroundColor: "rgba(255, 253, 246, 0.06)",
          border: `1px solid rgba(224, 160, 48, 0.35)`,
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          gap: 28,
        }}
      >
        <div
          style={{
            backgroundColor: THEME.colors.surface,
            padding: "16px 34px",
            borderRadius: 16,
          }}
        >
          <Img
            src={staticFile("brand/nakobio-logo.svg")}
            style={{ height: 64, width: "auto", display: "block" }}
          />
        </div>

        <h2
          style={{
            fontFamily: THEME.fonts.serif,
            fontSize: 58,
            fontWeight: 700,
            margin: 0,
            lineHeight: 1.2,
          }}
        >
          Merci d'avoir suivi ce cours !
        </h2>

        <div
          style={{
            opacity: subOpacity,
            display: "inline-block",
            padding: "14px 40px",
            borderRadius: 999,
            backgroundColor: THEME.colors.secondary,
            color: THEME.colors.inkInverted,
            fontSize: 24,
            fontWeight: 700,
            letterSpacing: "0.02em",
          }}
        >
          nako.bio
        </div>
      </div>
    </AbsoluteFill>
  );
};
