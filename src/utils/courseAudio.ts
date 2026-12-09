import fs from 'node:fs';
import path from 'node:path';

export interface CourseAudioPage {
  page_number: number;
  title: string;
  title_audio: string | null;
  body_audio: string | null;
  title_duration_s: number;
  pause_after_title_s: number;
  body_duration_s: number;
  pause_after_body_s: number;
  duration_s: number;
}

export interface CourseAudioManifest {
  id: string;
  lang: string;
  title: string;
  total_duration_s: number;
  pages: CourseAudioPage[];
}

/**
 * Charge le manifeste audio web (généré par scripts/video/sync_web_audio.py)
 * si des pistes studio existent pour ce cours et cette langue.
 */
export function getCourseAudioManifest(
  courseId: string,
  lang: string = 'fr'
): CourseAudioManifest | null {
  const candidates =
    lang === 'fr'
      ? [path.join(process.cwd(), 'public', 'audio', 'courses', courseId, 'manifest.json')]
      : [
          path.join(process.cwd(), 'public', 'audio', 'courses', `${courseId}.${lang}`, 'manifest.json'),
        ];

  for (const manifestPath of candidates) {
    try {
      if (fs.existsSync(manifestPath)) {
        const raw = fs.readFileSync(manifestPath, 'utf-8');
        const parsed = JSON.parse(raw) as CourseAudioManifest;
        if (parsed && Array.isArray(parsed.pages) && parsed.pages.length > 0) {
          return parsed;
        }
      }
    } catch {
      // Ignore malformed manifest and fall back gracefully
    }
  }

  return null;
}

export function formatAudioDuration(totalSeconds: number): string {
  const secs = Math.max(0, Math.round(totalSeconds));
  const mins = Math.floor(secs / 60);
  const rem = secs % 60;
  if (mins === 0) return `${rem} s`;
  if (rem === 0) return `${mins} min`;
  return `${mins} min ${rem.toString().padStart(2, '0')} s`;
}
