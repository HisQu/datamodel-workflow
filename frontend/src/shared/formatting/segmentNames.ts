/** A corpus's own name for a kind of segment in the reader's language (`segment_labels`), if it gives one. */
export type SegmentTypeLabel = (segmentType: string) => string | undefined;

/** A corpus's names for its kinds of segment: kind, then language, then name. */
export interface SegmentLabels {
  readonly segmentLabels: Readonly<Record<string, Readonly<Record<string, string>>>>;
}

const NO_LABELS: SegmentTypeLabel = () => undefined;

/**
 * A segment path as people read it, the one name of a part of a text everywhere (P-E):
 * `petition.1` is "Petition 1", `subentry.2/sentence.1` is "Subentry 2, sentence 1", `head`
 * is "Head". A kind the corpus names in the reader's language takes that name: "Regest 2",
 * "Kopf" (Johannes, 26 Nov). The path itself stays the reference.
 */
export function segmentDisplayName(segmentPath: string, labelOf: SegmentTypeLabel = NO_LABELS): string {
  const name = segmentPath
    .split("/")
    .map((step) => {
      const [segmentType = "", ordinal] = step.split(/[.\s]/u, 2);
      const label = labelOf(segmentType);
      return label === undefined ? step.replace(/[._]/g, " ").trim() : [label, ordinal].filter(Boolean).join(" ");
    })
    .filter((step) => step !== "")
    .join(", ");
  return name.charAt(0).toUpperCase() + name.slice(1);
}

/**
 * The name `labels` gives in `language`: the language itself, then its base (`de` for `de-AT`), then English;
 * `undefined` if none of these is given, so the kind's own name shows.
 */
export function segmentLabelIn(labels: Readonly<Record<string, string>> | undefined, language: string): string | undefined {
  if (labels === undefined) return undefined;
  return labels[language] ?? labels[language.split("-")[0] ?? ""] ?? labels["en"];
}

/** Names segment paths in `language` with the first of `corpora` that names each kind, else the kind's own name. */
export function segmentNamer(corpora: readonly SegmentLabels[], language: string): (segmentPath: string) => string {
  const labelOf = (segmentType: string) => corpora.map((corpus) => segmentLabelIn(corpus.segmentLabels[segmentType], language)).find((label) => label !== undefined);
  return (segmentPath: string) => segmentDisplayName(segmentPath, labelOf);
}
