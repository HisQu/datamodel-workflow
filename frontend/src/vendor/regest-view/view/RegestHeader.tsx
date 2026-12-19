import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import type { RegestSummary, TextFacts } from "./regestFacts";
import type { EntityPartsShown } from "./useRegestReadability";
import { sentenceCase } from "../host";
import { AppButton, Chip, OptionLabel, SegmentedControl } from "../parts";
import { DETAIL_LEVELS, type DetailLevel } from "../statements/detailLevel";

interface RegestHeaderProps {
  /** What shows beside the text and its own actions, first in the row; `null` for none. */
  readonly leading: ReactNode;
  /** Whether the statements show: the counts, the entity marks and the level are theirs. */
  readonly statements: boolean;
  /** The counts; `null` while there is nothing to count. */
  readonly summary: RegestSummary | null;
  readonly level: DetailLevel;
  readonly onLevel: (level: DetailLevel) => void;
  /** Whether the parts' entities are marked: the master box over every part's box (#265). */
  readonly entities: EntityPartsShown;
  readonly onEntities: () => void;
  /** The project's name for its entity marks, the switch's label; `undefined`: DMW's own word. */
  readonly entityLayer?: string | undefined;
  /** Whether the text stays in view while its cards are read (#261); the row stays with it. */
  readonly pinned: boolean;
  readonly onPinned: (pinned: boolean) => void;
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
export default function RegestHeader({ leading, statements, summary, level, onLevel, entities, onEntities, entityLayer, pinned, onPinned }: RegestHeaderProps) {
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
              {/* Mixed while only some parts are marked; a click then marks them all. */}
              <input type="checkbox" checked={entities === "all"} ref={(box) => { if (box !== null) box.indeterminate = entities === "some"; }} onChange={onEntities} />
              {entityLayer ?? t("sources.document.regest.entityAnnotations")}
            </OptionLabel>
            <AppButton variant="ghost" size="xs" onClick={() => { onPinned(!pinned); }}>{t(pinned ? "sources.document.regest.unpinText" : "sources.document.regest.pinText")}</AppButton>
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
  const { dates, archive, kind } = facts;
  const date = dates[0]?.[0] ?? null;
  const originals = [...new Set(dates.flat().flatMap((each) => (each.original === null ? [] : [each.original])))];
  return (
    <>
      {kind === null ? null : <Chip>{sentenceCase(nameOf(kind))}</Chip>}
      {/* Its date and archive on a line of their own under its name, the date tagged as the source's (Daniel's meta line). */}
      {date === null && archive === null ? null : <span className="app-text-muted order-last basis-full text-sm">
      {date === null ? null : <span className="app-source-tag mr-1">{t("sources.document.regest.sourceTag")}</span>}
      {date === null ? null : <span title={originals.length === 0 ? undefined : originals.join("; ")}>{dates.map((group) => group.map((each) => each.text).join(` ${t("sources.document.regest.or")} `)).join(", ")}{date.calendar === null ? null : ` (${date.calendar.kind === "term" ? nameOf(date.calendar.iri) : date.calendar.kind === "individual" ? (date.calendar.individual.name ?? nameOf(date.calendar.individual.iri)) : date.calendar.text})`}</span>}
      {date === null || archive === null ? null : " · "}
      {archive === null ? null : <span>{archive.title ?? nameOf(archive.property)} {archive.text}</span>}
      </span>}
    </>
  );
}

/** A part's own entity box in its head (#265: "per subentry"), beside the row's box that ticks all parts. */
export function PartEntityBox({ checked, onToggle, label, part }: { checked: boolean; onToggle: () => void; label: string | undefined; part: string | undefined }) {
  const { t } = useTranslation();
  const shown = label ?? t("sources.document.regest.entityAnnotations");
  return (
    <OptionLabel size="small" className="ml-auto font-normal">
      <input type="checkbox" checked={checked} onChange={onToggle} aria-label={part === undefined ? shown : t("sources.document.regest.entityAnnotationsIn", { layer: shown, part })} />
      {shown}
    </OptionLabel>
  );
}
