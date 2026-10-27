import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import type { LibrarySearchItem } from "../../../api/content/searchApi";
import EmptyState from "../../../ui/feedback/EmptyState";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import type { LoadState } from "../../../shared/loading/useLoad";

interface ArtifactResultListProps {
  results: LoadState<readonly LibrarySearchItem[]>;
  onRetry: () => void;
  compact: boolean;
  /** The user has proposed artifacts, which the search (at `main`) leaves out. */
  hidesProposed: boolean;
  /** The library's own row for one item; the list does not decide how an item links. */
  renderRow: (item: LibrarySearchItem) => ReactNode;
}

/** The artifacts the search or the type filter found, or why there are none. */
export default function ArtifactResultList({ results, onRetry, compact, hidesProposed, renderRow }: ArtifactResultListProps) {
  const { t } = useTranslation();
  if (results.status !== "loaded") return <LoadStatus state={results} loadingLabel={t("search.searching")} onRetry={onRetry} compact={compact} />;
  return (
    <>
      {results.value.length === 0 ? (
        <EmptyState>{t("search.noHits")}</EmptyState>
      ) : (
        <ul className={compact ? "space-y-1" : "space-y-2"}>{results.value.map(renderRow)}</ul>
      )}
      {hidesProposed ? <EmptyState size="small">{t("search.artifacts.mainOnly")}</EmptyState> : null}
    </>
  );
}
