import type { ReactNode } from "react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { Extraction } from "../../../api/knowledgeData/knowledgeDataDecoders";
import { shortTerm } from "../../../shared/formatting/triples";
import ABoxSource from "./ABoxSource";
import ABoxTechnicalDetails from "./ABoxTechnicalDetails";
import { groupIndividuals } from "./aboxViewModel";
import Chip from "../../../ui/feedback/Chip";

/** Statements first; its source and graph are opened on request. */
export default function ABoxView({ extraction, statementParts }: { extraction: Pick<Extraction, "document" | "instanceStatements"> & Partial<Pick<Extraction, "threadId" | "outputEntry">>; statementParts?: (number: number) => ReactNode }) {
  const { t } = useTranslation();
  const [tab, setTab] = useState<"overview" | "source">("overview");
  const [selected, setSelected] = useState<number | null>(null);
  const individuals = groupIndividuals(extraction.instanceStatements);
  return (
    <section className="app-card space-y-3 p-3" aria-label={t("data.abox.title")}>
      <h3 className="app-title font-semibold">{t("data.abox.counts", { statements: extraction.instanceStatements.length, individuals: individuals.length })}</h3>
      <div className="flex gap-2" role="tablist" aria-label={t("data.abox.title")}>
        {(["overview", "source"] as const).map((name) => (
          <button key={name} type="button" role="tab" id={`abox-${name}`} aria-controls={`abox-${name}-panel`} aria-selected={tab === name} className="app-link px-2 py-1" onClick={() => { setTab(name); }}>{t(`data.abox.${name}`)}</button>
        ))}
      </div>
      {tab === "overview" ? (
        <div role="tabpanel" id="abox-overview-panel" aria-labelledby="abox-overview" className="space-y-3">
          {individuals.map((individual) => (
            <section key={individual.iri} className="app-surface rounded border p-3">
              <h4 className="flex flex-wrap items-center gap-2 font-semibold">
                <span title={individual.iri}>{shortTerm(individual.iri)}</span>
                {individual.classes.map((name) => <Chip key={name} tone="info">{name}</Chip>)}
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
      ) : (
        <div role="tabpanel" id="abox-source-panel" aria-labelledby="abox-source" className="space-y-3">
          <p className="app-text-muted text-sm">{t("data.abox.coverageHint")}</p>
          <ABoxSource reference={extraction.document} statements={extraction.instanceStatements} selected={selected} />
        </div>
      )}
      <ABoxTechnicalDetails extraction={extraction} />
    </section>
  );
}
