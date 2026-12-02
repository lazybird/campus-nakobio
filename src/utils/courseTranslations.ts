import fs from 'node:fs';
import path from 'node:path';
import { SUPPORTED_LANGUAGES, DEFAULT_LANGUAGE, type LanguageConfig } from './languages';

export interface CourseData {
  id: string;
  course_code?: string;
  title: string;
  category?: string;
  summary?: string;
  total_pages?: number;
  pages: Array<{
    page_number: number;
    title: string;
    text: string;
    illustration_description?: string;
    image?: string;
  }>;
}

export interface AvailableTranslation {
  lang: string;
  config: LanguageConfig;
  url: string;
  courseCode: string;
  title: string;
  pdfFileName: string;
  pdfUrl: string;
}

/**
 * Nettoie une chaîne pour en faire un slug sûr tout en préservant le N'ko et les lettres accentuées
 */
export function slugify(text: string): string {
  return text
    .normalize('NFKD')
    .replace(/[^\p{L}\p{N}\s-]/gu, '')
    .trim()
    .replace(/[-\s]+/g, '-');
}

export const LANG_FILE_CODES: Record<string, string> = {
  fr: 'fr',
  en: 'en',
  de: 'de',
  'bm-latn': 'bm',
  'bm-nko': 'nko'
};

export const PRINT_TOC_LABELS: Record<string, string> = {
  fr: 'SOMMAIRE',
  en: 'CONTENTS',
  de: 'INHALTSVERZEICHNIS',
  'bm-latn': 'KƆNƆKOW',
  'bm-nko': 'ߞߣߐߘߐߝߋ߲'
};

export const BRAND_SLOGAN_LABELS: Record<string, string> = {
  fr: 'Apprendre, Cultiver, Partager.',
  en: 'Learn, Grow, Share.',
  de: 'Lernen, Anbauen, Teilen.',
  'bm-latn': 'Kalanden, Sɛnɛ, Tilalen.',
  'bm-nko': 'ߞߊ߬ߙߊ߲ ߸ ߛߣߍ߬ߞߍ ߸ ߕߟߊߟߌ'
};

export const CURSUS_TITLE_LABELS: Record<string, Record<string, string>> = {
  maraichage: {
    fr: 'Formation : Maraîchage bio-intensif en sol vivant',
    en: 'Training: Bio-intensive market gardening in living soil',
    de: 'Ausbildung: Biologisch-intensiver Gemüseanbau auf lebendigem Boden',
    'bm-latn': 'Kalan: Nàkɔ siko dugu balolen kan',
    'bm-nko': 'ߞߊ߬ߙߊ߲ : ߣߊߞߐ ߓߌߟߊߢߐ߲߯ߡߊ ߘߎ߰ߞߟߏ ߓߊߟߏߣߍ߲ ߡߊ߬'
  },
  semences: {
    fr: 'Formation : Production de semences paysannes',
    en: 'Training: Farmer seed production',
    de: 'Ausbildung: Bäuerliche Saatgutvermehrung',
    'bm-latn': 'Kalan: Bamanandenw ka siko labɛn',
    'bm-nko': 'ߞߊ߬ߙߊ߲ : ߓߘߍߞߍߘߋ߲ ߛߎߡߊ ߟߊߘߊ߲'
  },
  constructions: {
    fr: 'Formation : Constructions & Infrastructures Écologiques',
    en: 'Training: Ecological Constructions & Infrastructures',
    de: 'Ausbildung: Ökologisches Bauen & Infrastrukturen',
    'bm-latn': 'Kalan: Bɔgɔso ni sɛnɛkɛ-yɔrɔw jɔli',
    'bm-nko': 'ߞߊ߬ߙߊ߲ : ߓߐ߱ߛߏ ߣߌ߫ ߛߣߍ߬ߞߍ߬ߦߙߐ ߟߎ߬ ߟߐ߬ߟߌ'
  }
};

/**
 * Calcule le nom de fichier PDF clair, indexé par code langue et code cours :
 * Format : [code-lang]_[code-cours]_[nom-cours-dans-la-langue].pdf
 * Exemples :
 *   fr_S2.14_Produire-ses-semences-de-Carotte.pdf
 *   nko_S2.14_ߞߊߙߐߕߌ-ߞߦߐ-ߟߊߓߐ-ߢߊ.pdf
 *   bm_S2.14_Karɔti-kison-laseginnikow.pdf
 */
export function buildPdfFileName(cursusName: string, courseCode: string, title: string, lang: string): string {
  const langCode = LANG_FILE_CODES[lang] || lang;
  const cleanCode = courseCode.replace(/[^a-zA-Z0-9.-]/g, '');
  const cleanTitle = slugify(title) || 'cours';
  return `${langCode}_${cleanCode}_${cleanTitle}.pdf`;
}

/**
 * Charge les traductions disponibles pour un cours donné
 */
export function getAvailableTranslations(dataDir: string, courseId: string, basePath: string): AvailableTranslation[] {
  const translations: AvailableTranslation[] = [];
  const cursusName = basePath.includes('constructions')
    ? 'constructions'
    : basePath.includes('maraichage')
      ? 'maraichage'
      : 'semences';

  // Vérifier la version par défaut (ex: b14_carotte.json)
  const defaultPath = path.join(dataDir, `${courseId}.json`);
  if (fs.existsSync(defaultPath)) {
    try {
      const content: CourseData = JSON.parse(fs.readFileSync(defaultPath, 'utf-8'));
      const courseCode = content.course_code || courseId.split('_')[0].toUpperCase();
      const title = content.title || courseId;
      const pdfFileName = buildPdfFileName(cursusName, courseCode, title, DEFAULT_LANGUAGE);
      translations.push({
        lang: DEFAULT_LANGUAGE,
        config: SUPPORTED_LANGUAGES[DEFAULT_LANGUAGE],
        url: `${basePath}/${courseId}`,
        courseCode,
        title,
        pdfFileName,
        pdfUrl: `/pdf/${cursusName}/${pdfFileName}`
      });
    } catch (e) {
      // Fallback
    }
  }

  // Vérifier les variantes linguistiques (ex: b14_carotte.en.json, b14_carotte.bm-nko.json)
  for (const [langCode, config] of Object.entries(SUPPORTED_LANGUAGES)) {
    if (langCode === DEFAULT_LANGUAGE) continue;
    const langFilePath = path.join(dataDir, `${courseId}.${langCode}.json`);
    if (fs.existsSync(langFilePath)) {
      try {
        const content: CourseData = JSON.parse(fs.readFileSync(langFilePath, 'utf-8'));
        const courseCode = content.course_code || courseId.split('_')[0].toUpperCase();
        const title = content.title || courseId;
        const pdfFileName = buildPdfFileName(cursusName, courseCode, title, langCode);
        translations.push({
          lang: langCode,
          config,
          url: `${basePath}/${courseId}/${langCode}`,
          courseCode,
          title,
          pdfFileName,
          pdfUrl: `/pdf/${cursusName}/${pdfFileName}`
        });
      } catch (e) {
        // Fallback
      }
    }
  }

  return translations;
}
