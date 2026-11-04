import { useTranslation } from "react-i18next";
import type { RegestSummary, TextFacts } from "./regestFacts";

/**
 * The regest's header, as Daniel's viewer heads a vita (render_vita): how many texts and statements, the years its
 * texts are dated, and how far it is reviewed. Counts only; no other words (IM-RULES).
 */
export default function RegestHeader({ summary }: { summary: RegestSummary }) {
  const { t } = useTranslation();
  const [first, last] = summary.years ?? [null, null];
  const facts = [
    t("sources.document.regest.textCount", { count: summary.texts }),
    first === null ? null : t("sources.document.regest.dated", { years: first === last ? String(first) : `${String(first)}–${String(last)}` }),
    t("sources.document.added.statementCount", { count: summary.statements }),
    summary.accepted === 0 ? null : t("sources.document.regest.acceptedCount", { count: summary.accepted }),
    summary.proposed === 0 ? null : t("sources.document.regest.proposedCount", { count: summary.proposed }),
  ].filter((fact) => fact !== null);
  return <p className="app-text-muted pb-1 text-xs">{facts.join(" · ")}</p>;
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
