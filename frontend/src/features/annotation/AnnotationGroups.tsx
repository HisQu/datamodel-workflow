import type { AnnotationLabelOption } from "./annotationLabels";
import { getAnnotationLabelColorStyle } from "./annotationLabelLayout";
import type { SpannedAnnotationEntity } from "./annotationSpans";
import type { EditableAnnotationEntity } from "./AnnotationTextEditor";

type Span = SpannedAnnotationEntity<EditableAnnotationEntity>;

interface AnnotationGroupsProps {
  readonly spans: readonly Span[];
  readonly nameOf: (type: string) => string;
  /** The colours of each label key, as the text's marks show them. */
  readonly optionOf: (type: string) => AnnotationLabelOption;
  /** Names the list, such as "Annotations in subentry 1". */
  readonly label: string;
  /** Shows the span's words in the text. */
  readonly onReveal: (id: string) => void;
}

/**
 * A part's annotations beside its text, grouped by label (the orchestrator, 24 Nov, document-view.md §1): each label
 * once, as its marks show it, then the words it marks in text order; a click on the words shows them in the text.
 * The marks under the words stay the reading; this is their index, so nothing is said twice.
 */
export default function AnnotationGroups({ spans, nameOf, optionOf, label, onReveal }: AnnotationGroupsProps) {
  if (spans.length === 0) return null;
  const groups = new Map<string, Span[]>();
  for (const span of [...spans].sort((left, right) => left.start - right.start)) groups.set(span.type, [...(groups.get(span.type) ?? []), span]);
  return (
    <ul aria-label={label} className="space-y-1 text-sm">
      {[...groups].map(([type, members]) => (
        <li key={type} className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
          <span className="rounded-sm border px-1 py-px text-[11px] font-semibold" style={getAnnotationLabelColorStyle(optionOf(type))}>{nameOf(type)}</span>
          {members.map((span) => (
            <button key={span.id} type="button" className="app-link text-left" title={span.note === undefined || span.note === "" ? undefined : span.note} onClick={() => { onReveal(span.id); }}>
              {span.value}
            </button>
          ))}
        </li>
      ))}
    </ul>
  );
}
