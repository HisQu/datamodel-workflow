import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { listAnnotationSetChoices, type AnnotationSetChoice } from "../../../api/threads/annotationSetsApi";
import type { ThreadBindings } from "../../../api/threads/liveMessages";
import type { VersionLabel } from "../../../api/content/versionDecoders";
import { formatDateTime } from "../../../shared/formatting/dateTimes";
import { useLoad } from "../../../shared/loading/useLoad";
import { parseDocumentVersionRef } from "../../../shared/references/contentReferences";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import PickList from "../../../ui/forms/PickList";
import { useDocumentName } from "../../sources";
import { labelOf, useVersionLabels } from "../../versions";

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
  const load = useCallback(
    (signal: AbortSignal) => listAnnotationSetChoices(projectId, JSON.parse(bindings) as ThreadBindings, signal),
    [projectId, bindings],
  );
  const { state, reload } = useLoad(load);
  const choices = state.status === "loaded" ? state.value : [];
  // Each row says which set it is: its label list's version and its own date (image check, 1 Dec).
  const labels = useVersionLabels(projectId, {
    itemVersions: choices.flatMap((choice) => [choice.reference, choice.labelList]),
    collectionVersions: [],
  });
  if (state.status !== "loaded")
    return (
      <LoadStatus state={state} loadingLabel={t("threads.current.inputs.annotationSets.loading")} onRetry={reload} />
    );
  return (
    <PickList
      label={label}
      options={state.value.map((choice) => ({
        key: choice.reference,
        text: (
          <ChoiceText
            choice={choice}
            labelList={labelOf(labels, choice.labelList)}
            set={labelOf(labels, choice.reference)}
          />
        ),
        refusal: choice.fit === "fits" ? null : t(`threads.current.inputs.annotationSets.refused.${choice.fit}`),
      }))}
      value={value}
      empty={t("threads.current.inputs.annotationSets.none")}
      choose={required ? t("threads.current.inputs.annotationSets.choose") : null}
      onPick={onPick}
    />
  );
}

/** A set by its documents, then its count, its label list's version and its date, where it has a label. */
function ChoiceText({
  choice,
  labelList,
  set,
}: {
  choice: AnnotationSetChoice;
  labelList: VersionLabel | null;
  set: VersionLabel | null;
}) {
  const { t, i18n } = useTranslation();
  const [first = "", ...more] = choice.documents;
  const name = useDocumentName(parseDocumentVersionRef(first));
  return (
    <span>
      {name ?? "…"}
      {more.length === 0 ? null : ` +${String(more.length)}`}
      <span className="app-text-muted block text-xs">
        {[
          t("data.index.annotations", { count: choice.annotations }),
          labelList === null
            ? t("threads.current.inputs.annotationSets.labelListUnlabelled")
            : t("threads.current.inputs.annotationSets.labelList", { version: labelList.version }),
          set === null ? "" : formatDateTime(set.labelledAt, i18n.language),
        ]
          .filter((part) => part !== "")
          .join(" · ")}
      </span>
    </span>
  );
}
