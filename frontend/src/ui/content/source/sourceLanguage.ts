/** The source formats the app shows and edits; each maps to one editor language. */
export type SourceLanguage = "plaintext" | "json" | "turtle" | "markdown" | "python" | "javascript";

/** Program code keeps its lines as written, so indentation reads true; text and data wrap. */
const CODE_LANGUAGES: ReadonlySet<SourceLanguage> = new Set<SourceLanguage>(["python", "javascript"]);

export function wrapsLines(language: SourceLanguage): boolean {
  return !CODE_LANGUAGES.has(language);
}
