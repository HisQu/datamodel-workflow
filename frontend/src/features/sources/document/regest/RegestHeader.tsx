import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import OptionLabel from "../../../../ui/forms/OptionLabel";
import SegmentedControl from "../../../../ui/navigation/SegmentedControl";
import { DETAIL_LEVELS, type DetailLevel } from "../../../knowledgeData";
import type { RegestSummary, TextFacts } from "./regestFacts";

interface RegestHeaderProps {
  /** What shows beside the text and its own actions, first in the row; `null` for none. */
  readonly leading: ReactNode;
  /** Whether the statements show: the counts, the entity marks and the level are theirs. */
  readonly statements: boolean;
  /** The counts; `null` while there is nothing to count. */
  readonly summary: RegestSummary | null;
  readonly level: DetailLevel;
  readonly onLevel: (level: DetailLevel) => void;
  readonly entities: boolean;
  readonly onEntities: (shown: boolean) => void;
}

/**
 * The regest's header, as Daniel's viewer heads a vita (render_vita): how many texts and statements, the years its
 * texts are dated, how far it is reviewed, and his switch between three levels of detail. Counts only; no other
 * words (IM-RULES).
 */
export function RegestCounts({ summary }: Pick<RegestHeaderProps, "summary">) {
  const { t } = useTranslation();
  if (summary === null) return null;
  const [first, last] = summary.years ?? [null, null];
  const facts = [
    t("sources.document.regest.textCount", { count: summary.texts }),
    first === null ? null : t("sources.document.regest.dated", { years: first === last ? String(first) : `${String(first)}–${String(last)}` }),
    t("sources.document.added.statementCount", { count: summary.statements }),
    summary.accepted === 0 ? null : t("sources.document.regest.acceptedCount", { count: summary.accepted }),
    summary.proposed === 0 ? null : t("sources.document.regest.proposedCount", { count: summary.proposed }),
  ].filter((fact) => fact !== null);
  return <p className="app-text-muted text-xs">{facts.join(" · ")}</p>;
}

/**
 * The reading's one control row (the orchestrator, 24 Nov): what shows beside the text and its own actions
 * (`leading`), then the counts; with statements, the entity marks and the level, which act on statements only.
 */
export default function RegestHeader({ leading, statements, summary, level, onLevel, entities, onEntities }: RegestHeaderProps) {
  const { t } = useTranslation();
  if (leading === null && !statements) return null;
  return (
    <div className="flex flex-wrap items-center gap-x-4 gap-y-1 pb-1">
      {leading}
      {statements ? (
        <>
          <RegestCounts summary={summary} />
          <div className="ml-auto flex flex-wrap items-center gap-x-4 gap-y-1">
            <OptionLabel size="small">
              <input type="checkbox" checked={entities} onChange={(event) => { onEntities(event.target.checked); }} />
              {t("sources.document.regest.entityAnnotations")}
            </OptionLabel>
            <SegmentedControl<DetailLevel>
              label={t("data.abox.detailLevel")}
              options={DETAIL_LEVELS.map((key) => ({ key, label: t(`data.abox.levels.${key}`) }))}
              selected={level}
              onSelect={onLevel}
            />
          </div>
        </>
      ) : null}
    </div>
  );
}

/** A text's date and archive reference in its head (Daniel's render_source): the date, its calendar, the reference. */
export function TextHead({ facts, nameOf }: { facts: TextFacts; nameOf: (iri: string) => string }) {
  const { date, archive } = facts;
  return (
    <span className="app-text-muted">
      {date === null ? null : <span title={date.original ?? undefined}>{date.text}{date.calendar === null ? null : ` (${date.calendar.kind === "term" ? nameOf(date.calendar.iri) : date.calendar.kind === "individual" ? (date.calendar.individual.name ?? nameOf(date.calendar.individual.iri)) : date.calendar.text})`}</span>}
      {date === null || archive === null ? null : " · "}
      {archive === null ? null : <span>{nameOf(archive.property)}: {archive.text}</span>}
    </span>
  );
}
