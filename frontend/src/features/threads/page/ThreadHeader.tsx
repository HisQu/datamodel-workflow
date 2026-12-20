import { PencilSquareIcon } from "@heroicons/react/24/outline";
import { useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { appPaths } from "../../../shared/routing/appPaths";
import { formatDateTime } from "../../../shared/formatting/dateTimes";
import { useTabTitle, WorkspaceLink } from "../../../shell/workspace";
import { formatThreadEntryRef, parseThreadEntryRef } from "../../../shared/references/threadReferences";
import ForkLink from "./ForkLink";
import IconButton from "../../../ui/buttons/IconButton";
import CopyReference from "../../../ui/content/CopyReference";
import RenameThreadDialog from "../hosting/RenameThreadDialog";
import HostingLine from "../hosting/HostingLine";
import { ShownHostOffer } from "../hosting/HostOfferPanel";
import RunGraphButton from "../runGraph/RunGraphButton";
import { ThreadDefaultRunsWith } from "../llmChoice/RunsWithCard";
import ThreadStatusBadge from "../status/ThreadStatusBadge";
import type { ThreadDisplayStatus } from "../status/threadStatus";
import ThreadSubjectLink from "./ThreadSubjectLink";
import { useThreadContext } from "./threadPageContext";
import { actionDecision, allows, forkAtLatestLacking } from "./viewerActions";
import { blockedWaitText } from "../status/requestWaitWords";
import { forkPastHeldStep } from "./threadForks";

interface ThreadHeaderProps {
  status: ThreadDisplayStatus;
  lastEntryNumber: number;
  actions: ReactNode;
}

/**
 * Title and status; then one row (F67): where it runs, its reference, its Workflow and what
 * can be done with it; below, where the Thread came from and what forked from it.
 */
export default function ThreadHeader({ status, lastEntryNumber, actions }: ThreadHeaderProps) {
  const { t, i18n } = useTranslation();
  const { threadId, overview, viewerIsHost, nameOf, onForkAt, forks } = useThreadContext();
  const waiting = overview.projection.open_human_step;
  const imported = overview.importedExample;
  const parent = overview.parent === null ? null : parseThreadEntryRef(overview.parent);
  useTabTitle({ kind: "thread", name: overview.title });
  const hostName = viewerIsHost ? null : nameOf(overview.host);
  // The badge says what the waiting step says to this viewer, where nobody answers it there; once a fork completed the
  // process schema where its host can't answer it, that leads the step, and the badge says so (walk 5 on 09cfe156d, h1;
  // Sol on a7efba949 and e0eb24fe2).
  const mayFork = onForkAt !== null && !forkAtLatestLacking(overview.viewer);
  const answering = actionDecision(overview.viewer, "answer_request");
  const completedInFork =
    waiting != null && forkPastHeldStep(answering, viewerIsHost, overview.projectId, forks, overview.workflow) !== null;
  const blocked =
    waiting == null || completedInFork ? null : blockedWaitText(answering, overview.projectId, hostName, mayFork, t);

  return (
    <header className="space-y-2">
      <div className="flex flex-wrap items-start gap-2">
        <h2 className="app-title min-w-0 flex-1 text-xl font-bold">{overview.title}</h2>
        {allows(overview.viewer, "rename") ? <RenameButton lastEntryNumber={lastEntryNumber} /> : null}
        {/* Its connection the hosting line says in its own words (F55). */}
        <ThreadStatusBadge
          status={status}
          waiting={waiting ?? null}
          hostName={hostName}
          blocked={blocked}
          completedInFork={completedInFork}
        />
      </div>
      {overview.bindings.subject === null ? null : <ThreadSubjectLink subject={overview.bindings.subject} />}
      <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
        {/* Where it runs, and the host role's controls; the line says where only where a step runs on a DMW Connector. */}
        <HostingLine lastEntryNumber={lastEntryNumber} />
        {/* An offer of its host role to you, wherever the Run runs. */}
        <ShownHostOffer lastEntryNumber={lastEntryNumber} />
        <CopyReference
          value={formatThreadEntryRef({ threadId, number: lastEntryNumber })}
          label={t("threads.header.referenceHint")}
        />
        <WorkflowLink />
        {/* The Run's own graph, beside the Workflow it follows (F149, F131). */}
        {overview.workflow === null ? null : <RunGraphButton threadId={threadId} />}
        <div className="ml-auto flex flex-wrap items-center gap-2">{actions}</div>
      </div>
      {/* Where it runs is the hosting line's; with what, the Thread's "Runs with" (W-07), where an LLM works in it. */}
      {overview.state === "closed" || !overview.needs.llm ? null : <ThreadDefaultRunsWith />}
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
          <WorkspaceLink
            route={appPaths.thread(parent.threadId, parent.number)}
            className="app-link app-link-cue-away"
            title={overview.parent ?? undefined}
          >
            {t("threads.header.forkOfEntry", { number: parent.number })}
          </WorkspaceLink>
        </p>
      )}
      <ForkLinks />
    </header>
  );
}

/** Rename the Thread (F68): its host, for everyone in it. */
function RenameButton({ lastEntryNumber }: { lastEntryNumber: number }) {
  const { t } = useTranslation();
  const { threadId, overview } = useThreadContext();
  const [renaming, setRenaming] = useState(false);
  return (
    <>
      <IconButton
        label={t("threads.rename.title")}
        title={t("threads.rename.title")}
        onClick={() => {
          setRenaming(true);
        }}
        className="h-7 w-7 p-1"
      >
        <PencilSquareIcon className="h-4 w-4" />
      </IconButton>
      {renaming ? (
        <RenameThreadDialog
          threadId={threadId}
          title={overview.title}
          lastEntryNumber={lastEntryNumber}
          onClose={() => {
            setRenaming(false);
          }}
        />
      ) : null}
    </>
  );
}

/** The Thread's Workflow, opened beside it: where its steps are edited and saved (F67). */
function WorkflowLink() {
  const { t } = useTranslation();
  const { overview, workflowName } = useThreadContext();
  const workflow = overview.workflow;
  if (workflow === null) return null;
  return (
    <WorkspaceLink
      route={appPaths.workflow(workflow)}
      placement="content"
      className="app-link app-link-cue-away text-xs"
      title={workflow}
    >
      {workflowName === null ? t("threads.workflow.unnamed") : t("threads.header.workflow", { name: workflowName })}
    </WorkspaceLink>
  );
}

function ForkLinks() {
  const { t } = useTranslation();
  const { forks } = useThreadContext();
  if (forks == null || forks.length === 0) {
    return null;
  }
  return (
    <p className="app-text-muted flex flex-wrap gap-x-2 text-xs">
      <span>{t("threads.header.forks", { count: forks.length })}</span>
      {forks.map((fork) => (
        <ForkLink key={fork.threadId} fork={fork} />
      ))}
    </p>
  );
}
