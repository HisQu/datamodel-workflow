import type React from "react";
import type { AnnotationLabelOption } from "./annotationLabels";
import type { AnnotationEntityLike, AnnotationTextSegment } from "./annotationSpans";

/**
 * Layout of annotation labels over the text: lanes, label widths and abbreviations, and
 * their colours. Browser font metrics are measured on a canvas; character counts are only
 * the fallback before measuring.
 */
/** A label tag's text size: readable at a glance (O-1 R1-03; it was 9 px), and with its padding
 * (about 15 px) still within one lane's gap. */
export const ANNOTATION_LABEL_FONT_PX = 11;
const ANNOTATION_RENDER_CHUNK_PATTERN = /\S+[^\S\r\n]*|[^\S\r\n]+|[\r\n]+/g;
/** The label tag's padding and border on both sides: its text fits the bar less these (#209). */
const LABEL_TAG_INSET_PX = 10;

type AnnotationColorStyle = React.CSSProperties & {
  "--tw-ring-color"?: string;
};

/** A label that starts with its reference number, "#9 benefice valuation", shortens to that number: its initials
 * ("#BV") can't tell two of a kind apart (usability round 5). The whole label shows on hover. */
const NUMBERED_LABEL = /^#\d+/;

function getAnnotationLabelAbbreviation(label: string, value: string, length?: number): string {
  const numbered = NUMBERED_LABEL.exec(label);
  if (numbered !== null) return numbered[0];
  const abbreviationLength =
    length ?? Math.max(1, Math.min(4, value.trim().length));
  const labelParts = label
    .replace(/[()]/g, " ")
    .split(/[\s_-]+/)
    .filter(Boolean);

  if (labelParts.length > 1) {
    const initials = labelParts
      .map((part) => part[0])
      .join("")
      .toUpperCase();

    return initials.slice(0, Math.min(abbreviationLength, initials.length));
  }

  return label.slice(0, abbreviationLength);
}

/** How a label is fitted to its bar on one rendered line: the bar's width and the label font's measure, in pixels. */
export interface AnnotationLabelFit {
  readonly width: number;
  readonly measure: (text: string) => number;
}

function getLongestMeasuredLabelCandidate(label: string, value: string, fit: AnnotationLabelFit | null): string | null {
  const spanText = value.trim();
  if (!spanText || fit === null) {
    return null;
  }

  const availableWidth = Math.max(fit.width - LABEL_TAG_INSET_PX, 0);
  if (fit.measure(label) <= availableWidth) {
    return label;
  }

  const fallbackLength = Math.max(1, Math.min(4, spanText.length));
  for (let length = fallbackLength; length > 0; length -= 1) {
    const candidate = getAnnotationLabelAbbreviation(label, value, length);
    if (candidate && fit.measure(candidate) <= availableWidth) {
      return candidate;
    }
  }

  return getAnnotationLabelAbbreviation(label, value, 1);
}

/**
 * Shortens the label to fit its bar, the one way for every bar (#209): each rendered line of a
 * span by its own width, so a short continuation of a wrapped span gets a short label. Without
 * a measure (before layout), the span's character count decides.
 */
export function getAnnotationLabelDisplayName(type: string, value: string, fit: AnnotationLabelFit | null = null): string {
  const label = type.trim() || "Annotation";
  const measuredCandidate = getLongestMeasuredLabelCandidate(label, value, fit);
  if (measuredCandidate) {
    return measuredCandidate;
  }

  const spanTextLength = value.trim().length;
  if (spanTextLength === 0 || label.length <= spanTextLength) {
    return label;
  }

  return getAnnotationLabelAbbreviation(label, value);
}

// convenience function for splitting text segments into smaller chunks for rendering, so that long segments don't cause issues with label placement
export function splitAnnotationTextSegments<T extends AnnotationEntityLike>(
  segments: Array<AnnotationTextSegment<T>>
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

export function getTextOffsetWithinContainer(
  container: HTMLElement,
  targetNode: Node,
  targetOffset: number
): number | null {
  const walker = document.createTreeWalker(container, NodeFilter.SHOW_TEXT);
  let offset = 0;
  let currentNode = walker.nextNode();

  while (currentNode) {
    const parentElement = currentNode.parentElement;
    const isSourceText = Boolean(parentElement?.closest("[data-annotation-source='true']"));
    if (!isSourceText) {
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

export function getAnnotationLabelColorStyle(
  labelOption: AnnotationLabelOption
): AnnotationColorStyle {
  return {
    backgroundColor: labelOption.backgroundColor,
    borderColor: labelOption.borderColor,
    color: labelOption.textColor,
    "--tw-ring-color": labelOption.ringColor,
  };
}
