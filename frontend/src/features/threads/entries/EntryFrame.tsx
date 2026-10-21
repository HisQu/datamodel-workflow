import { ArrowsRightLeftIcon, LinkIcon } from "@heroicons/react/24/outline";
import { useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import type { ThreadEntry } from "../../../api/threads/liveMessages";
import { formatDateTime } from "../../../shared/formatting/dateTimes";
import { formatThreadEntryRef } from "../../../shared/references/threadReferences";
import IconButton from "../../../ui/buttons/IconButton";
import { classNames } from "../../../ui/styles/classNames";
import { useThreadContext } from "../page/threadPageContext";
import { ENTRY_BODY_ATTRIBUTE } from "../../memories/keep/selectionPassages";
import { entryAnchor } from "./entryAnchors";

export type EntryLayout = "card" | "line";

interface EntryFrameProps {
  entry: ThreadEntry;
  /** Who wrote it, as shown. */
  authorLabel: string;
  layout: EntryLayout;
  /** An agent's or a person's words: drawn as a message. */
  tone?: "person" | "agent" | "system";
  children: ReactNode;
}

/**
 * One entry of the log: its author, time and number, and what anyone can do with it: copy
 * its exact reference `<thread>#<n>` (FR-THREAD-8) and fork the Thread there (FR-THREAD-2).
 * A card's content is marked so selected text can be kept as a memory (memory.md MEM-2).
 * The entry's own Thread is named, so an inherited entry of a fork cites its parent.
 */
export default function EntryFrame({ entry, authorLabel, layout, tone = "system", children }: EntryFrameProps) {
  const { highlightedEntry } = useThreadContext();
  const highlighted = highlightedEntry === entry.number;

  if (layout === "line") {
    return (
      <li id={entryAnchor(entry.number)} className={classNames("group flex items-center gap-2 px-2 py-1 text-xs", highlighted && "app-warning-highlight")}>
        <div className="app-text-muted min-w-0 flex-1">{children}</div>
        <EntryTools entry={entry} />
      </li>
    );
  }
  return (
    <li
      id={entryAnchor(entry.number)}
      className={classNames(
        "group app-card space-y-2 p-3",
        tone === "agent" && "border-l-4 border-l-[var(--app-accent)]",
        tone === "system" && "app-card-muted",
        highlighted && "app-warning-highlight",
      )}
    >
      <div className="flex items-center gap-2">
        <span className="app-title min-w-0 flex-1 truncate text-sm font-semibold">{authorLabel}</span>
        <EntryTools entry={entry} />
      </div>
      {/* The drawn text a person may select and keep as a memory. */}
      <div {...{ [ENTRY_BODY_ATTRIBUTE]: entry.number }} className="space-y-2">{children}</div>
    </li>
  );
}

/** An entry's copy and fork buttons (shown on hover or focus), its time and number. */
export function EntryTools({ entry }: { entry: ThreadEntry }) {
  const { t, i18n } = useTranslation();
  const { onForkAt } = useThreadContext();
  const [copied, setCopied] = useState(false);
  const reference = formatThreadEntryRef({ threadId: entry.thread_id, number: entry.number });

  const copyReference = () => {
    void navigator.clipboard.writeText(reference).then(() => {
      setCopied(true);
      setTimeout(() => { setCopied(false); }, 1500);
    });
  };

  const actions = (
    <span className="flex items-center gap-0.5 opacity-0 transition-opacity focus-within:opacity-100 group-hover:opacity-100">
      <IconButton label={copied ? t("threads.entry.copied") : t("threads.entry.copyReference", { reference })} title={reference} onClick={copyReference} className="h-6 w-6 p-1">
        <LinkIcon className="h-3.5 w-3.5" />
      </IconButton>
      {onForkAt === null ? null : (
        <IconButton label={t("threads.entry.forkHere", { number: entry.number })} onClick={() => { onForkAt(entry.number); }} className="h-6 w-6 p-1">
          <ArrowsRightLeftIcon className="h-3.5 w-3.5" />
        </IconButton>
      )}
    </span>
  );
  const meta = (
    <span className="app-text-muted flex shrink-0 items-center gap-1.5 text-[11px]">
      <time dateTime={entry.at}>{formatDateTime(entry.at, i18n.resolvedLanguage)}</time>
      <span className="font-mono" title={reference}>#{entry.number}</span>
      {copied ? <span role="status">{t("threads.entry.copied")}</span> : null}
    </span>
  );
  return (
    <>
      {actions}
      {meta}
    </>
  );
}
