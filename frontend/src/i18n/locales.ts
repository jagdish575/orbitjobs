export const locales = [
  "en", "hi", "es", "fr", "de", "pt", "ar", "zh-CN", "zh-TW", "ja", "ko", "it", "nl", "ru",
  "tr", "id", "vi", "th", "bn", "ur", "mr", "ta", "te", "gu", "pa", "pl", "sv", "da", "nb", "uk",
] as const;

export type Locale = (typeof locales)[number];
export const defaultLocale: Locale = "en";
export const rtlLocales: readonly Locale[] = ["ar", "ur"];

export const localeNames: Record<Locale, string> = {
  en: "English", hi: "हिन्दी", es: "Español", fr: "Français", de: "Deutsch", pt: "Português",
  ar: "العربية", "zh-CN": "简体中文", "zh-TW": "繁體中文", ja: "日本語", ko: "한국어",
  it: "Italiano", nl: "Nederlands", ru: "Русский", tr: "Türkçe", id: "Bahasa Indonesia",
  vi: "Tiếng Việt", th: "ไทย", bn: "বাংলা", ur: "اردو", mr: "मराठी", ta: "தமிழ்",
  te: "తెలుగు", gu: "ગુજરાતી", pa: "ਪੰਜਾਬੀ", pl: "Polski", sv: "Svenska", da: "Dansk",
  nb: "Norsk bokmål", uk: "Українська",
};

export function isLocale(value: string | undefined | null): value is Locale {
  return !!value && (locales as readonly string[]).includes(value);
}

export function dirFor(locale: Locale): "rtl" | "ltr" {
  return rtlLocales.includes(locale) ? "rtl" : "ltr";
}
