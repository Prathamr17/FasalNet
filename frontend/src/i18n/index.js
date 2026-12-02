// i18n/index.js – application-wide language setup
import i18n from "i18next";
import { initReactI18next } from "react-i18next";
import en from "./en.json";
import hi from "./hi.json";
import mr from "./mr.json";

export const SUPPORTED_LANGUAGES = ["en", "hi", "mr"];

export function normalizeLang(raw) {
  if (!raw || typeof raw !== "string") return "en";
  const lower = raw.trim().toLowerCase();
  if (lower.startsWith("hi") || lower === "हि" || lower.includes("hindi") || lower.includes("हिंद") || lower.includes("हिन्द")) {
    return "hi";
  }
  if (lower.startsWith("mr") || lower === "मरा" || lower.includes("marathi") || lower.includes("मराठ")) {
    return "mr";
  }
  return "en";
}

export function getDateLocale(lang) {
  const code = normalizeLang(lang || i18n.resolvedLanguage || i18n.language);
  if (code === "hi") return "hi-IN";
  if (code === "mr") return "mr-IN";
  return "en-IN";
}

export function formatLocalizedDate(value, options = {}, lang) {
  if (!value) return "";
  const dt = value instanceof Date ? value : new Date(value);
  if (Number.isNaN(dt.getTime())) return String(value);
  return dt.toLocaleDateString(getDateLocale(lang), options);
}

export function formatLocalizedTime(value, options = { hour: "2-digit", minute: "2-digit" }, lang) {
  if (!value) return "";
  const dt = value instanceof Date ? value : new Date(value);
  if (Number.isNaN(dt.getTime())) return String(value);
  return dt.toLocaleTimeString(getDateLocale(lang), options);
}

const initialLang = normalizeLang(localStorage.getItem("fasalnet_lang") || "en");

if (initReactI18next) {
  i18n.use(initReactI18next);
}
i18n.init({
  resources: {
    en: { translation: en },
    hi: { translation: hi },
    mr: { translation: mr },
  },
  lng: initialLang,
  fallbackLng: "en",
  supportedLngs: SUPPORTED_LANGUAGES,
  interpolation: { escapeValue: false },
});

if (typeof document !== "undefined") {
  document.documentElement.lang = initialLang;
}

i18n.on("languageChanged", (language) => {
  const normalized = normalizeLang(language);
  localStorage.setItem("fasalnet_lang", normalized);
  if (typeof document !== "undefined") {
    document.documentElement.lang = normalized;
  }
});

export default i18n;
