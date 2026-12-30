import { useTranslation } from "react-i18next";
import type { BatchListing } from "../../../api/threads/batchListingApi";
import { WorkspaceLink } from "../../../shell/workspace";
import { formatDateTime } from "../../../shared/formatting/dateTimes";
import { appPaths } from "../../../shared/routing/appPaths";
import { classNames } from "../../../ui/styles/classNames";

/** The states a row names; in the others its counts say it. */
const NAMED_STATES: ReadonlySet<string> = new Set(["planned", "running", "paused", "cancelled"]);

interface BatchListRowProps {
  readonly batch: BatchListing;
  /** Who started it, when that is someone else. */
  readonly starter: string | null;
  /** Another row shown has the same title: the creation time tells them apart. */
  readonly dated: boolean;
  /** This tab has it open. */
  readonly selected: boolean;
}

/** One batch, as a Run's row: its title over two lines, how far it has come, and what in it needs someone. */
export default function BatchListRow({ batch, starter, dated, selected }: BatchListRowProps) {
  const { t, i18n } = useTranslation();
  const { counts } = batch;
  const progress = [
    NAMED_STATES.has(batch.state) ? t(`batches.state.${batch.state}`) : null,
    t("batches.list.progress", { done: counts.done, count: batch.unitCount }),
    starter,
    dated ? formatDateTime(batch.createdAt, i18n.resolvedLanguage) : null,
  ];
  const needs = [
    counts.waiting_for_human > 0 ? t("batches.list.needInput", { count: counts.waiting_for_human }) : null,
    counts.failed > 0 ? t("batches.list.failed", { count: counts.failed }) : null,
  ];
  return (
    <li>
      <WorkspaceLink
        route={appPaths.batch(batch.batchId)}
        className={classNames("app-nav-item block space-y-0.5 px-2 py-1.5 text-sm", selected && "app-nav-item-active")}
        aria-current={selected ? "page" : undefined}
      >
        <span className="line-clamp-2 block break-words font-medium leading-snug" title={batch.title}>
          {batch.title}
        </span>
        {[progress, needs]
          .map((facts) => facts.filter((fact) => fact !== null).join(" · "))
          .filter((line) => line !== "")
          .map((line) => (
            <span key={line} className="app-text-muted block break-words text-xs">
              {line}
            </span>
          ))}
      </WorkspaceLink>
    </li>
  );
}
