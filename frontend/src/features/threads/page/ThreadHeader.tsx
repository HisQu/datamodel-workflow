import { useCallback, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import type { ThreadOverview } from "../../../api/threads/threadDecoders";
import { listForks } from "../../../api/threads/threadsApi";
import { appPaths } from "../../../shared/routing/appPaths";
import { formatDateTime } from "../../../shared/formatting/dateTimes";
import { useLoad } from "../../../shared/loading/useLoad";
import { formatThreadEntryRef, parseThreadEntryRef } from "../../../shared/references/threadReferences";
import CopyReference from "../../../ui/content/CopyReference";
import { routeLabel } from "../entries/routeLabels";
import { parseToolCallDisplay, setToolCallDisplay, TOOL_CALL_DISPLAYS, useToolCallDisplay } from "../preferences/toolCallDisplay";
import ThreadStatusBadge from "../status/ThreadStatusBadge";
import type { ThreadDisplayStatus } from "../status/threadStatus";
import ThreadSubjectLink from "./ThreadSubjectLink";
import { useThreadContext } from "./threadPageContext";
import Field from "../../../ui/forms/Field";

interface ThreadHeaderProps {
  status: ThreadDisplayStatus;
  connectorOnline: boolean;
  lastEntryNumber: number;
  actions: ReactNode;
}

/** Title and status, who hosts it on what, where the Thread came from and what forked from it. */
export default function ThreadHeader({ status, connectorOnline, lastEntryNumber, actions }: ThreadHeaderProps) {
  const { t, i18n } = useTranslation();
  const { threadId, overview } = useThreadContext();
  const toolCallDisplay = useToolCallDisplay(threadId);
  const imported = overview.importedExample;
  const parent = overview.parent === null ? null : parseThreadEntryRef(overview.parent);

  return (
    <header className="space-y-2">
      <div className="flex flex-wrap items-start gap-2">
        <h2 className="app-title min-w-0 flex-1 text-xl font-bold">{overview.title}</h2>
        <ThreadStatusBadge status={status} />
      </div>
      {overview.bindings.subject === null ? null : <ThreadSubjectLink subject={overview.bindings.subject} />}
      <p className="app-text-muted flex flex-wrap items-center gap-x-2 text-xs">
        <HostingSentence overview={overview} connectorOnline={connectorOnline} />
        <CopyReference value={formatThreadEntryRef({ threadId, number: lastEntryNumber })} label={t("threads.header.referenceHint")} />
      </p>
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

/**
 * Who hosts the Thread and what runs it, in one sentence: "On your connector, with agent
 * claude-code". An offline connector runs nothing, so it names no agent.
 */
function HostingSentence({ overview, connectorOnline }: { overview: ThreadOverview; connectorOnline: boolean }) {
  const { t } = useTranslation();
  const { viewerIsHost, nameOf } = useThreadContext();
  const keys = viewerIsHost ? HOSTING_KEYS.yours : HOSTING_KEYS.others;
  const host = nameOf(overview.host);
  const connection = overview.attachedConnector === null ? "detached" : connectorOnline ? "online" : "offline";
  const hosting = t(keys[connection], { host });
  const route = overview.settings.route;
  return <span>{route === null || connection === "offline" ? hosting : t("threads.header.hosting.withRoute", { hosting, route: routeLabel(route, t) })}</span>;
}

const HOSTING_KEYS = {
  yours: {
    online: "threads.header.hosting.yours.online",
    offline: "threads.header.hosting.yours.offline",
    detached: "threads.header.hosting.yours.detached",
  },
  others: {
    online: "threads.header.hosting.others.online",
    offline: "threads.header.hosting.others.offline",
    detached: "threads.header.hosting.others.detached",
  },
} as const;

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
