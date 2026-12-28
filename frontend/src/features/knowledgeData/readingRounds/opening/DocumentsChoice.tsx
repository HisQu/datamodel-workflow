import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { CorpusSummary } from "../../../../api/content/corporaApi";
import { processTerm } from "../../../../api/content/processTerms";
import { ANY_ATTACHED } from "../../../../api/content/searchApi";
import type { DocumentResult } from "../../../../api/knowledgeData/lensDecoders";
import { formatDateTime } from "../../../../shared/formatting/dateTimes";
import AppButton from "../../../../ui/buttons/AppButton";
import EmptyState from "../../../../ui/feedback/EmptyState";
import OptionLabel from "../../../../ui/forms/OptionLabel";
import PickList from "../../../../ui/forms/PickList";
import { ItemReferenceName } from "../../../items";
import { CorpusSearch, NO_SEARCH_FILTERS, type SearchFilters } from "../../../search";
import { DocumentList, useCorpusSelection, useDocumentList, usePartName } from "../../../sources";
import { readFromSeveralParts, NEWLY_TICKED, resultsByPart, type TickedDocument } from "./roundOpening";

/** The data attached to a document that a round reads: statements a Run extracted. */
const EXTRACTED_STATEMENTS = processTerm("ExtractedStatements");

type Tick = (documents: readonly { readonly documentId: string; readonly name: string }[], picked: boolean) => void;

interface DocumentsChoiceProps {
  readonly projectId: string;
  readonly ticked: ReadonlyMap<string, TickedDocument>;
  readonly onChange: (ticked: ReadonlyMap<string, TickedDocument>) => void;
}

/**
 * The documents a round reads, found as the Documents sidebar finds them (its search, filters and
 * list), ticked; below, each ticked document with the result each of its parts is read by.
 */
export default function DocumentsChoice({ projectId, ticked, onChange }: DocumentsChoiceProps) {
  const { t } = useTranslation();
  const { corpora } = useCorpusSelection();
  const [filters, setFilters] = useState<SearchFilters>({
    ...NO_SEARCH_FILTERS,
    attached: { ...ANY_ATTACHED, kinds: [EXTRACTED_STATEMENTS] },
  });
  const [query, setQuery] = useState("");
  const loaded = corpora?.status === "loaded" ? corpora.value : [];
  // All at once: each change replaces the whole selection, so one after another would keep only the last.
  const tick: Tick = (documents, picked) => {
    const next = new Map(ticked);
    for (const { documentId, name } of documents)
      if (picked) next.set(documentId, ticked.get(documentId) ?? { name, ...NEWLY_TICKED });
      else next.delete(documentId);
    onChange(next);
  };
  const inParts = [...ticked.values()].filter(readFromSeveralParts).length;
  return (
    <div className="space-y-3">
      <CorpusSearch
        projectId={projectId}
        corpora={{ list: loaded, excluded: new Set() }}
        filters={{ value: filters, onChange: setFilters }}
        query={{ value: query, onChange: setQuery }}
        hitAction={{
          kind: "pick",
          onPick: (hit) => {
            tick([{ documentId: hit.document.documentId, name: hit.shortKey ?? hit.documentKey }], true);
          },
        }}
      />
      <div className="space-y-3" hidden={query.trim() !== ""}>
        {loaded.map((corpus) => (
          <CorpusDocuments key={corpus.corpusId} corpus={corpus} filters={filters} ticked={ticked} onTick={tick} />
        ))}
      </div>
      <p className="text-sm" role="status">
        {t("data.readingRounds.opening.ticked", { count: ticked.size, inParts })}
      </p>
      <ul className="space-y-2">
        {[...ticked].map(([documentId, document]) => (
          <li key={documentId}>
            <TickedResults
              document={document}
              onChange={(changed) => {
                onChange(new Map(ticked).set(documentId, changed));
              }}
            />
          </li>
        ))}
      </ul>
    </div>
  );
}

function CorpusDocuments({
  corpus,
  filters,
  ticked,
  onTick,
}: {
  corpus: CorpusSummary;
  filters: SearchFilters;
  ticked: ReadonlyMap<string, TickedDocument>;
  onTick: Tick;
}) {
  const { t } = useTranslation();
  const list = useDocumentList(corpus.latestVersion, filters, "creation");
  return (
    <section className="space-y-1" aria-label={corpus.name}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h4 className="text-sm font-semibold">{corpus.name}</h4>
        {list.documents.length === 0 ? null : (
          <AppButton
            size="xs"
            variant="secondary"
            onClick={() => {
              onTick(
                list.documents.map((document) => ({ documentId: document.ref.documentId, name: document.key })),
                true,
              );
            }}
          >
            {t("data.readingRounds.opening.tickShown", { count: list.documents.length })}
          </AppButton>
        )}
      </div>
      <div className="max-h-72 overflow-y-auto">
        <DocumentList
          filtered={true}
          documents={list.documents}
          selectedDocumentId={null}
          hasMore={list.hasMore}
          loadingMore={list.loadingMore}
          onLoadMore={list.loadMore}
          pick={{
            picked: (documentId) => ticked.has(documentId),
            onToggle: (document, picked) => {
              onTick([{ documentId: document.ref.documentId, name: document.key }], picked);
            },
          }}
        />
      </div>
    </section>
  );
}

/** A ticked document's parts, each with the result it is read by: one says so, several are chosen from; a vita's part can be left out. */
function TickedResults({
  document,
  onChange,
}: {
  document: TickedDocument;
  onChange: (document: TickedDocument) => void;
}) {
  const { t } = useTranslation();
  if (document.results === null)
    return (
      <p className="app-text-muted text-sm">
        {document.name === "" ? null : `${document.name}: `}
        {t("data.readingRounds.opening.readingResults")}
      </p>
    );
  // A document the Runs door ticked is named by its results' version.
  const name =
    document.name !== "" || document.results[0] === undefined ? (
      document.name
    ) : (
      <PartName part={document.results[0].document} />
    );
  const parts = [...resultsByPart(document.results)];
  if (parts.length === 0)
    return (
      <EmptyState size="small">{t("data.readingRounds.opening.noResult", { document: document.name })}</EmptyState>
    );
  return (
    <div className="space-y-1 text-sm">
      <p className="font-semibold">
        {name}
        {readFromSeveralParts(document) ? (
          <span className="app-text-muted font-normal"> · {t("data.readingRounds.opening.severalParts")}</span>
        ) : null}
      </p>
      <ul className="space-y-1 pl-4">
        {parts.map(([part, results]) => {
          const chosen = document.chosen.get(part) ?? results[0]?.source ?? "";
          const leaveOut = (out: boolean) => {
            const leftOut = new Set(document.leftOut);
            if (out) leftOut.add(part);
            else leftOut.delete(part);
            onChange({ ...document, leftOut });
          };
          return (
            <li key={part} className="space-y-1">
              {parts.length > 1 ? (
                <OptionLabel align="start">
                  <input
                    type="checkbox"
                    checked={!document.leftOut.has(part)}
                    onChange={(event) => {
                      leaveOut(!event.target.checked);
                    }}
                  />
                  <PartName part={part} />
                </OptionLabel>
              ) : null}
              {document.leftOut.has(part) ? null : results.length === 1 && results[0] !== undefined ? (
                <ResultLine result={results[0]} />
              ) : (
                <PickList
                  label={t("data.readingRounds.opening.whichResult")}
                  options={results.map((result) => ({
                    key: result.source,
                    text: <ResultLine result={result} />,
                    refusal: null,
                  }))}
                  value={chosen}
                  empty=""
                  choose={null}
                  onPick={(source) => {
                    onChange({ ...document, chosen: new Map(document.chosen).set(part, source) });
                  }}
                />
              )}
            </li>
          );
        })}
      </ul>
    </div>
  );
}

function PartName({ part }: { part: string }) {
  const { name } = usePartName(part);
  return <span>{name}</span>;
}

/** A result as the lead recognises it: its Run, the Workflow whose step made it, when, and its state. */
function ResultLine({ result }: { result: DocumentResult }) {
  const { t, i18n } = useTranslation();
  return (
    <span>
      {result.runTitle ?? t("data.readingRounds.opening.unnamedRun")}
      <span className="app-text-muted flex flex-wrap gap-x-1 text-xs">
        {result.processSchema === null ? null : (
          <>
            <ItemReferenceName reference={result.processSchema} link={false} showVersion={false} />
            <span aria-hidden="true">·</span>
          </>
        )}
        <span>{formatDateTime(result.recordedAt, i18n.resolvedLanguage)}</span>
        <span aria-hidden="true">·</span>
        <span>{t(`data.states.${result.state}`)}</span>
        <span aria-hidden="true">·</span>
        <span>{t("data.index.statements", { count: result.statements })}</span>
      </span>
    </span>
  );
}
