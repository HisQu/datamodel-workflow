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

export function inferAnnotationSpans<T extends AnnotationEntityLike>(
  text: string,
  entities: readonly T[]
): AnnotationSpanInferenceResult<T> {
  const spanned: Array<SpannedAnnotationEntity<T>> = [];
  const omitted: T[] = [];
  let cursor = 0;

  entities.forEach((entity) => {
    if (hasValidAnnotationSpan(text, entity)) {
      spanned.push(entity);
      cursor = Math.max(cursor, entity.end);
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
    cursor = end;
  });

  return { spanned, omitted };
}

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
