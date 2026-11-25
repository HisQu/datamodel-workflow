import { useTranslation } from "react-i18next";
import AppButton from "../../../ui/buttons/AppButton";
import BlockedState from "../../../ui/feedback/BlockedState";
import { requirementOf } from "../../../ui/feedback/requirement";
import { appPaths } from "../../../shared/routing/appPaths";
import NewThreadBlocked from "../../threads/list/NewThreadBlocked";
import { editIntent, useEntryStartDecision, useNewThread, useThreadPreparation, type EditWay } from "../../threads/prepare";

interface WorkflowActionsProps {
  projectId: string;
  /** The Workflow version shown: `<item id>@<version>`. */
  reference: string;
  name: string;
}

/**
 * What the user does with a Workflow version (design review #1). Running it is the page's
 * job: a Thread is a Workflow run, so "Run this Workflow…" prepares a run with this version
 * chosen, in the Thread view beside this page (WA-11). Editing is two buttons (F116), with no
 * choice of how first: "Bearbeiten …" fills the Thread view beside this page with the Workflow
 * editor, whose Save runs the "Edit an item" step for provenance (ADR-0031 D2, F51, F113);
 * "Bearbeiten im Thread" opens a Thread with the agent, the Workflow named as its item. Which
 * steps fit the Workflow, most specific first, is offered there once the server serves it (D7).
 * Every edit starts a Thread, so it follows the tab's decision on one (`useNewThread`): in DMW's
 * own project the row says it is read-only and where work goes. Run follows the start route's
 * decision on this Workflow, as "Keep a memory" needs less (`useEntryStartDecision`). A permission
 * the person lacks is said once, in words, with who can give it (the image review of 25 Nov,
 * E2-V1): the edits and a refused Run give way to that sentence, one for both where they lack the same one.
 */
export default function WorkflowActions({ projectId, reference, name }: WorkflowActionsProps) {
  const { t } = useTranslation();
  const preparation = useThreadPreparation();
  const newThread = useNewThread(projectId);
  const starting = useEntryStartDecision(projectId, reference);
  const returnTo = appPaths.workflow(reference);
  const edit = (way: EditWay) => { preparation.prepare(editIntent(projectId, { itemKind: "workflow", name, reference }, returnTo, { way })); };
  if (newThread.status === "coreReadOnly") return <NewThreadBlocked status="coreReadOnly" decision={newThread.decision} />;
  const edits = requirementOf(t, newThread.decision);
  const locked = edits.shown ? edits.blocked : null;
  const run = starting === null ? null : requirementOf(t, starting);
  const runLocked = run?.shown === true ? run.blocked : null;
  // Refused for one permission, running and editing are one sentence; for two, each says its own (Sol on de7371b62, S5).
  const alike = locked !== null && runLocked !== null && runLocked.remedy?.needs === locked.remedy?.needs;
  const runButton = runLocked === null ? <AppButton variant="primary" size="sm" requires={starting ?? undefined} onClick={() => { preparation.prepare({ kind: "run", projectId, returnTo, workflow: reference, entries: [], corpusVersion: null }); }}>{t("workflows.view.run")}</AppButton> : null;
  return (
    <div className="space-y-2 pt-1">
      {runButton === null && locked !== null ? null : (
        <div className="flex flex-wrap gap-2">
          {runButton}
          {locked === null ? (
            <>
              <AppButton variant="secondary" size="sm" requires={newThread.decision} onClick={() => { edit("by_hand"); }}>{t("workflows.edit.open")}</AppButton>
              <AppButton variant="secondary" size="sm" requires={newThread.decision} onClick={() => { edit("with_the_agent"); }}>{t("workflows.edit.inThread")}</AppButton>
            </>
          ) : null}
        </div>
      )}
      {runLocked === null || alike ? null : <BlockedState decision={runLocked} action={t("workflows.view.running")} />}
      {locked === null ? null : <BlockedState decision={locked} action={t(alike ? "workflows.view.runningOrEditing" : "workflows.view.editing")} />}
    </div>
  );
}
