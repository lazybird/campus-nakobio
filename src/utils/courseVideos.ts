import courseVideosData from '../data/course_videos.json';

export interface CourseVideoInput {
  id?: string;
  videoId?: string;
  url?: string;
  title?: string;
  category?: 'cours' | 'pratique' | 'podcast' | string;
  channel?: string;
  lang?: string;
}

export interface CourseVideoItem extends CourseVideoInput {
  videoId: string;
  title: string;
  page_title: string;
  is_main: boolean;
}

/**
 * Extrait l'identifiant YouTube (11 caractères en général) depuis un id, videoId ou une URL YouTube.
 */
export function extractYouTubeId(item: CourseVideoInput): string | null {
  if (item.videoId && typeof item.videoId === 'string') {
    return item.videoId.trim();
  }
  if (item.id && typeof item.id === 'string' && !item.id.includes('/')) {
    return item.id.trim();
  }
  const url = item.url?.trim();
  if (!url) return null;

  try {
    const parsed = new URL(url);
    if (parsed.hostname.includes('youtu.be')) {
      const id = parsed.pathname.replace(/^\/+/, '').split('/')[0];
      return id || null;
    }
    if (parsed.searchParams.has('v')) {
      return parsed.searchParams.get('v');
    }
    const pathMatch = parsed.pathname.match(/\/(?:embed|shorts|live)\/([^/?#]+)/);
    if (pathMatch?.[1]) {
      return pathMatch[1];
    }
  } catch {
    // Fallback simple si l'URL n'est pas absolue
    if (url.includes('v=')) {
      return url.split('v=')[1].split('&')[0];
    }
    const last = url.split('/').pop()?.split('?')[0];
    return last || null;
  }

  return null;
}

function normalizeMediaList(mediaData: unknown): CourseVideoInput[] {
  if (!mediaData) return [];
  if (Array.isArray(mediaData)) return mediaData as CourseVideoInput[];
  if (typeof mediaData === 'object') return [mediaData as CourseVideoInput];
  return [];
}

/**
 * Retourne la liste consolidée des vidéos associées à un cours (module),
 * indépendamment de la langue de la page.
 *
 * Priorité :
 * 1. Registre central `src/data/course_videos.json` (indexé par `courseId`)
 * 2. Champ historique `course.media` (fusionné sans doublon sur `videoId`)
 */
export function getCourseVideos(
  courseId: string,
  courseTitle: string,
  legacyMedia?: unknown
): CourseVideoItem[] {
  const registry = (courseVideosData as { courses?: Record<string, CourseVideoInput[]> }).courses || {};
  const centralList = normalizeMediaList(registry[courseId]);
  const legacyList = normalizeMediaList(legacyMedia);

  const seen = new Set<string>();
  const result: CourseVideoItem[] = [];

  for (const raw of [...centralList, ...legacyList]) {
    const videoId = extractYouTubeId(raw);
    if (!videoId || seen.has(videoId)) continue;
    seen.add(videoId);

    result.push({
      ...raw,
      videoId,
      title: raw.title || courseTitle,
      page_title: courseTitle,
      is_main: true,
    });
  }

  return result;
}
