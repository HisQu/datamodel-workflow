/** Where a text shown on the page says what a person looks for: pure search, and the ranges of the page it found. */

/** Elements whose text runs on across them; any other element ends the line, so no match reaches over a paragraph. */
const INLINE: ReadonlySet<string> = new Set(
  "A ABBR B BDI BDO CITE CODE DEL DFN EM I INS KBD MARK Q S SAMP SMALL SPAN STRONG SUB SUP U VAR".split(" "),
);
/** Stands between two blocks of text; nobody can type it. */
const BLOCK_END = "\u0000";

/** Case and line breaks aside, one character for each, so a match's place is its place in the text. */
const folded = (text: string): string =>
  Array.from({ length: text.length }, (_, index) => {
    const character = text.charAt(index);
    const lower = character.toLowerCase();
    return /\s/.test(character) ? " " : lower.length === 1 ? lower : character;
  }).join("");

/** The start of each match of `query` in `text`, in order, none overlapping another; none for a blank query. */
export function matchStarts(text: string, query: string): readonly number[] {
  const wanted = folded(query.trim());
  if (wanted === "") return [];
  const searched = folded(text);
  const starts: number[] = [];
  for (let at = searched.indexOf(wanted); at !== -1; at = searched.indexOf(wanted, at + wanted.length)) starts.push(at);
  return starts;
}

const blockOf = (node: Node): Element | null => {
  let element = node.parentElement;
  while (element !== null && INLINE.has(element.tagName)) element = element.parentElement;
  return element;
};

/** The ranges under `root` that say `query`, across inline markup such as code or emphasis. */
export function rangesOf(root: Node, query: string): readonly Range[] {
  const pieces: { readonly node: Text; readonly from: number }[] = [];
  let text = "";
  let block: Element | null = null;
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  for (let node = walker.nextNode(); node !== null; node = walker.nextNode()) {
    const next = blockOf(node);
    if (next !== block) text += BLOCK_END;
    block = next;
    pieces.push({ node: node as Text, from: text.length });
    text += node.nodeValue ?? "";
  }
  const length = query.trim().length;
  let piece = 0;
  // The piece that holds the character at `offset`; matches come in order, so it only moves on.
  const holding = (offset: number) => {
    while (pieces[piece + 1] !== undefined && (pieces[piece + 1]?.from ?? 0) <= offset) piece += 1;
    return pieces[piece];
  };
  return matchStarts(text, query).flatMap((start) => {
    const range = document.createRange();
    const first = holding(start);
    const last = holding(start + length - 1);
    if (first === undefined || last === undefined) return [];
    range.setStart(first.node, start - first.from);
    range.setEnd(last.node, start + length - last.from);
    return [range];
  });
}
