/** The first `count` characters of a text, counted as the server counts them, not in UTF-16 units. */
export function firstCharacters(text: string, count: number): string {
  return Array.from(text).slice(0, count).join("");
}
