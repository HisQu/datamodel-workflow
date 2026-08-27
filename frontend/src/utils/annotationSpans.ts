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

export interface AnnotationSpanInferenceResult<T extends AnnotationEntityLike> {
  spanned: Array<SpannedAnnotationEntity<T>>;
  omitted: T[];
}

export interface AnnotationTextSegment<T extends AnnotationEntityLike> {
  start: number;
  end: number;
  text: string;
  annotations: Array<SpannedAnnotationEntity<T>>;
}

export interface AnnotationSpanLane<T extends AnnotationEntityLike> {
  annotation: SpannedAnnotationEntity<T>;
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
 * @param text the text that is being parsed for annotation spans
 * @param entities the (entity, value) pairs that should be mapped to annotation spans in the text
 * @returns the inferred annotation spans and the omitted entities that could not be mapped to valid spans in the text
 */
export function inferAnnotationSpans<T extends AnnotationEntityLike>(
  text: string,
  entities: readonly T[]
): AnnotationSpanInferenceResult<T> {
  const spanned: Array<SpannedAnnotationEntity<T>> = [];
  const omitted: T[] = [];
  let cursor = 0;

  // Iterate through the entities and attempt to infer their annotation spans in the text. This is done from left to right. For example if we have the text "foo bar foo foo" and the entities [{ value: "foo" }, { value: "bar" }, {value: "foo"}], the inferred spans will be [{ value: "foo", start: 0, end: 3 }, { value: "bar", start: 4, end: 7 }, { value: "foo", start: 8, end: 11 }]. The third instance of "foo" is omitted because it cannot be mapped to a valid span since there are no more values of "foo" left.  
  entities.forEach((entity) => {
    if (hasValidAnnotationSpan(text, entity)) {
      spanned.push(entity);
      cursor = Math.max(cursor, entity.start + 1); // advance to start+1 instead of end to allow for overlapping spans
      return;
    }

    if (!entity.value) {
      omitted.push(entity);
      return;
    }

    const start = text.indexOf(entity.value, cursor);
    if (start === -1) {
      omitted.push(entity);
      return;
    }

    const end = start + entity.value.length;
    spanned.push({
      ...entity,
      start,
      end,
    });
    cursor = start + 1;
  });

  return { spanned, omitted };
}

/**
 * 
 * @param text the text that should be split into segments based on the provided annotation spans
 * @param annotations the annotation spans that should be used to split the text into segments
 * @returns the resulting overlap-aware segments of the text with corresponding start and end indices, text slice
 */
export function buildAnnotationTextSegments<T extends AnnotationEntityLike>(
  text: string,
  annotations: readonly SpannedAnnotationEntity<T>[]
): Array<AnnotationTextSegment<T>> {
  if (!text) {
    return [];
  }

  const boundaries = new Set<number>([0, text.length]);
  annotations.forEach((annotation) => {
    boundaries.add(annotation.start);
    boundaries.add(annotation.end);
  });

  const sortedBoundaries = Array.from(boundaries).sort((left, right) => left - right);
  const segments: Array<AnnotationTextSegment<T>> = [];

  for (let index = 0; index < sortedBoundaries.length - 1; index += 1) {
    const start = sortedBoundaries[index];
    const end = sortedBoundaries[index + 1];
    if (start === end) {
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

function annotationSpansOverlap<T extends AnnotationEntityLike>(
  left: SpannedAnnotationEntity<T>,
  right: SpannedAnnotationEntity<T>
): boolean {
  return left.start < right.end && left.end > right.start;
}

function annotationSpanLength<T extends AnnotationEntityLike>(
  annotation: SpannedAnnotationEntity<T>
): number {
  return annotation.end - annotation.start;
}

/**
 * Assign visual lanes so that longer overlapping annotations are closer to the text
 * and shorter annotations stack farther away.
 */
export function assignAnnotationSpanLanes<T extends AnnotationEntityLike>(
  annotations: readonly SpannedAnnotationEntity<T>[]
): Array<AnnotationSpanLane<T>> {
  const sortedAnnotations = [...annotations].sort((left, right) => {
    // sort by length first, then by start index, then by end index, then by type
    const lengthDifference = annotationSpanLength(right) - annotationSpanLength(left);
    if (lengthDifference !== 0) {
      return lengthDifference;
    }

    if (left.start !== right.start) {
      return left.start - right.start;
    }

    if (left.end !== right.end) {
      return right.end - left.end;
    }

    return left.type.localeCompare(right.type);
  });
  const placedAnnotations: Array<AnnotationSpanLane<T>> = [];
  const laneByAnnotation = new Map<SpannedAnnotationEntity<T>, number>();

  // Iterate through the sorted annotations and assign lanes based on overlapping annotations. The first annotation is assigned to lane 0, and subsequent annotations are assigned to the next available lane that does not overlap with any previously placed annotations.
  sortedAnnotations.forEach((annotation) => {
    const overlappingAnnotations = placedAnnotations.filter((placed) =>
      annotationSpansOverlap(annotation, placed.annotation)
    );
    const minimumLane =
      overlappingAnnotations.length > 0
        ? Math.max(...overlappingAnnotations.map((placed) => placed.lane)) + 1
        : 0;
    const lane = minimumLane;

    const placed = { annotation, lane };
    placedAnnotations.push(placed);
    laneByAnnotation.set(annotation, lane); // allows to later ask which lane this specific annotation belongs to
  });

  return annotations.map((annotation) => ({
    annotation,
    lane: laneByAnnotation.get(annotation) || 0,
  }));
}
