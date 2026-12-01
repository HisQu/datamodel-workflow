import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { listAnnotationSetChoices, type AnnotationSetChoice } from "../../../api/threads/annotationSetsApi";
import type { ThreadBindings } from "../../../api/threads/liveMessages";
import { useLoad } from "../../../shared/loading/useLoad";
import { parseDocumentVersionRef } from "../../../shared/references/contentReferences";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import PickList from "../../../ui/forms/PickList";
import { useDocumentName } from "../../sources";

/** Where an annotations input picks a set: the Run's project and bindings, whose documents a set must annotate. */
export interface AnnotationSetSource {
  readonly projectId: string;
  readonly bindings: ThreadBindings;
}

interface AnnotationSetPickerProps {
  source: AnnotationSetSource;
  /** The input's label, naming the group. */
  label: string;
  /** The picked set's version, or none. */
  value: unknown;
  required: boolean;
  onPick: (reference: string) => void;
}

/**
 * The pick view of an annotations input (#230): the reviewed annotation sets on the Run's
 * documents, by module B's fit. Those that fit come first and are picked by their exact version;
 * the rest stay listed, disabled, each with the reason the server would refuse it. Nothing is
 * typed in.
 */
export default function AnnotationSetPicker({ source, label, value, required, onPick }: AnnotationSetPickerProps) {
  const { t } = useTranslation();
  const { projectId } = source;
  // By value: a parent may hand the same bindings in a new object on every render.
  const bindings = JSON.stringify(source.bindings);
  const load = useCallback((signal: AbortSignal) => listAnnotationSetChoices(projectId, JSON.parse(bindings) as ThreadBindings, signal), [projectId, bindings]);
  const { state, reload } = useLoad(load);
  if (state.status !== "loaded") return <LoadStatus state={state} loadingLabel={t("threads.current.inputs.annotationSets.loading")} onRetry={reload} />;
  return (
    <PickList
      label={label}
      options={state.value.map((choice) => ({
        key: choice.reference,
        text: <ChoiceText choice={choice} />,
        refusal: choice.fit === "fits" ? null : t(`threads.current.inputs.annotationSets.refused.${choice.fit}`),
      }))}
      value={value}
      empty={t("threads.current.inputs.annotationSets.none")}
      choose={required ? t("threads.current.inputs.annotationSets.choose") : null}
      onPick={onPick}
    />
  );
}

function ChoiceText({ choice }: { choice: AnnotationSetChoice }) {
  const { t } = useTranslation();
  const [first = "", ...more] = choice.documents;
  const name = useDocumentName(parseDocumentVersionRef(first));
  return (
    <span>
      {name ?? "…"}
      {more.length === 0 ? null : ` +${String(more.length)}`}
      <span className="app-text-muted block text-xs">{t("data.index.annotations", { count: choice.annotations })}</span>
    </span>
  );
}
