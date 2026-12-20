/**
 * What `byLanguage` gives for a reader's `language`: that language's entry, else its primary language's (`de` for
 * `de-AT`); `undefined` without either, so the caller's own text shows (processes.md P-21). The one pick of a
 * translated name or text, wherever DMW shows one.
 */
export function inLanguage<T>(
  byLanguage: Readonly<Record<string, T>> | null | undefined,
  language: string | undefined,
): T | undefined {
  if (byLanguage == null || language === undefined) return undefined;
  return byLanguage[language] ?? byLanguage[language.split("-")[0] ?? language];
}
