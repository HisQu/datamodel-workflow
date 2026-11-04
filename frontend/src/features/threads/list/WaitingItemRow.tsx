import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { parseDocumentVersionRef } from "../../../shared/references/contentReferences";
import { formatTimeAgo } from "../../../shared/formatting/relativeTimes";
import { useDocumentLabel } from "../../sources";
import ThreadStatusBadge from "../status/ThreadStatusBadge";
import type { RunlessItem } from "./runlessWaiting";

/**
 * A waiting item no shown Run row covers, as a Run's row (IM-THREADS; Johannes, 4 Nov 23:17): its name over two lines,
 * then the meta line, its state and its time. What waits for the person reads Input; the person's own proposal, waiting
 * on others, has no state of theirs.
 */
export default function WaitingItemRow({ item, waitsForMe = true }: { item: RunlessItem; waitsForMe?: boolean }) {
  const { i18n } = useTranslation();
  const document = useDocumentLabel(item.document === null ? null : parseDocumentVersionRef(item.document));
  const title = item.title ?? document;
  return (
    <li>
      <Link to={item.href} className="app-nav-item block space-y-0.5 px-2 py-1.5 text-sm">
        <span className="line-clamp-2 block break-words font-medium leading-snug" title={title}>{title}</span>
        <span className="flex items-center gap-x-1.5">
          {waitsForMe ? <ThreadStatusBadge status="input" compact={true} /> : null}
          <span className="app-text-muted ml-auto text-xs">{formatTimeAgo(item.at, i18n.resolvedLanguage)}</span>
        </span>
      </Link>
    </li>
  );
}
