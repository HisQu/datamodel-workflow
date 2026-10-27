import { useCallback, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { listForks } from "../../../api/threads/threadsApi";
import { appPaths } from "../../../shared/routing/appPaths";
import { formatDateTime } from "../../../shared/formatting/dateTimes";
import { useLoad } from "../../../shared/loading/useLoad";
import { formatThreadEntryRef, parseThreadEntryRef } from "../../../shared/references/threadReferences";
import CopyReference from "../../../ui/content/CopyReference";
import HostingLine from "../hosting/HostingLine";
import { parseToolCallDisplay, setToolCallDisplay, TOOL_CALL_DISPLAYS, useToolCallDisplay } from "../preferences/toolCallDisplay";
import ThreadStatusBadge from "../status/ThreadStatusBadge";
import type { ThreadDisplayStatus } from "../status/threadStatus";
import ThreadSubjectLink from "./ThreadSubjectLink";
import { useThreadContext } from "./threadPageContext";
import Field from "../../../ui/forms/Field";

interface ThreadHeaderProps {
  status: ThreadDisplayStatus;
  lastEntryNumber: number;
  actions: ReactNode;
}

/** Statuses the hosting line says in its own words (F55): no chip for them. */
const SAID_BY_HOSTING_LINE: ReadonlySet<ThreadDisplayStatus> = new Set<ThreadDisplayStatus>(["live", "saved"]);

/** Title and status, where it runs, where the Thread came from and what forked from it. */
export default function ThreadHeader({ status, lastEntryNumber, actions }: ThreadHeaderProps) {
  const { t, i18n } = useTranslation();
  const { threadId, overview } = useThreadContext();
  const toolCallDisplay = useToolCallDisplay(threadId);
  const imported = overview.importedExample;
  const parent = overview.parent === null ? null : parseThreadEntryRef(overview.parent);

  return (
    <header className="space-y-2">
      <div className="flex flex-wrap items-start gap-2">
        <h2 className="app-title min-w-0 flex-1 text-xl font-bold">{overview.title}</h2>
        {SAID_BY_HOSTING_LINE.has(status) ? null : <ThreadStatusBadge status={status} />}
      </div>
      {overview.bindings.subject === null ? null : <ThreadSubjectLink subject={overview.bindings.subject} />}
      <div className="flex flex-wrap items-center gap-x-2">
        <HostingLine lastEntryNumber={lastEntryNumber} />
        <CopyReference value={formatThreadEntryRef({ threadId, number: lastEntryNumber })} label={t("threads.header.referenceHint")} />
      </div>
      {imported === null ? null : (
        <p className="app-text-muted text-xs" role="note">
          {t("threads.header.importedExample", {
            date: formatDateTime(imported.recordedAt, i18n.resolvedLanguage),
            model: imported.model,
          })}
        </p>
      )}
      {parent === null ? null : (
        <p className="app-text-muted text-xs">
          {t("threads.header.forkOf")}{" "}
          <Link to={appPaths.thread(parent.threadId, parent.number)} className="app-link" title={overview.parent ?? undefined}>
            {t("threads.header.forkOfEntry", { number: parent.number })}
          </Link>
        </p>
      )}
      <ForkLinks threadId={threadId} />
      <div className="flex flex-wrap items-center gap-2 pt-1">
        {actions}
        <Field layout="inline" label={t("threads.toolCalls.label")} className="app-text-muted ml-auto">
          {(control) => (
            <select {...control} className="app-input app-select py-1 text-xs" value={toolCallDisplay} onChange={(event) => { setToolCallDisplay(parseToolCallDisplay(event.target.value), threadId); }}>
              {TOOL_CALL_DISPLAYS.map((option) => <option key={option} value={option}>{t(`threads.toolCalls.${option}`)}</option>)}
            </select>
          )}
        </Field>
      </div>
    </header>
  );
}

function ForkLinks({ threadId }: { threadId: string }) {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => listForks(threadId, signal), [threadId]);
  const { state } = useLoad(load);
  if (state.status !== "loaded" || state.value.length === 0) {
    return null;
  }
  return (
    <p className="app-text-muted flex flex-wrap gap-x-2 text-xs">
      <span>{t("threads.header.forks", { count: state.value.length })}</span>
      {state.value.map((fork) => (
        <Link key={fork.threadId} to={appPaths.thread(fork.threadId)} className="app-link">
          {fork.title}
          {fork.parent === null ? null : ` (#${String(parseThreadEntryRef(fork.parent)?.number ?? "")})`}
        </Link>
      ))}
    </p>
  );
}
