/**
 * Where the German texts stand against their English sources (`npm run i18n:stale`): a German
 * text is stale when the English it was translated from has changed, untranslated when no
 * source is recorded, and a recorded source is gone when its German text no longer exists.
 * `hash` is the hash the sources record for an English text.
 */
export interface TranslationState {
  readonly stale: readonly string[];
  readonly untranslated: readonly string[];
  readonly gone: readonly string[];
}

export function translationState(
  english: ReadonlyMap<string, string>,
  german: ReadonlyMap<string, string>,
  sources: ReadonlyMap<string, string>,
  hash: (text: string) => string,
): TranslationState {
  const keys = [...german.keys()];
  return {
    stale: keys.filter((key) => sources.has(key) && sources.get(key) !== hash(english.get(key) ?? "")),
    untranslated: keys.filter((key) => !sources.has(key)),
    gone: [...sources.keys()].filter((key) => !german.has(key)),
  };
}
