import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import type { CorpusSearchHit } from "../../../api/content/searchApi";
import { SEGMENT_SEPARATOR, type ContentAddress } from "../../../shared/references/contentReferences";
import ErrorNotice from "../../../errors/ErrorNotice";
import { TabOpenActions, useWorkspace, WorkspaceLink, type AppPath, type Placement } from "../../../shell/workspace";
import AppButton from "../../../ui/buttons/AppButton";
import EmptyState from "../../../ui/feedback/EmptyState";
import OptionLabel from "../../../ui/forms/OptionLabel";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import StatusMessage from "../../../ui/feedback/StatusMessage";
import AttachedStatus from "../attached/AttachedStatus";
import SearchFilterControls from "../filters/SearchFilterControls";
import { shownKey, useKeyForm } from "../keys/keyForm";
import HighlightedSnippet from "../query/HighlightedSnippet";
import SearchQueryField from "../query/SearchQueryField";
import CorpusChoice from "./CorpusChoice";
import { isFuzzyRefusal } from "./fuzzyRefusal";
import { useCorpusSearch, type CorpusSearchHosting, type ResultRow } from "./useCorpusSearch";

/**
 * What a result does, as its host decides: open a page, as a link, so Ctrl+click, a middle
 * click and Alt+click open it in a new tab or beside, like every link (F90 Q2, TR-B4-02); or
 * be picked, as a Thread's input list picks documents. A host that opens results opens what the
 * field names too: a document's version or segment typed after its key or as a reference (F135).
 */
export type CorpusHitAction = OpenHitAction | PickHitAction;

/**
 * Results that are picked. A host that says which hits it holds (`picked`) gets tick rows, which
 * stay while several are ticked and unticked (PRV-176); `onPick` then names the tick's new state.
 */
interface PickHitAction {
  readonly kind: "pick";
  readonly onPick: (hit: CorpusSearchHit, picked: boolean) => void;
  readonly picked?: (hit: CorpusSearchHit) => boolean;
}

/** Results open their page at `routeOf`; a plain click and Enter use the host's placement (F140: the Documents sidebar follows the content preference). */
interface OpenHitAction {
  readonly kind: "open";
  readonly routeOf: (address: ContentAddress) => AppPath;
  readonly placement: Placement;
}

/** The corpora, version, filters and query a host may hold are `CorpusSearchHosting`'s (`useCorpusSearch.ts`). */
export interface CorpusSearchProps extends CorpusSearchHosting {
  hitAction: CorpusHitAction;
}

/**
 * DMW's one search over the project's corpora (F20, F31, F91; content.md D-16), in one field
 * for keys, references and text (F135): a query in the search syntax, the corpora to cover,
 * the data the documents must have attached, and the documents found with their most developed
 * form. A document's key finds it first; where results open, a key or reference with a version
 * or segment names that part, as the field's one result. Enter takes the first result, as an
 * address bar does. It neither routes nor starts work; the host does both through `hitAction`.
 */
export default function CorpusSearch(props: CorpusSearchProps) {
  const { hitAction } = props;
  if (hitAction.kind === "open") return <OpeningSearch {...props} action={hitAction} />;
  return (
    <SearchBody
      {...props}
      activate={(row) => {
        if (row.hit !== null) hitAction.onPick(row.hit, !(hitAction.picked?.(row.hit) ?? false));
      }}
    />
  );
}

/** A search whose results open their page, through the workspace's one `open`, where the host says. */
function OpeningSearch(props: CorpusSearchProps & { action: OpenHitAction }) {
  const workspace = useWorkspace();
  const { action } = props;
  return (
    <SearchBody
      {...props}
      activate={(row) => {
        workspace.open(action.routeOf(row.address), { placement: action.placement });
      }}
    />
  );
}

/** The search itself, its state in `useCorpusSearch`; `activate` does what a result does, for a click and for Enter alike. */
function SearchBody(props: CorpusSearchProps & { activate: (row: ResultRow) => void }) {
  const { projectId, hitAction, corpora: hosted, version, activate } = props;
  const { t } = useTranslation();
  const keyForm = useKeyForm();
  const opensResults = hitAction.kind === "open";
  const search = useCorpusSearch(props, opensResults, activate);
  const { corpora, corpusList, searchedCorpora, results, rows } = search;
  const corpusName = new Map(corpusList.map((corpus) => [corpus.corpusId, corpus.name]));
  const corpusOf = (row: ResultRow) =>
    row.hit === null || !search.namesCorpora
      ? null
      : (corpusName.get(row.hit.corpusVersion.collectionId) ?? row.hit.corpusVersion.collectionId);
  const offersCorpusChoice = hosted === undefined && version === undefined && corpusList.length > 1;

  return (
    <div className="space-y-2">
      <SearchQueryField
        query={search.query}
        onQueryChange={search.changeQuery}
        onEnter={search.takeFirst}
        fuzzy={search.fuzzy}
        label={t("search.corpora.field")}
        keyHelp={opensResults ? "opensAddress" : "findsDocument"}
      />
      <SearchFilterControls
        projectId={projectId}
        filters={search.filters}
        corpora={searchedCorpora}
        onFiltersChange={search.changeFilters}
      />
      {offersCorpusChoice ? (
        <CorpusChoice corpora={corpusList} excluded={search.excluded} onExcludedChange={search.changeExcluded} />
      ) : null}
      {corpora.status === "failed" ? <ErrorNotice error={corpora.error} compact /> : null}
      {search.scope === null ? <EmptyState size="small">{t("search.corpora.noneTicked")}</EmptyState> : null}
      {results.status === "failed" && isFuzzyRefusal(results.error) ? (
        <StatusMessage tone="warning">{t("search.fuzzyRefused")}</StatusMessage>
      ) : rows === null || (results.status === "loading" && search.stale) ? (
        <LoadStatus state={results} loadingLabel={t("search.searching")} onRetry={search.reload} compact />
      ) : null}
      {rows === null || (search.stale && rows.length === 0) ? null : rows.length === 0 ? (
        search.indexPreparing ? (
          <StatusMessage tone="info">{t("search.indexPreparing")}</StatusMessage>
        ) : (
          <EmptyState size="small">{t("search.noHits")}</EmptyState>
        )
      ) : (
        // A stale answer's rows hold the place and can't be acted on until the new answer is in.
        <div className="space-y-2" inert={search.stale}>
          {search.indexPreparing ? <StatusMessage tone="info">{t("search.indexPreparing")}</StatusMessage> : null}
          {search.total === null ? null : (
            <p className="app-text-muted text-xs">{t("search.total", { count: search.total })}</p>
          )}
          <ul className="space-y-1">
            {rows.map((row) => (
              <li key={row.id}>
                <ResultRowControl
                  row={row}
                  action={hitAction}
                  onActivate={() => {
                    activate(row);
                  }}
                >
                  <ResultRowContent row={row} shown={shownKey(row, keyForm)} corpusName={corpusOf(row)} />
                </ResultRowControl>
              </li>
            ))}
          </ul>
          {!search.hasMore ? null : results.status === "loading" && !search.stale ? (
            <LoadStatus state={results} loadingLabel={t("search.searching")} compact />
          ) : (
            <AppButton variant="secondary" size="xs" onClick={search.showMore}>
              {t("search.showMore")}
            </AppButton>
          )}
        </div>
      )}
    </div>
  );
}

/**
 * A result: the document's whole key on a line of its own (F139), in the form chosen (F136),
 * with the segment it opens at, if named; then its most developed form, its corpus where
 * several are searched, a unit hit's context muted, and where it matches.
 */
function ResultRowContent({ row, shown, corpusName }: { row: ResultRow; shown: string; corpusName: string | null }) {
  return (
    <>
      <span className="app-title block text-sm font-semibold [overflow-wrap:anywhere]">
        {shown}
        {row.address.segmentPath === null ? null : (
          <span className="app-text-muted font-normal">
            {" "}
            {SEGMENT_SEPARATOR}
            {row.address.segmentPath}
          </span>
        )}
      </span>
      {row.hit === null ? null : (
        <>
          {row.hit.attached.length === 0 && corpusName === null ? null : (
            <span className="flex flex-wrap items-center gap-x-2 gap-y-0.5">
              <AttachedStatus forms={row.hit.attached} />
              {corpusName === null ? null : <span className="app-text-muted text-xs">{corpusName}</span>}
            </span>
          )}
          {row.hit.context === null ? null : <HighlightedSnippet snippet={row.hit.context} />}
          <HighlightedSnippet snippet={row.hit.snippet} />
        </>
      )}
    </>
  );
}

const ROW_CLASS = "app-card block w-full min-w-0 space-y-0.5 p-2 text-left hover:shadow";

/**
 * A result that opens its page is a link that a plain click opens where the host says, with
 * the other places beside it (F140); one that is picked is a tick row where the host says what
 * it holds, else a button.
 */
function ResultRowControl({
  row,
  action,
  onActivate,
  children,
}: {
  row: ResultRow;
  action: CorpusHitAction;
  onActivate: () => void;
  children: ReactNode;
}) {
  if (action.kind === "pick") {
    if (action.picked !== undefined && row.hit !== null)
      return (
        <OptionLabel align="start" className="app-card w-full min-w-0 p-2 hover:shadow">
          <input type="checkbox" checked={action.picked(row.hit)} onChange={onActivate} />
          <span className="min-w-0 flex-1 space-y-0.5">{children}</span>
        </OptionLabel>
      );
    return (
      <button type="button" className={ROW_CLASS} onClick={onActivate}>
        {children}
      </button>
    );
  }
  const route = action.routeOf(row.address);
  return (
    <div className="flex items-start gap-1">
      <WorkspaceLink route={route} placement={action.placement} className={ROW_CLASS}>
        {children}
      </WorkspaceLink>
      <TabOpenActions route={route} plainClick={action.placement} />
    </div>
  );
}
