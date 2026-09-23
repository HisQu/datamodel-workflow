/** The thread API stores Unicode codepoint offsets; the browser editor uses UTF-16. */
export function codepointToUtf16(text: string, offset: number): number {
  const characters = Array.from(text);
  if (!Number.isInteger(offset) || offset < 0 || offset > characters.length) throw new RangeError("Invalid codepoint offset");
  return characters.slice(0, offset).join("").length;
}

export function utf16ToCodepoint(text: string, offset: number): number {
  if (!Number.isInteger(offset) || offset < 0 || offset > text.length) throw new RangeError("Invalid UTF-16 offset");
  let cursor = 0;
  let codepoint = 0;
  for (const character of text) {
    if (cursor === offset) return codepoint;
    cursor += character.length;
    codepoint += 1;
    if (cursor > offset) throw new RangeError("UTF-16 offset splits a surrogate pair");
  }
  return codepoint;
}
