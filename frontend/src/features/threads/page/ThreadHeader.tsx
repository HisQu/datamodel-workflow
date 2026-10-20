import { useCallback, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { listForks } from "../../../api/threads/threadsApi";
import { appPaths } from "../../../app/appPaths";
import { formatDateTime } from "../../../shared/formatting/dateTimes";
import { useLoad } from "../../../shared/loading/useLoad";
import { formatThreadEntryRef, parseThreadEntryRef } from "../../../shared/references/threadReferences";
import AppButton from "../../../ui/buttons/AppButton";
import { routeLabel } from "../entries/routeLabels";
import ThreadStatusBadge from "../status/ThreadStatusBadge";
import ThreadSubjectLink from "./ThreadSubjectLink";
import type { ThreadDisplayStatus } from "../status/threadStatus";
import { useThreadContext } from "./threadPageContext";

interface ThreadHeaderProps {
  status: ThreadDisplayStatus;
  connectorOnline: boolean;
  lastEntryNumber: number;
  actions: ReactNode;
}

/** Title, status, host and connector, where the Thread came from and what forked from it. */
export default function ThreadHeader({ status, connectorOnline, lastEntryNumber, actions }: ThreadHeaderProps) {
  const { t, i18n } = useTranslation();
  const { threadId, overview, nameOf } = useThreadContext();
  const imported = overview.importedExample;
  const parent = overview.parent === null ? null : parseThreadEntryRef(overview.parent);
  const route = overview.settings.route;
  const connector =
    overview.attachedConnector === null
      ? t("threads.header.noConnector")
      : connectorOnline
        ? t("threads.header.connectorOnline")
        : t("threads.header.connectorOffline");

  return (
    <header className="space-y-2">
      <div className="flex flex-wrap items-start gap-2">
        <h2 className="app-title min-w-0 flex-1 text-xl font-bold">{overview.title}</h2>
        <ThreadStatusBadge status={status} />
      </div>
      {overview.bindings.subject === null ? null : <ThreadSubjectLink subject={overview.bindings.subject} />}
      <p className="app-text-muted flex flex-wrap items-center gap-x-3 gap-y-1 text-xs">
        <span>{t("threads.header.host", { host: nameOf(overview.host) })}</span>
        <span>{connector}</span>
        <span>{route === null ? t("threads.header.noRoute") : routeLabel(route, t)}</span>
        <CopyReference reference={formatThreadEntryRef({ threadId, number: lastEntryNumber })} />
      </p>
      {imported === null ? null : (
        <p className="app-text-muted text-xs" role="note">
          {t("threads.header.importedExample", {
            date: formatDateTime(imported.recordedAt, i18n.resolvedLanguage),
            model: imported.model,
            connector: imported.connectorVersion,
          })}
        </p>
      )}
      {parent === null ? null : (
        <p className="app-text-muted text-xs">
          {t("threads.header.forkOf")}{" "}
          <Link to={appPaths.thread(parent.threadId, parent.number)} className="app-link font-mono">{overview.parent}</Link>
        </p>
      )}
      <ForkLinks threadId={threadId} />
      <div className="flex flex-wrap items-center gap-2">{actions}</div>
    </header>
  );
}

function CopyReference({ reference }: { reference: string }) {
  const { t } = useTranslation();
  const [copied, setCopied] = useState(false);
  return (
    <AppButton
      variant="ghost"
      size="xs"
      title={t("threads.header.referenceHint")}
      onClick={() => {
        void navigator.clipboard.writeText(reference).then(() => {
          setCopied(true);
          setTimeout(() => { setCopied(false); }, 1500);
        });
      }}
    >
      <span className="font-mono">{copied ? t("threads.entry.copied") : reference}</span>
    </AppButton>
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
