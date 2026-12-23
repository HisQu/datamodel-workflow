/**
 * A document's segments as the viewer lists them. The server sends the segment tree with
 * offsets in Unicode code points (`SegmentBody`); JavaScript strings count UTF-16 units, so
 * text is cut by code points here, never with `String.slice` on the offsets directly.
 */

/** The server's segment tree, as decoded from `SegmentBody`. */
export interface SegmentNode {
  readonly segmentType: string;
  /** Empty for the document itself; otherwise steps such as `subentry.2/sentence.1`. */
  readonly path: string;
  /** Code points, start inclusive, end exclusive. */
  readonly start: number;
  readonly end: number;
  /** For a hit unit, the path of the sibling that leads it, as the server names it (#218, #104). */
  readonly context: string | null;
  readonly children: readonly SegmentNode[];
}

export interface DocumentSegment {
  /** The segment path of the server's segment reference, for example `subentry.2`. */
  readonly segmentPath: string;
  readonly segmentType: string;
  readonly text: string;
  /** Code points in the document text, start inclusive, end exclusive: where it is on a page map. */
  readonly start: number;
  readonly end: number;
  /** Presentation identity only; references and ancestry always use segmentPath. */
  readonly displayKey?: string;
  /** Source summaries/asides belong to its first piece only. */
  readonly continuation?: true;
}

/** Each hit unit's path with the path of the sibling that leads it, as the server serves them. */
export function unitContexts(tree: SegmentNode): ReadonlyMap<string, string> {
  const contexts = new Map<string, string>();
  const visit = (node: SegmentNode) => {
    if (node.context !== null) contexts.set(node.path, node.context);
    node.children.forEach(visit);
  };
  visit(tree);
  return contexts;
}

export function displayKeyOf(part: Pick<DocumentSegment, "segmentPath" | "displayKey">): string {
  return part.displayKey ?? part.segmentPath;
}

/** B's contained, non-overlapping children need not cover their parent (content D-6).
 * Preserve every uncovered code point, including whitespace, at its original offset.
 * A split source's first own piece owns its summaries; later pieces are continuations.
 */
export function partitionDisplaySources(
  sources: readonly (DocumentSegment & { readonly parents: readonly string[] })[],
): DocumentSegment[] {
  return sources
    .flatMap((source) => {
      const children = sources
        .filter((child) => child.parents.includes(source.segmentPath))
        .sort((a, b) => a.start - b.start);
      const points = Array.from(source.text),
        pieces: DocumentSegment[] = [];
      const add = (start: number, end: number) => {
        if (end <= start) return;
        pieces.push({
          segmentPath: source.segmentPath,
          segmentType: source.segmentType,
          start,
          end,
          text: points.slice(start - source.start, end - source.start).join(""),
          ...(children.length === 0 ? {} : { displayKey: JSON.stringify([source.segmentPath, start]) }),
          ...(pieces.length === 0 ? {} : { continuation: true as const }),
        });
      };
      let cursor = source.start;
      for (const child of children) {
        add(cursor, child.start);
        cursor = Math.max(cursor, child.end);
      }
      add(cursor, source.end);
      return pieces;
    })
    .sort((a, b) => a.start - b.start);
}

/** Adapt the segment tree; an unsplit document still uses the full-text fallback. */
export function listDisplaySegments(text: string, root: SegmentNode): DocumentSegment[] {
  if (root.children.length === 0) return [];
  const codePoints = Array.from(text);
  const sources: (DocumentSegment & { parents: readonly string[] })[] = [];
  const collect = (node: SegmentNode, parents: readonly string[]) => {
    sources.push({
      segmentPath: node.path,
      segmentType: node.segmentType,
      start: node.start,
      end: node.end,
      text: codePoints.slice(node.start, node.end).join(""),
      parents,
    });
    node.children.forEach((child) => {
      collect(child, [node.path]);
    });
  };
  collect(root, []);
  return partitionDisplaySources(sources);
}
