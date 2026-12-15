// Merge a translation batch into messages/<locale>.json.
// Batch shape: { "<locale>": { "<namespace>": { ... } }, ... }
// Usage: node scripts/merge-messages.mjs path/to/batch.json
import { readFileSync, writeFileSync, existsSync } from "node:fs";
import { join } from "node:path";

const batch = JSON.parse(readFileSync(process.argv[2], "utf8"));
const dir = join(import.meta.dirname, "..", "messages");

const merge = (target, source) => {
  for (const [key, value] of Object.entries(source)) {
    if (value && typeof value === "object") target[key] = merge(target[key] ?? {}, value);
    else target[key] = value;
  }
  return target;
};

for (const [locale, tree] of Object.entries(batch)) {
  const file = join(dir, `${locale}.json`);
  const current = existsSync(file)
    ? JSON.parse(readFileSync(file, "utf8"))
    : { _meta: { status: locale === "en" ? "source" : "machine" } };
  writeFileSync(file, JSON.stringify(merge(current, tree), null, 2) + "\n");
}
console.log(`merged ${Object.keys(batch).length} locales`);
