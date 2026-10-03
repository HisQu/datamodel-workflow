/** Convert exact source codepoint offsets to the DOM editor's UTF-16 offsets. */
export function codePointToCodeUnit(text: string, offset: number): number | null {
  if (!Number.isInteger(offset) || offset < 0) return null;
  let codePoint = 0;
  let codeUnit = 0;
  for (const character of text) {
    if (codePoint === offset) return codeUnit;
    codePoint += 1;
    codeUnit += character.length;
  }
  return codePoint === offset ? codeUnit : null;
}

/** Return null for out-of-range offsets and offsets inside a surrogate pair. */
export function codeUnitToCodePoint(text: string, offset: number): number | null {
  if (!Number.isInteger(offset) || offset < 0) return null;
  let codePoint = 0;
  let codeUnit = 0;
  for (const character of text) {
    if (codeUnit === offset) return codePoint;
    codeUnit += character.length;
    codePoint += 1;
  }
  return codeUnit === offset ? codePoint : null;
}
