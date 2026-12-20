import type React from "react";
import type { AnnotationLabelOption } from "./annotationLabels";
import type { AnnotationEntityLike, AnnotationTextSegment } from "./annotationSpans";

/**
 * Layout of annotation marks over the text: chip widths and colours. Browser font metrics are
 * measured on a canvas; character counts are only the fallback before measuring.
 */
/** A mark chip's text size, as Daniel's viewer draws it (`.app-mark-chip`). */
export const ANNOTATION_LABEL_FONT_PX = 11;
/** A chip's padding and border on both sides. */
const CHIP_INSET_PX = 12;
const ANNOTATION_RENDER_CHUNK_PATTERN = /\S+[^\S\r\n]*|[^\S\r\n]+|[\r\n]+/g;

/** The width of the chip naming `label`, by the label font's `measure` once measured, else by its characters. */
export function chipWidth(label: string, measure: ((text: string) => number) | null): number {
  return (measure === null ? label.length * 7 : measure(label)) + CHIP_INSET_PX;
}

// convenience function for splitting text segments into smaller chunks for rendering, so that long segments don't cause issues with label placement
export function splitAnnotationTextSegments<T extends AnnotationEntityLike>(
  segments: Array<AnnotationTextSegment<T>>,
): Array<AnnotationTextSegment<T>> {
  return segments.flatMap((segment) => {
    const chunks: Array<AnnotationTextSegment<T>> = [];
    ANNOTATION_RENDER_CHUNK_PATTERN.lastIndex = 0;
    let match = ANNOTATION_RENDER_CHUNK_PATTERN.exec(segment.text);

    while (match) {
      const chunkText = match[0];
      const start = segment.start + match.index;

      chunks.push({
        ...segment,
        start,
        end: start + chunkText.length,
        text: chunkText,
      });

      match = ANNOTATION_RENDER_CHUNK_PATTERN.exec(segment.text);
    }

    return chunks.length > 0 ? chunks : segment;
  });
}

function sourcePiece(node: Node): Element | null {
  const element = node instanceof Element ? node : node.parentElement;
  return element?.closest("[data-annotation-source='true']") ?? null;
}

/** A selection can start or end between two spans, at a child offset of their parent. */
function sourceAt(node: Node, child: number): Element | null {
  const piece = sourcePiece(node);
  if (piece !== null || child < 0) return piece;
  const adjacent = node.childNodes[child];
  return adjacent === undefined ? null : sourcePiece(adjacent);
}

/** Source pieces in one text are siblings. Cards and labels sit outside those pieces. */
export function sourceWords(range: Range | null): string {
  if (range === null) return "";
  const text = sourceAt(range.startContainer, range.startOffset)?.parentElement;
  if (!text || sourceAt(range.endContainer, range.endOffset - 1)?.parentElement !== text) return "";
  return range.toString().trim();
}

export function getTextOffsetWithinContainer(
  container: HTMLElement,
  targetNode: Node,
  targetOffset: number,
): number | null {
  const walker = document.createTreeWalker(container, NodeFilter.SHOW_TEXT);
  let offset = 0;
  let currentNode = walker.nextNode();

  while (currentNode) {
    if (sourcePiece(currentNode) === null) {
      currentNode = walker.nextNode();
      continue;
    }

    if (currentNode === targetNode) {
      return offset + targetOffset;
    }

    offset += currentNode.textContent?.length || 0;
    currentNode = walker.nextNode();
  }

  return null;
}

/** Gives a mark or chip its kind's colour (`.app-mark`). */
export function markColorStyle(option: AnnotationLabelOption): React.CSSProperties {
  return { "--mark-color": option.color } as React.CSSProperties;
}
