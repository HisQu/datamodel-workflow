import { useTranslation } from "react-i18next";
import { useWorkspace } from "../../../../shell/workspace";
import Chip from "../../../../ui/feedback/Chip";
import DefinitionListItem from "../../../../ui/layout/DefinitionListItem";
import { describeStatement, mostSpecificClasses, type Individual, type StatementDescription, type StatementValue } from "../../../knowledgeData/abox/aboxViewModel";
import TermLink from "../../../knowledgeData/abox/TermLink";
import { proposalPath } from "../../../knowledgeData/extractions/proposalPath";
import { termName, useTermCards, type TermCards } from "../../../ontology/terms/termNames";
import type { PlacedStatement } from "./regestParts";

/**
 * One accepted statement, as Daniel's viewer shows it (F94): the kind of what it is about and
 * its name first, the source's words that say it, then one row per property under the data
 * model's label. Its result opens beside (D-07).
 */
export default function RegestStatementCard({ placed, individuals }: { placed: PlacedStatement; individuals: readonly Individual[] }) {
  const { t } = useTranslation();
  const workspace = useWorkspace();
  const cards = useTermCards(placed.modelCommit);
  const [main, ...others] = describeStatement(placed.statement, individuals, (iri) => cards?.has(iri) === true);
  const commit = placed.modelCommit;
  const quoted = placed.quotes.join(" … ");
  return (
    <li className="app-card space-y-2 p-3 text-sm">
      <div className="flex flex-wrap items-baseline gap-2">
        {main === undefined ? null : <Heading individual={main.individual} cards={cards} commit={commit} quoted={quoted} />}
        <button type="button" className="app-link ml-auto text-xs" onClick={() => { workspace.open(proposalPath(placed.source), { placement: "beside" }); }}>
          {t("sources.document.added.openResult")}
        </button>
      </div>
      {placed.quotes.length === 0 ? null : (
        <blockquote className="app-text-muted border-l-2 border-[var(--app-border)] pl-2 italic">
          {placed.quotes.map((quote, index) => <q key={index} className="mr-2">{quote}</q>)}
        </blockquote>
      )}
      {main === undefined ? null : <Rows description={main} cards={cards} commit={commit} />}
      {others.map((description) => (
        <div key={description.individual.iri} className="space-y-1 border-t border-[var(--app-border)] pt-2">
          <Heading individual={description.individual} cards={cards} commit={commit} quoted={quoted} />
          <Rows description={description} cards={cards} commit={commit} />
        </div>
      ))}
      {placed.statement.note === "" ? null : <p className="app-text-muted text-xs">{placed.statement.note}</p>}
    </li>
  );
}

interface Named {
  readonly cards: TermCards | null;
  readonly commit: string;
}

/** What the regest calls it: its label, else the words that say it (Daniel's surface form). */
function nameOf(individual: Individual): string | null {
  return individual.name ?? individual.words;
}

/** Its most specific classes, by the data model's parents; all of them until those load. */
function kindsOf(individual: Individual, cards: TermCards | null): string[] {
  return mostSpecificClasses(individual.classes, (iri) => cards?.get(iri)?.parents ?? []);
}

function Heading({ individual, cards, commit, quoted }: Named & { individual: Individual; quoted: string }) {
  return (
    <>
      {kindsOf(individual, cards).map((iri) => <Chip key={iri}><TermLink iri={iri} commit={commit} /></Chip>)}
      {/* A name that is only the quoted words is shown once, as the quote. */}
      {nameOf(individual) === null || nameOf(individual) === quoted ? null : <span className="app-title font-semibold">{nameOf(individual)}</span>}
    </>
  );
}

function Rows({ description, cards, commit }: Named & { description: StatementDescription }) {
  if (description.rows.length === 0) return null;
  return (
    <dl>
      {description.rows.map((row) => (
        <DefinitionListItem key={row.property} term={<TermLink iri={row.property} commit={commit} />} className="py-1">
          {row.values.map((value, index) => <span key={index}>{index === 0 ? null : ", "}<Value value={value} cards={cards} commit={commit} /></span>)}
        </DefinitionListItem>
      ))}
    </dl>
  );
}

function Value({ value, cards, commit }: Named & { value: StatementValue }) {
  const { t, i18n } = useTranslation();
  switch (value.kind) {
    case "text":
      return <>{value.text}</>;
    case "term":
      return <TermLink iri={value.iri} commit={commit} />;
    case "individual": {
      const kind = kindsOf(value.individual, cards).map((iri) => termName(iri, cards, i18n.resolvedLanguage ?? "en")).join(", ");
      const name = nameOf(value.individual);
      if (name === null) return <>{kind === "" ? t("sources.document.regest.unnamed") : kind}</>;
      return <>{name}{kind === "" ? null : <span className="app-text-muted text-xs"> ({kind})</span>}</>;
    }
  }
}
