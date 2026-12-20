import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import type { SegmentNode } from "../../../../api/content/documentSegments";
import Field from "../../../../ui/forms/Field";
import LoadStatus from "../../../../ui/feedback/LoadStatus";
import { FORM_SELECT_CLASS } from "../../../../ui/styles/formStyles";
import type { CorpusSummary } from "../../../../api/content/corporaApi";
import { segmentNamer } from "../../../../shared/formatting/segmentNames";
import { useSourceDocumentReader } from "../../../../shared/loading/sourceDocumentReader";
import { useLoad } from "../../../../shared/loading/useLoad";
import type { ThreadSubject } from "../threadIntent";
import { withContext } from "./entrySelection";

const EXCERPT = 60;
const WHOLE_DOCUMENT = "";

interface UnitChoiceProps {
  /** The subject, a whole document or one unit of it. */
  subject: ThreadSubject;
  /** Its corpus, which declares the kinds of unit (`unit_types`) and names them. */
  corpus: CorpusSummary;
  onChoose: (entries: readonly [ThreadSubject, ...ThreadSubject[]]) => void;
  disabled: boolean;
}

/**
 * Narrows the one document the Run works on to one of its units, such as one regest of a vita, or widens it back
 * (#258): the units its corpus declares, named as everywhere and with the start of their text. A unit comes with the
 * segment that leads it, as a start from it on its document does (#104).
 */
export default function UnitChoice({ subject, corpus, onChoose, disabled }: UnitChoiceProps) {
  const { t, i18n } = useTranslation();
  // The session's reader, as the document beside it is read: one read, one outcome (Sol r2).
  const documents = useSourceDocumentReader();
  const { document: reference } = subject;
  const load = useCallback((signal: AbortSignal) => documents.read(reference, signal), [documents, reference]);
  const { state, reload } = useLoad(load);
  const nameSegment = segmentNamer([corpus], i18n.language);
  if (state.status !== "loaded")
    return <LoadStatus state={state} loadingLabel={t("sources.document.loading")} onRetry={reload} compact />;
  const document = state.value;
  // From the segment tree, not the shown segments, which leave out a unit its children cover (Sol r1).
  const units = unitsOf(document.tree, corpus.unitTypes);
  if (units.length === 0) return null;
  // Offsets count code points, as segment text is cut everywhere (`documentSegments.ts`).
  const points = Array.from(document.fullText);
  const choose = (path: string) => {
    const whole = { document: subject.document, label: subject.label };
    onChoose([
      path === WHOLE_DOCUMENT
        ? whole
        : withContext({ ...whole, segmentPath: path }, document.unitContexts.get(path) ?? null),
    ]);
  };

  return (
    <Field label={t("threads.prepare.documents.part")}>
      {(control) => (
        <select
          {...control}
          className={FORM_SELECT_CLASS}
          value={subject.segmentPath ?? WHOLE_DOCUMENT}
          disabled={disabled}
          onChange={(event) => {
            choose(event.target.value);
          }}
        >
          <option value={WHOLE_DOCUMENT}>{t("threads.prepare.documents.wholeDocument")}</option>
          {units.map((unit) => {
            const excerpt = Array.from(points.slice(unit.start, unit.end).join("").trim());
            return (
              <option
                key={unit.path}
                value={unit.path}
              >{`${nameSegment(unit.path)}: ${excerpt.slice(0, EXCERPT).join("")}${excerpt.length > EXCERPT ? "…" : ""}`}</option>
            );
          })}
        </select>
      )}
    </Field>
  );
}

/** The tree's segments of the unit kinds, in document order. */
function unitsOf(node: SegmentNode, unitTypes: readonly string[]): SegmentNode[] {
  return [
    ...(unitTypes.includes(node.segmentType) ? [node] : []),
    ...node.children.flatMap((child) => unitsOf(child, unitTypes)),
  ];
}
