import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import Chip from "../../../../ui/feedback/Chip";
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
  /** The project's name for its entity marks, the switch's label; `undefined`: DMW's own word. */
  readonly entityLayer?: string | undefined;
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
    // How far it is reviewed, only where it is not all accepted: "11 accepted" of 11 says nothing new.
    summary.accepted === 0 || summary.proposed === 0 ? null : t("sources.document.regest.acceptedCount", { count: summary.accepted }),
    summary.proposed === 0 ? null : t("sources.document.regest.proposedCount", { count: summary.proposed }),
  ].filter((fact) => fact !== null);
  return <p className="app-text-muted text-xs">{facts.join(" · ")}</p>;
}

/**
 * The reading's one control row (the orchestrator, 24 Nov): what shows beside the text and its own actions
 * (`leading`), then the counts; with statements, the entity marks and the level, which act on statements only.
 */
export default function RegestHeader({ leading, statements, summary, level, onLevel, entities, onEntities, entityLayer }: RegestHeaderProps) {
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
              {entityLayer ?? t("sources.document.regest.entityAnnotations")}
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

/**
 * The page's opening where the view names the whole document (Daniel's vita head): its name, the counts, and a jump to
 * each text and section that exists.
 */
export function RegestOpening({ title, summary, jumps, onJump }: { title: string; summary: RegestSummary; jumps: readonly { readonly target: string; readonly name: string }[]; onJump: (target: string) => void }) {
  const { t } = useTranslation();
  return (
    <header className="space-y-1 pb-2">
      <h3 className="app-title text-2xl font-semibold">{title}</h3>
      <RegestCounts summary={summary} />
      {jumps.length === 0 ? null : (
        <nav aria-label={t("sources.document.regest.jumpTo")} className="flex flex-wrap items-baseline gap-x-3 text-xs">
          <span className="app-text-muted">{t("sources.document.regest.jumpTo")}:</span>
          {jumps.map((jump) => <button key={jump.target} type="button" className="app-link" onClick={() => { onJump(jump.target); }}>{jump.name}</button>)}
        </nav>
      )}
    </header>
  );
}

/** A text's kind, date and archive reference in its head (Daniel's render_source): its class, the date, its calendar, the reference. */
export function TextHead({ facts, nameOf }: { facts: TextFacts; nameOf: (iri: string) => string }) {
  const { t } = useTranslation();
  const { date, archive, kind } = facts;
  return (
    <>
      {kind === null ? null : <Chip>{nameOf(kind)}</Chip>}
      {/* Its date and archive on a line of their own under its name, the date tagged as the source's (Daniel's meta line). */}
      {date === null && archive === null ? null : <span className="app-text-muted basis-full text-sm">
      {date === null ? null : <span className="app-source-tag mr-1">{t("sources.document.regest.sourceTag")}</span>}
      {date === null ? null : <span title={date.original ?? undefined}>{[date, ...(facts.alternatives ?? [])].map((each) => each.text).join(` ${t("sources.document.regest.or")} `)}{date.calendar === null ? null : ` (${date.calendar.kind === "term" ? nameOf(date.calendar.iri) : date.calendar.kind === "individual" ? (date.calendar.individual.name ?? nameOf(date.calendar.individual.iri)) : date.calendar.text})`}</span>}
      {date === null || archive === null ? null : " · "}
      {archive === null ? null : <span>{archive.title ?? nameOf(archive.property)} {archive.text}</span>}
      </span>}
    </>
  );
}
