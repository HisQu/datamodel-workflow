import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { parseDocumentVersionRef } from "../../../shared/references/contentReferences";
import { formatTimeAgo } from "../../../shared/formatting/relativeTimes";
import { useDocumentLabel } from "../../sources";
import ThreadStatusBadge from "../status/ThreadStatusBadge";
import type { RunlessItem } from "./runlessWaiting";

/** A waiting item no listed Run belongs to, as a Run's row (IM-THREADS): its title, its one state, Input, and its time. */
export default function WaitingItemRow({ item }: { item: RunlessItem }) {
  const { i18n } = useTranslation();
  const document = useDocumentLabel(item.document === null ? null : parseDocumentVersionRef(item.document));
  const title = item.title ?? document;
  return (
    <li>
      <Link to={item.href} className="app-nav-item block space-y-0.5 px-2 py-1.5 text-sm">
        <span className="line-clamp-2 block break-words pl-3.5 font-medium leading-snug" title={title}>{title}</span>
        <span className="flex items-center gap-x-1.5 pl-3.5">
          <ThreadStatusBadge status="input" compact={true} />
          <span className="app-text-muted ml-auto text-xs">{formatTimeAgo(item.at, i18n.resolvedLanguage)}</span>
        </span>
      </Link>
    </li>
  );
}
