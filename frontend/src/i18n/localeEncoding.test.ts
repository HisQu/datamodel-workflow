import de from "./locales/de/common.json";
import en from "./locales/en/common.json";

const MOJIBAKE_MARKERS = /[\u00C3\u00C2\u00E2\uFFFD]/u;

function collectStrings(value: unknown, out: string[] = []): string[] {
  if (typeof value === "string") {
    out.push(value);
    return out;
  }
  if (Array.isArray(value)) {
    value.forEach((item) => collectStrings(item, out));
    return out;
  }
  if (value && typeof value === "object") {
    Object.values(value).forEach((item) => collectStrings(item, out));
  }
  return out;
}

describe("i18n locale encoding", () => {
  test.each([
    ["de", de],
    ["en", en],
  ])("%s locale has no mojibake markers", (_lang, locale) => {
    const allStrings = collectStrings(locale);
    const bad = allStrings.filter((s) => MOJIBAKE_MARKERS.test(s));
    expect(bad).toEqual([]);
  });
});
