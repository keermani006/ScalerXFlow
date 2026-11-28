import { en, type TranslationKeys } from './languages/en';
import { te } from './languages/te';
import { hi } from './languages/hi';

export type LanguageCode = 'en' | 'te' | 'hi';

export const SUPPORTED_LANGUAGES: Record<LanguageCode, { label: string; nativeLabel: string }> = {
  en: { label: 'English', nativeLabel: 'English' },
  te: { label: 'Telugu', nativeLabel: 'తెలుగు' },
  hi: { label: 'Hindi', nativeLabel: 'हिन्दी' },
};

const DICTIONARIES: Record<LanguageCode, TranslationKeys> = {
  en,
  te,
  hi,
};

export function getTranslations(lang: LanguageCode): TranslationKeys {
  return DICTIONARIES[lang] || en;
}

export function normalizeLanguageCode(code?: string | null): LanguageCode {
  if (!code) return 'en';
  const short = code.trim().toLowerCase().split('-')[0];
  if (short === 'te' || short === 'hi' || short === 'en') {
    return short;
  }
  return 'en';
}

