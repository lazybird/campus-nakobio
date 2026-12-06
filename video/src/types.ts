export interface ManifestPage {
  page_number: number;
  title: string;
  text: string;
  image: string;
  title_audio: string | null;
  body_audio: string | null;
  title_duration_s: number;
  pause_after_title_s: number;
  body_duration_s: number;
  pause_after_body_s: number;
  duration_s: number;
}

export interface LessonManifest {
  id: string;
  title: string;
  category: string;
  summary: string;
  fps: number;
  width: number;
  height: number;
  intro_duration_s: number;
  outro_duration_s: number;
  total_duration_s: number;
  background_music?: string;
  pages: ManifestPage[];
}
