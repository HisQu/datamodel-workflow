/** A textarea displays CRLF and lone CR as LF. Keep a boundary for each
 * displayed UTF-16 code unit so edits can splice the exact raw section. */
export class AmbiguousLineEndingsError extends Error {}

export function textareaProjection(raw: string): { value: string; boundaries: number[] } {
  let value = "";
  const boundaries = [0];
  for (let rawOffset = 0; rawOffset < raw.length;) {
    const character = raw[rawOffset];
    if (character === "\r") {
      rawOffset += raw[rawOffset + 1] === "\n" ? 2 : 1;
      value += "\n";
    } else {
      rawOffset += 1;
      value += character;
    }
    boundaries.push(rawOffset);
  }
  return { value, boundaries };
}

function insertedLineEnding(raw: string, start: number, end: number): string {
  const replaced = raw.slice(start, end).match(/\r\n|\r|\n/);
  if (replaced) return replaced[0];
  let closest = "\n";
  let distance = Number.POSITIVE_INFINITY;
  const breaks = /\r\n|\r|\n/g;
  let match: RegExpExecArray | null;
  while ((match = breaks.exec(raw)) !== null) {
    const gap = match.index < start ? start - (match.index + match[0].length) : match.index - end;
    if (gap < distance) { closest = match[0]; distance = gap; }
  }
  return closest;
}

/** Applies one visible textarea change while preserving all raw text outside
 * its changed span, including mixed line endings and UTF-16 surrogate pairs. */
export function applyTextareaEdit(previousRaw: string, nextValue: string): string {
  if (nextValue.includes("\r")) throw new Error("Textarea input must use LF line endings.");
  const previous = textareaProjection(previousRaw);
  if (previous.value === nextValue) return previousRaw;
  let prefix = 0;
  while (prefix < previous.value.length && prefix < nextValue.length && previous.value[prefix] === nextValue[prefix]) prefix++;
  let suffix = 0;
  while (suffix < previous.value.length - prefix && suffix < nextValue.length - prefix &&
    previous.value[previous.value.length - 1 - suffix] === nextValue[nextValue.length - 1 - suffix]) suffix++;
  const oldEnd = previous.value.length - suffix;
  const newEnd = nextValue.length - suffix;
  const startRaw = previous.boundaries[prefix];
  const endRaw = previous.boundaries[oldEnd];
  const replacedEndings = new Set(previousRaw.slice(startRaw, endRaw).match(/\r\n|\r|\n/g) ?? []);
  if (replacedEndings.size > 1)
    throw new AmbiguousLineEndingsError("This edit spans different line endings. Edit smaller portions separately.");
  const replacement = nextValue.slice(prefix, newEnd)
    .replace(/\n/g, insertedLineEnding(previousRaw, startRaw, endRaw));
  const result = previousRaw.slice(0, startRaw) + replacement + previousRaw.slice(endRaw);
  if (/(?:[\uD800-\uDBFF](?![\uDC00-\uDFFF]))|(?<![\uD800-\uDBFF])[\uDC00-\uDFFF]/.test(result))
    throw new Error("Textarea change split a Unicode character.");
  return result;
}
