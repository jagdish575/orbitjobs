import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { locales, rtlLocales } from "@/i18n/locales";

type Tree = { [key: string]: string | Tree };
const dir = join(__dirname, "..", "messages");
const load = (locale: string): Tree => JSON.parse(readFileSync(join(dir, `${locale}.json`), "utf8"));

function flatten(tree: Tree, prefix = ""): Record<string, string> {
  return Object.entries(tree).reduce<Record<string, string>>((acc, [key, value]) => {
    if (key === "_meta") return acc;
    const path = prefix ? `${prefix}.${key}` : key;
    if (typeof value === "string") acc[path] = value;
    else Object.assign(acc, flatten(value, path));
    return acc;
  }, {});
}

const tags = (s: string) => [...s.matchAll(/<(\w+)>/g)].map((m) => m[1]).sort();
const placeholders = (s: string) => [...new Set([...s.matchAll(/\{(\w+)\s*[,}]/g)].map((m) => m[1]))].sort();
// Brand names, numbers and pure placeholders are legitimately identical across languages.
const translatable = (s: string) => !/^[\s\d{}\p{P}\p{S}]*$/u.test(s.replace(/JobOrbit AI|\{\w+\}/g, ""));

const en = flatten(load("en"));

describe("locale files", () => {
  it("has a file for every supported locale and nothing else", () => {
    const files = readdirSync(dir).filter((f) => f.endsWith(".json")).map((f) => f.replace(".json", ""));
    expect(files.sort()).toEqual([...locales].sort());
  });

  it.each(locales.filter((l) => l !== "en"))("%s has exactly the English key set", (locale) => {
    expect(Object.keys(flatten(load(locale))).sort()).toEqual(Object.keys(en).sort());
  });

  it.each(locales.filter((l) => l !== "en"))("%s keeps every placeholder", (locale) => {
    const messages = flatten(load(locale));
    for (const [key, value] of Object.entries(en)) {
      expect(placeholders(messages[key] ?? ""), `${locale}:${key}`).toEqual(placeholders(value));
      expect(tags(messages[key] ?? ""), `${locale}:${key} rich-text tags`).toEqual(tags(value));
    }
  });

  it.each(locales.filter((l) => l !== "en"))("%s is actually translated", (locale) => {
    const messages = flatten(load(locale));
    const keys = Object.keys(en).filter((k) => translatable(en[k]));
    const same = keys.filter((k) => messages[k] === en[k]);
    expect(same.length / keys.length, `${locale} untranslated: ${same.slice(0, 8).join(", ")}`).toBeLessThan(0.15);
  });

  it.each(locales.filter((l) => l !== "en"))("%s is marked machine-translated", (locale) => {
    expect((load(locale)._meta as Tree).status).toBe("machine");
  });

  it("marks Arabic and Urdu right-to-left", () => {
    expect([...rtlLocales].sort()).toEqual(["ar", "ur"]);
  });
});
