import type { ReactNode } from "react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { Extraction, InstanceStatement } from "../../../api/knowledgeData/knowledgeDataDecoders";
import { shortTerm } from "../../../shared/formatting/triples";
import Tabs from "../../../ui/navigation/Tabs";
import CurationStateBadge from "../extractions/CurationStateBadge";
import ProvenancePanel from "../provenance/ProvenancePanel";
import ABoxSource from "./ABoxSource";
import ABoxTechnicalDetails from "./ABoxTechnicalDetails";
import { groupIndividuals, tripleTerms } from "./aboxViewModel";
import TermLink from "./TermLink";

/** Instance data to show: a recorded result, or statements assembled from several (a batch's vita). */
export type ABoxSubject = Extraction | (Pick<Extraction, "document" | "instanceStatements"> & Partial<Pick<Extraction, "threadId" | "outputEntry">>);

type ABoxTab = "overview" | "source" | "provenance";

/**
 * The one view of instance data (F84 H-21): its statements by individual, each statement's
 * passage in the source, and, for a recorded result, its state and its provenance. A
 * class or property opens on the Data model beside, at the model version the data was
 * written against. Where it was decided is its review step's job, not this view's.
 */
export default function ABoxView({ extraction, statementParts }: { extraction: ABoxSubject; statementParts?: (number: number) => ReactNode }) {
  const { t } = useTranslation();
  const [tab, setTab] = useState<ABoxTab>("overview");
  const [selected, setSelected] = useState<number | null>(null);
  const individuals = groupIndividuals(extraction.instanceStatements);
  const recorded = "decisions" in extraction ? extraction : null;
  const commit = recorded?.model?.split("@")[1] ?? null;
  const tabs: readonly ABoxTab[] = recorded === null ? ["overview", "source"] : ["overview", "source", "provenance"];
  const picked = extraction.instanceStatements.find((statement) => statement.number === selected);
  return (
    <section className="app-card space-y-3 p-3" aria-label={t("data.abox.title")}>
      <h3 className="app-title flex flex-wrap items-center gap-2 font-semibold">
        {t("data.abox.counts", { statements: extraction.instanceStatements.length, individuals: individuals.length })}
        {recorded === null ? null : <CurationStateBadge state={recorded.state} />}
      </h3>
      <Tabs label={t("data.abox.title")} options={tabs.map((name) => ({ key: name, label: t(`data.abox.${name}`) }))} selected={tab} onSelect={setTab}>
        {tab === "overview" ? (
          <div className="space-y-3">
            {individuals.map((individual) => (
              <section key={individual.iri} className="app-surface rounded border p-3">
                <h4 className="flex flex-wrap items-center gap-2 font-semibold">
                  <span title={individual.iri}>{shortTerm(individual.iri)}</span>
                  {individual.classes.map((iri) => <span key={iri} className="text-xs font-normal"><TermLink iri={iri} commit={commit} /></span>)}
                </h4>
                <ul className="mt-2 space-y-1">
                  {individual.lines.map(({ triple, text, statement }) => (
                    <li key={`${statement.number}:${triple}`}>
                      <button type="button" className="app-link text-left text-sm" onClick={() => { setSelected(statement.number); setTab("source"); }}>{text}</button>
                      {statementParts?.(statement.number)}
                      {statement.note === "" ? null : <p className="app-text-muted text-xs">{statement.note}</p>}
                    </li>
                  ))}
                </ul>
              </section>
            ))}
          </div>
        ) : tab === "source" ? (
          <div className="space-y-3">
            {picked === undefined ? <p className="app-text-muted text-sm">{t("data.abox.coverageHint")}</p> : <StatementTerms statement={picked} commit={commit} />}
            <ABoxSource reference={extraction.document} statements={extraction.instanceStatements} selected={selected} />
          </div>
        ) : recorded === null ? null : (
          <ProvenancePanel extraction={recorded} />
        )}
      </Tabs>
      <ABoxTechnicalDetails extraction={extraction} />
    </section>
  );
}

/** The statement picked for its passage, with its terms opening on the Data model. */
function StatementTerms({ statement, commit }: { statement: InstanceStatement; commit: string | null }) {
  return (
    <ul className="space-y-0.5 text-sm">
      {statement.triples.map((triple) => {
        const terms = tripleTerms(triple);
        return (
          <li key={triple} className="flex flex-wrap gap-1">
            {terms === null ? triple : (
              <>
                <span title={terms.subject}>{shortTerm(`<${terms.subject}>`)}</span>
                <TermLink iri={terms.predicate} commit={commit} />
                {terms.objectClass === null ? <span>{shortTerm(terms.object)}</span> : <TermLink iri={terms.objectClass} commit={commit} />}
              </>
            )}
          </li>
        );
      })}
    </ul>
  );
}
