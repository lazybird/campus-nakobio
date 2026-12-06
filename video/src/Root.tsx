import React from "react";
import { Composition } from "remotion";
import { LessonVideo } from "./LessonVideo";
import type { LessonManifest } from "./types";
import pilotManifest from "../public/courses/a1_cest_quoi_une_graine/manifest.json";

const defaultManifest = pilotManifest as LessonManifest;

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="LessonVideo"
      component={LessonVideo}
      durationInFrames={Math.ceil(defaultManifest.total_duration_s * defaultManifest.fps)}
      fps={defaultManifest.fps}
      width={defaultManifest.width}
      height={defaultManifest.height}
      defaultProps={defaultManifest}
      calculateMetadata={({ props }) => {
        const m = props as LessonManifest;
        const totalFrames =
          Math.ceil(m.intro_duration_s * m.fps) +
          m.pages.reduce((acc, p) => acc + Math.max(m.fps, Math.ceil(p.duration_s * m.fps)), 0) +
          Math.ceil(m.outro_duration_s * m.fps);
        return {
          durationInFrames: totalFrames,
          fps: m.fps,
          width: m.width,
          height: m.height,
        };
      }}
    />
  );
};
