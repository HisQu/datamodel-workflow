import { useEffect, useRef } from "react";
import type { AnnotationLabelOption } from "./annotationLabels";
import { markColorStyle } from "./annotationLabelLayout";
import type { SpannedAnnotationEntity } from "./annotationSpans";
import type { EditableAnnotationEntity } from "./AnnotationTextEditor";
import { classNames } from "../../ui/styles/classNames";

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
  /** The span chosen here or on its mark: pressed, and in view. */
  readonly chosen: string | null;
}

/**
 * A part's annotations beside its text, grouped by label (the orchestrator, 24 Nov, document-view.md §1): each label
 * once, as its marks show it, then the words it marks in text order; a click on the words shows them in the text.
 * The marks under the words stay the reading; this is their index, so nothing is said twice.
 */
export default function AnnotationGroups({ spans, nameOf, optionOf, label, onReveal, chosen }: AnnotationGroupsProps) {
  const list = useRef<HTMLUListElement>(null);
  useEffect(() => {
    if (chosen !== null)
      list.current?.querySelector(`[data-span=${JSON.stringify(chosen)}]`)?.scrollIntoView({ block: "nearest" });
  }, [chosen]);
  if (spans.length === 0) return null;
  const groups = new Map<string, Span[]>();
  for (const span of [...spans].sort((left, right) => left.start - right.start))
    groups.set(span.type, [...(groups.get(span.type) ?? []), span]);
  return (
    <ul ref={list} aria-label={label} className="space-y-1 text-sm">
      {[...groups].map(([type, members]) => (
        <li key={type} className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
          <span className="app-mark-chip" style={markColorStyle(optionOf(type))}>
            {nameOf(type)}
          </span>
          {members.map((span) => (
            <button
              key={span.id}
              type="button"
              data-span={span.id}
              aria-pressed={span.id === chosen}
              className={classNames("app-link text-left", span.id === chosen && "app-evidence-highlighted")}
              title={span.note === undefined || span.note === "" ? undefined : span.note}
              onClick={() => {
                onReveal(span.id);
              }}
            >
              {span.value}
            </button>
          ))}
        </li>
      ))}
    </ul>
  );
}
