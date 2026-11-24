export interface AnnotationEntityLike {
  type: string;
  value: string;
  start?: number;
  end?: number;
}

export type SpannedAnnotationEntity<T extends AnnotationEntityLike> = T & {
  start: number;
  end: number;
};

export interface AnnotationTextSegment<T extends AnnotationEntityLike> {
  start: number;
  end: number;
  text: string;
  annotations: Array<SpannedAnnotationEntity<T>>;
}

export interface AnnotationSpanLane<T extends AnnotationEntityLike> {
  annotation: SpannedAnnotationEntity<T>;
  /** The bar's measured text bounds on one rendered line, in the text container, in pixels. */
  top: number;
  bottom: number;
  left: number;
  right: number;
  /** The kind's name, whole: its chip may reach past the words, centred on them. */
  label: string;
  /** The chip's width in pixels. */
  chip: number;
  /** How far the chip moves off the words' centre to stay within the text, in pixels. */
  shift?: number;
  lane: number;
}

/**
 * 
 * @param text the text to validate the annotation span against 
 * @param entity the referred annotation entity to validate
 * @returns true if the annotation entity has valid start and end indices and the text slice matches the entity value, false otherwise
 */
export function hasValidAnnotationSpan<T extends AnnotationEntityLike>(
  text: string,
  entity: T
): entity is SpannedAnnotationEntity<T> {
  if (
    typeof entity.start !== "number" ||
    typeof entity.end !== "number" ||
    !Number.isInteger(entity.start) ||
    !Number.isInteger(entity.end)
  ) {
    return false;
  }

  return (
    entity.start >= 0 &&
    entity.end > entity.start &&
    entity.end <= text.length &&
    text.slice(entity.start, entity.end) === entity.value
  );
}


/**
 * 
 * @param text the text that should be split into segments based on the provided annotation spans
 * @param annotations the annotation spans that should be used to split the text into segments
 * @param extraBoundaries further offsets to split at, such as where evidence for a statement starts and ends
 * @returns the resulting overlap-aware segments of the text with corresponding start and end indices, text slice
 */
export function buildAnnotationTextSegments<T extends AnnotationEntityLike>(
  text: string,
  annotations: readonly SpannedAnnotationEntity<T>[],
  extraBoundaries: readonly number[] = []
): Array<AnnotationTextSegment<T>> {
  if (!text) {
    return [];
  }

  const boundaries = new Set<number>([0, text.length, ...extraBoundaries.filter((offset) => offset > 0 && offset < text.length)]);
  annotations.forEach((annotation) => {
    boundaries.add(annotation.start);
    boundaries.add(annotation.end);
  });

  const sortedBoundaries = Array.from(boundaries).sort((left, right) => left - right);
  const segments: Array<AnnotationTextSegment<T>> = [];

  for (let index = 0; index < sortedBoundaries.length - 1; index += 1) {
    const start = sortedBoundaries[index];
    const end = sortedBoundaries[index + 1];
    if (start === undefined || end === undefined || start === end) {
      continue;
    }

    segments.push({
      start,
      end,
      text: text.slice(start, end),
      annotations: annotations.filter(
        (annotation) => annotation.start < end && annotation.end > start
      ),
    });
  }

  return segments;
}

/** The room between two marks' reach in one lane, in pixels. */
const MARK_GAP_PX = 4;

/** Where a mark reaches on its line: its words, or its chip where the chip is wider. */
function reachOf(piece: { left: number; right: number; chip: number; shift?: number }): readonly [number, number] {
  const centre = (piece.left + piece.right) / 2 + (piece.shift ?? 0);
  return [Math.min(piece.left, centre - piece.chip / 2), Math.max(piece.right, centre + piece.chip / 2)];
}

/**
 * Pack each rendered line shortest-first, as Daniel's viewer does: a mark takes the lowest lane where no mark on its
 * line reaches where it reaches, its whole chip included, so no chip covers another.
 */
export function assignAnnotationSpanLanes<T extends AnnotationEntityLike>(
  pieces: readonly Omit<AnnotationSpanLane<T>, "lane">[]
): Array<AnnotationSpanLane<T>> {
  const placed: Array<AnnotationSpanLane<T>> = [];
  for (const piece of [...pieces].sort((a, b) =>
    (a.annotation.end - a.annotation.start) - (b.annotation.end - b.annotation.start)
    || a.left - b.left || a.annotation.type.localeCompare(b.annotation.type))) {
    const [left, right] = reachOf(piece);
    let lane = 0;
    while (placed.some((other) => {
      if (Math.abs(other.top - piece.top) >= 2 || other.lane !== lane) return false;
      const [otherLeft, otherRight] = reachOf(other);
      return otherLeft < right + MARK_GAP_PX && left < otherRight + MARK_GAP_PX;
    })) lane++;
    placed.push({ ...piece, lane });
  }
  return placed;
}
