import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { TFunction } from "i18next";
import { useMatch } from "react-router";
import type { BatchListing, BatchListings } from "../../../api/threads/batchListingApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { ROUTE_PATTERNS } from "../../../shared/routing/appPaths";
import AppButton from "../../../ui/buttons/AppButton";
import SidebarShelf from "../../../ui/layout/SidebarShelf";
import BatchListRow from "./BatchListRow";
import { rereadProjectBatches, useProjectBatches } from "./projectBatches";

interface BatchListProps {
  readonly projectId: string;
  readonly currentUserId: string | null;
  readonly nameOf: (userId: string) => string;
  /** `runs`: folded in the Runs sidebar, a few rows at a time. `documents`: open on the Documents page, all rows. */
  readonly place: "runs" | "documents";
}

const FIRST_ROWS = 5;
const MORE_ROWS = 20;

/**
 * The project's batches, in the Runs sidebar and on the Documents page: how many there are, what the person's own ones
 * need, and a row for each, the unfinished first. The open batch's row shows wherever the fold or the row limit ends.
 * Nothing while there are none.
 */
export default function BatchList({ projectId, currentUserId, nameOf, place }: BatchListProps) {
  const { t } = useTranslation();
  const state = useProjectBatches(projectId);
  const openBatchId = useMatch(ROUTE_PATTERNS.batch)?.params.batchId;
  const [limit, setLimit] = useState(place === "runs" ? FIRST_ROWS : Infinity);
  if (state.status === "loading" || (state.status === "loaded" && state.value.total === 0)) return null;

  const rowsWithin = (listed: BatchListings, rowLimit: number) => {
    const all = [...listed.unfinished, ...listed.finished];
    const shown = all.filter(({ batchId }, index) => index < rowLimit || batchId === openBatchId);
    const group = (batches: readonly BatchListing[], older: string | null) => (
      <>
        {batches
          .filter((batch) => shown.includes(batch))
          .map((batch) => (
            <BatchListRow
              key={batch.batchId}
              batch={batch}
              starter={batch.createdBy === currentUserId ? null : nameOf(batch.createdBy)}
              dated={shown.some((other) => other !== batch && other.title === batch.title)}
              selected={batch.batchId === openBatchId}
            />
          ))}
        {older === null || rowLimit === 0 || !batches.every((batch) => shown.includes(batch)) ? null : (
          <li className="app-text-muted px-2 py-1 text-xs">{older}</li>
        )}
      </>
    );
    return (
      <>
        <ul className="space-y-0.5">
          {group(listed.unfinished, listed.older.unfinished ? t("batches.list.olderUnfinished") : null)}
          {group(listed.finished, listed.older.finished ? t("batches.list.olderFinished") : null)}
        </ul>
        {rowLimit === 0 || shown.length === all.length ? null : (
          <AppButton
            variant="secondary"
            size="xs"
            onClick={() => {
              setLimit(limit + MORE_ROWS);
            }}
          >
            {t("search.showMore")}
          </AppButton>
        )}
      </>
    );
  };

  return (
    <div>
      {/* The fold's button is no heading, and the page's other lists have one. */}
      {place === "documents" ? <h3 className="sr-only">{t("batches.list.title")}</h3> : null}
      <SidebarShelf
        storageKey={`dmw.batches.shelf.${place}`}
        title={
          state.status === "failed"
            ? t("batches.list.title")
            : t("batches.list.titleWithTotal", { count: state.value.total })
        }
        note={state.status === "failed" ? undefined : ownNeeds(state.value.own, t)}
        openByDefault={place === "documents"}
      >
        {(open) => (state.status === "failed" ? null : rowsWithin(state.value, open ? limit : 0))}
      </SidebarShelf>
      {state.status === "failed" ? (
        <ErrorNotice
          error={state.error}
          compact={true}
          onRetry={() => {
            rereadProjectBatches(projectId);
          }}
        />
      ) : null}
    </div>
  );
}

/** What the person's own batches need, the most pressing first, as the server counts them; nothing when none runs. */
function ownNeeds(own: BatchListings["own"], t: TFunction): string | undefined {
  if (own.waitingForHuman > 0) return t("batches.list.ownWaiting", { count: own.waitingForHuman });
  if (own.paused > 0) return t("batches.list.ownPaused", { count: own.paused });
  return own.running > 0 ? t("batches.list.ownRunning", { count: own.running }) : undefined;
}
