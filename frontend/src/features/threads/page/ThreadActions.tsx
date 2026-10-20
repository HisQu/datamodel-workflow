import { DocumentTextIcon, ShareIcon } from "@heroicons/react/24/outline";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useLocation, useNavigate } from "react-router";
import type { StepProgressState } from "../../../api/threads/threadDecoders";
import { closeThread, detachConnector, reopenThread } from "../../../api/threads/threadHostingApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { chosenProjectPermits, useProjects } from "../../../projects/projectContext";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import { classNames } from "../../../ui/styles/classNames";
import StartBatchDialog from "../../batches/StartBatchDialog";
import SaveAsWorkflowDialog from "../../workflowSaving/SaveAsWorkflowDialog";
import type { ThreadPageBeside } from "../beside/besidePanes";
import type { MemberCandidate } from "../composer/mentions";
import { notifyThreadListChanged } from "../data/threadListEvents";
import { entryAnchor } from "../entries/entryAnchors";
import AttachConnectorDialog from "../hosting/AttachConnectorDialog";
import HandOffDialog from "../hosting/HandOffDialog";
import ActionMenu, { type ActionMenuItem } from "./ActionMenu";
import { threadActionLayout, type ThreadMenuAction, type ThreadPrimaryAction } from "./threadActionLayout";
import { useThreadContext } from "./threadPageContext";
import type { StepRunner } from "./useStepRunner";

interface ThreadActionsProps {
  lastEntryNumber: number;
  members: readonly MemberCandidate[];
  progress: Readonly<Record<string, StepProgressState>>;
  runner: StepRunner;
  /** Panes that can open beside this Thread; `null` where the view itself is beside something. */
  beside: { readonly open: ThreadPageBeside | null; readonly toggle: (pane: ThreadPageBeside) => void } | null;
}

type OpenDialog = "attach" | "handOff" | "batch" | "saveAsWorkflow" | null;

/**
 * What can be done with the Thread, by weight (design review item 2): one primary action
 * for its state, Fork, and the rest in "More": the host goes live or offline, changes the
 * agent, hands off and closes or reopens (T-8, T-9). The panes beside the Thread are
 * toggles at the edge, since they change the layout, not the Thread (UX §4.4).
 */
export default function ThreadActions({ lastEntryNumber, members, progress, runner, beside }: ThreadActionsProps) {
  const { t } = useTranslation();
  const { threadId, overview, viewerIsHost, onForkAt, mayWrite, openTurn, openHumanStepEntry, stepName } = useThreadContext();
  const projects = useProjects();
  const navigate = useNavigate();
  const location = useLocation();
  const [dialog, setDialog] = useState<OpenDialog>(null);
  const { state, submit } = useSubmission();
  const busy = state.status === "submitting" || runner.state.status === "submitting";
  // A batch runs this Thread's vetted Workflow, route and profile on its connector (UC-8).
  const batchSource =
    viewerIsHost && overview.workflow !== null && overview.attachedConnector !== null && overview.bindings.corpus_version !== null && overview.settings.route !== null
      ? {
          projectId: overview.projectId,
          threadId,
          title: overview.title,
          workflow: overview.workflow,
          contentVersion: overview.bindings.content_version,
          corpusVersion: overview.bindings.corpus_version,
          threadSettings: overview.settings,
          connectorId: overview.attachedConnector,
        }
      : null;
  const layout = threadActionLayout({
    state: overview.state,
    viewerIsHost,
    mayWrite,
    turnOpen: openTurn !== null,
    openHumanStepEntry,
    followedWorkflowProgress: overview.workflow !== null && overview.workflowActive && !overview.workflowCompleted ? progress : null,
    mayFork: onForkAt !== null,
    maySaveAsWorkflow: chosenProjectPermits(projects, "propose_change"),
    mayRunOnManyDocuments: batchSource !== null,
  });

  const hosting = (action: (id: string) => Promise<unknown>) => {
    submit(async () => {
      await action(threadId);
      notifyThreadListChanged();
    });
  };
  const goToEntry = (entry: number) => {
    const element = document.getElementById(entryAnchor(entry));
    if (element === null) {
      void navigate({ search: location.search, hash: `#${String(entry)}` });
      return;
    }
    element.scrollIntoView({ block: "center" });
    // The answer's own controls, not the entry's copy and fork buttons in its header.
    (element.querySelector<HTMLElement>("textarea, input, select") ?? element.querySelector<HTMLElement>(".app-button-primary"))?.focus({ preventScroll: true });
  };

  const runPrimary = (action: ThreadPrimaryAction) => {
    switch (action.kind) {
      case "reopen":
        hosting(reopenThread);
        return;
      case "goLive":
        setDialog("attach");
        return;
      case "answerHumanStep":
        goToEntry(action.entry);
        return;
      case "runStep":
        runner.run(action.stepKey);
    }
  };
  const primaryLabel = (action: ThreadPrimaryAction): string => {
    switch (action.kind) {
      case "reopen":
        return t("threads.actions.reopen");
      case "goLive":
        return t("threads.actions.goLive");
      case "answerHumanStep":
        return t("threads.actions.answerStep");
      case "runStep":
        return t("threads.actions.runStep", { step: stepName(action.stepKey) });
    }
  };
  const menuItem = (action: ThreadMenuAction): ActionMenuItem => {
    const item = (onSelect: () => void, disabled = false) => ({ id: action, label: t(MENU_LABEL_KEYS[action]), onSelect, disabled });
    switch (action) {
      case "goLive":
      case "changeAgent":
        return item(() => { setDialog("attach"); });
      case "goOffline":
        return item(() => { hosting(detachConnector); }, busy);
      case "handOff":
        return item(() => { setDialog("handOff"); });
      case "saveAsWorkflow":
        return item(() => { setDialog("saveAsWorkflow"); });
      case "runOnManyDocuments":
        return item(() => { setDialog("batch"); });
      case "close":
        return item(() => { hosting(closeThread); }, busy);
      case "reopen":
        return item(() => { hosting(reopenThread); }, busy);
    }
  };

  return (
    <>
      {layout.primary === null ? null : (
        <AppButton variant="primary" size="sm" disabled={busy} onClick={() => { if (layout.primary !== null) runPrimary(layout.primary); }}>
          {primaryLabel(layout.primary)}
        </AppButton>
      )}
      {onForkAt === null ? null : (
        <AppButton variant={layout.forkLeads ? "primary" : "secondary"} size="sm" onClick={() => { onForkAt(lastEntryNumber); }}>
          {t("threads.fork.atLatest")}
        </AppButton>
      )}
      <ActionMenu label={t("threads.actions.more")} items={layout.menu.map(menuItem)} />
      {beside === null ? null : (
        <span className="ml-auto flex items-center gap-1" role="group" aria-label={t("threads.beside.label")}>
          {overview.bindings.subject === null ? null : (
            <BesideToggle pressed={beside.open === "source"} onToggle={() => { beside.toggle("source"); }} label={t("threads.beside.source")} icon="document" />
          )}
          <BesideToggle pressed={beside.open === "ontology"} onToggle={() => { beside.toggle("ontology"); }} label={t("threads.beside.ontology")} icon="ontology" />
        </span>
      )}
      {state.status === "failed" ? <ErrorNotice error={state.error} compact={true} className="w-full text-xs" /> : null}
      {dialog === "attach" ? <AttachConnectorDialog lastEntryNumber={lastEntryNumber} onClose={() => { setDialog(null); }} /> : null}
      {dialog === "batch" && batchSource !== null ? <StartBatchDialog source={batchSource} onClose={() => { setDialog(null); }} /> : null}
      {dialog === "handOff" ? <HandOffDialog members={members} lastEntryNumber={lastEntryNumber} onClose={() => { setDialog(null); }} /> : null}
      {dialog === "saveAsWorkflow" ? <SaveAsWorkflowDialog threadId={threadId} onClose={() => { setDialog(null); }} /> : null}
    </>
  );
}

const MENU_LABEL_KEYS: Record<ThreadMenuAction, string> = {
  goLive: "threads.actions.goLive",
  changeAgent: "threads.actions.changeAgent",
  goOffline: "threads.actions.detach",
  handOff: "threads.actions.handOff",
  saveAsWorkflow: "workflowSaving.open",
  runOnManyDocuments: "batches.start.open",
  close: "threads.actions.close",
  reopen: "threads.actions.reopen",
};

const BESIDE_ICONS = { document: DocumentTextIcon, ontology: ShareIcon } as const;

/** A pane beside the Thread, on or off: pressed while it is open. */
function BesideToggle({ pressed, onToggle, label, icon }: { pressed: boolean; onToggle: () => void; label: string; icon: keyof typeof BESIDE_ICONS }) {
  const Icon = BESIDE_ICONS[icon];
  return (
    <AppButton variant="ghost" size="sm" aria-pressed={pressed} className={classNames(pressed && "app-topbar-nav-button-active")} onClick={onToggle}>
      <Icon className="h-4 w-4" aria-hidden="true" />
      {label}
    </AppButton>
  );
}
