// Raw identifiers in visible text (P-I, F94): what people read names things by labels, not by
// IDs, hashes or URNs (Johannes, 28 Oct: "semantic useful information instead of those arbitrary
// IDs -> like labels"). Pure: `check-visible-ids.mjs` reads the pages and the baseline.

/**
 * The kinds, in the order they are taken out of the text, so an ID inside a longer one counts
 * once: a DMW URN with its UUID and commit is one `dmw-urn`.
 */
// The generated wire contract owns code keys; ordinary user snake_case stays allowed.
import { readFileSync } from "node:fs";
const wireContract = JSON.parse(readFileSync(new URL("../../schema/openapi.json", import.meta.url), "utf8"));
function enumKeys(value) {
  if (value === null || typeof value !== "object") return [];
  return [
    ...(Array.isArray(value.enum) ? value.enum : [value.const]).filter(
      (key) => typeof key === "string" && /^[a-z][a-z0-9]*(?:_[a-z0-9]+)+$/.test(key),
    ),
    ...Object.values(value).flatMap(enumKeys),
  ];
}
const codeKeys = [...new Set(enumKeys(wireContract))];
export const RAW_IDENTIFIER_KINDS = [
  { kind: "dmw-urn", pattern: /\burn:dmw:[^\s,;)\]]+/gi },
  // A rendered RDF value is still an identifier even when its path contains no UUID.
  { kind: "raw-iri", pattern: /\bhttps?:\/\/[^\s<>"')\],;]+/gi },
  { kind: "prefixed-key", pattern: /\b(?:builtin|role):[\w.:/-]+/gi },
  // A whole token only: not inside a name joined by letters, digits, "_", "-", "/", "@" or an inner ".".
  {
    kind: "code-key",
    pattern: new RegExp(
      `(?<![\\p{L}\\p{N}_./@-])(?:${codeKeys.join("|")})(?![\\p{L}\\p{N}_/@-]|\\.[\\p{L}\\p{N}_])`,
      "gu",
    ),
  },
  { kind: "uuid", pattern: /\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b/gi },
  // A version after its item ("…@9f57cd", the Thread output's model version, six characters and up).
  { kind: "at-hash", pattern: /@[0-9a-f]{4,}\b(?!\.[a-z])/gi },
  { kind: "long-hex", pattern: /\b[0-9a-f]{16,}\b/gi },
  // A short commit or a cut ID ("9f57cdd", "4097318", "01a18288-…"): hex with a digit, so words
  // are no hashes; a commit may be all digits.
  { kind: "short-hash", pattern: /\b(?:version\s+[0-9a-f]{6,15}|(?=[0-9a-f]*\d)[0-9a-f]{6,15})\b/gi },
];

/** Each raw identifier in `text`: its kind and the words it stands in. */
export function rawIdentifiers(text) {
  let rest = text;
  const found = [];
  for (const { kind, pattern } of RAW_IDENTIFIER_KINDS) {
    rest = rest.replace(pattern, (match, offset) => {
      found.push({
        kind,
        match,
        context: rest
          .slice(Math.max(0, offset - 40), offset + match.length + 20)
          .replace(/\s+/g, " ")
          .trim(),
      });
      return " ".repeat(match.length);
    });
  }
  return found;
}

/**
 * What a run found against the baseline (AGENTS.md, ratchet-baselines): `<page> <kind>` keys,
 * each allowed `count` with its `reason`. More than allowed fails; fewer fails too, so the entry
 * is lowered or removed and the baseline only shrinks.
 */
export function compareWithBaseline(found, baseline) {
  const failures = [];
  for (const [key, uses] of found) {
    const allowed = baseline[key]?.count ?? 0;
    if (uses.length > allowed) {
      failures.push(
        `${key}: ${String(uses.length)} raw IDs, ${String(allowed)} allowed: ${uses.map((use) => `"${use.context}"`).join("; ")}`,
      );
    }
  }
  for (const [key, entry] of Object.entries(baseline)) {
    const count = found.get(key)?.length ?? 0;
    if (count < entry.count)
      failures.push(
        `${key}: ${String(count)} raw IDs now, the baseline allows ${String(entry.count)}: lower or remove the entry`,
      );
  }
  return failures;
}
