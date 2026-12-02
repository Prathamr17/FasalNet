import i18n, { normalizeLang, getDateLocale, formatLocalizedDate, formatLocalizedTime } from "./index";
import en from "./en.json";
import hi from "./hi.json";
import mr from "./mr.json";

function flatten(obj, prefix = "") {
  const out = {};
  for (const [k, v] of Object.entries(obj)) {
    const p = prefix ? `${prefix}.${k}` : k;
    if (Array.isArray(v)) {
      out[p] = JSON.stringify(v);
    } else if (v && typeof v === "object") {
      Object.assign(out, flatten(v, p));
    } else {
      out[p] = v;
    }
  }
  return out;
}

describe("FasalNet Multilingual i18n Configuration & Dictionaries", () => {
  test("maintains complete key parity across en, hi, and mr", () => {
    const fe = flatten(en);
    const fh = flatten(hi);
    const fm = flatten(mr);
    const enKeys = Object.keys(fe).sort();
    expect(Object.keys(fh).sort()).toEqual(enKeys);
    expect(Object.keys(fm).sort()).toEqual(enKeys);

    for (const k of enKeys) {
      expect(String(fe[k]).trim().length).toBeGreaterThan(0);
      expect(String(fh[k]).trim().length).toBeGreaterThan(0);
      expect(String(fm[k]).trim().length).toBeGreaterThan(0);
    }
  });

  test("normalizes language codes and defaults safely to English", () => {
    expect(normalizeLang(undefined)).toBe("en");
    expect(normalizeLang("")).toBe("en");
    expect(normalizeLang("en-IN")).toBe("en");
    expect(normalizeLang("hi")).toBe("hi");
    expect(normalizeLang("hi-IN")).toBe("hi");
    expect(normalizeLang("mr")).toBe("mr");
    expect(normalizeLang("mr-IN")).toBe("mr");
    expect(normalizeLang("fr")).toBe("en");
  });

  test("resolves locale-aware date/time formatters per language", () => {
    expect(getDateLocale("en")).toBe("en-IN");
    expect(getDateLocale("hi")).toBe("hi-IN");
    expect(getDateLocale("mr")).toBe("mr-IN");
    const sample = "2026-06-15T10:30:00Z";
    expect(typeof formatLocalizedDate(sample, "en")).toBe("string");
    expect(typeof formatLocalizedDate(sample, "hi")).toBe("string");
    expect(typeof formatLocalizedDate(sample, "mr")).toBe("string");
    expect(typeof formatLocalizedTime(sample, "mr")).toBe("string");
  });

  test("switches active language dynamically and persists to localStorage and html lang", async () => {
    await i18n.changeLanguage("en");
    expect(i18n.t("nav.market")).toBe(en.nav.market);

    await i18n.changeLanguage("hi");
    expect(i18n.language).toBe("hi");
    expect(localStorage.getItem("fasalnet_lang")).toBe("hi");
    expect(document.documentElement.lang).toBe("hi");
    expect(i18n.t("nav.market")).toBe(hi.nav.market);

    await i18n.changeLanguage("mr");
    expect(i18n.language).toBe("mr");
    expect(localStorage.getItem("fasalnet_lang")).toBe("mr");
    expect(document.documentElement.lang).toBe("mr");
    expect(i18n.t("nav.market")).toBe(mr.nav.market);

    await i18n.changeLanguage("en");
  });
});
