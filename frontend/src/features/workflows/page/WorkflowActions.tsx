import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { getWorkflowEditChoice, workflowCrateUrl } from "../../../api/content/versionsApi";
import { useLoad } from "../../../shared/loading/useLoad";
import AppButton from "../../../ui/buttons/AppButton";
import ButtonLink from "../../../ui/buttons/ButtonLink";
import BlockedState from "../../../ui/feedback/BlockedState";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import { requirementOf } from "../../../ui/feedback/requirement";
import { appPaths } from "../../../shared/routing/appPaths";
import NewThreadBlocked from "../../threads/list/NewThreadBlocked";
import {
  editIntent,
  useEntryStartDecision,
  useNewThread,
  useThreadPreparation,
  type EditWay,
} from "../../threads/prepare";

interface WorkflowActionsProps {
  projectId: string;
  /** The Workflow version shown: `<item id>@<version>`. */
  reference: string;
  name: string;
}

/**
 * What the user does with a Workflow version (design review #1). Running it is the page's
 * job: a Thread is a Workflow run, so "Run this Workflow…" prepares a run with this version
 * chosen, in the Thread view beside this page (WA-11). Editing by hand is two named actions
 * (F116, F33, #251), with no choice of how first: "Neue Version …" and "Ableiten …" fill the
 * Thread view beside this page with the Workflow editor, whose Save runs the "Edit an item"
 * step for provenance (ADR-0031 D2, F51, F113); deriving edits this version within itself, so
 * the save makes a new Workflow derived from it (ADR-0037 D7). Module B says where a new
 * version can't be made, such as of a library's Workflow (ADR-0033 D4); the button says why.
 * "Im Durchlauf bearbeiten" opens a Thread with the agent, the Workflow named as its item. Which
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
  const entry = useEntryStartDecision(projectId, reference);
  const starting = entry?.startsNewWork === true ? entry.decision : null;
  const returnTo = appPaths.workflow(reference);
  const edit = (way: EditWay, derive = false) => {
    preparation.prepare(
      editIntent(
        projectId,
        { itemKind: "workflow", name, reference },
        returnTo,
        derive ? { way, within: reference } : { way },
      ),
    );
  };
  const loadChoice = useCallback(
    (signal: AbortSignal) => getWorkflowEditChoice(projectId, reference, null, signal),
    [projectId, reference],
  );
  const { state: choice, reload: readChoiceAgain } = useLoad(loadChoice);
  // Until module B has said whether a new version can be made, New version waits, so it never opens a copy (Sol P2-7).
  const noNewVersion =
    choice.status !== "loaded"
      ? t("versions.edit.loading")
      : choice.value.updateUnavailable === null
        ? null
        : t(`versions.edit.unavailable.${choice.value.updateUnavailable}`);
  if (newThread.status === "coreReadOnly")
    return <NewThreadBlocked status="coreReadOnly" decision={newThread.decision} />;
  const edits = requirementOf(t, newThread.decision);
  const locked = edits.shown ? edits.blocked : null;
  const run = starting === null ? null : requirementOf(t, starting);
  const runLocked = run?.shown === true ? run.blocked : null;
  // Refused for one permission, running and editing are one sentence; for two, each says its own (Sol on de7371b62, S5).
  const alike = locked !== null && runLocked !== null && runLocked.remedy?.needs === locked.remedy?.needs;
  // A retired Workflow starts no Run: its page says so and links what replaces it (#251).
  const runButton =
    runLocked === null && entry?.startsNewWork !== false ? (
      <AppButton
        variant="primary"
        size="sm"
        requires={starting ?? undefined}
        onClick={() => {
          preparation.prepare({
            kind: "run",
            projectId,
            returnTo,
            workflow: reference,
            entries: [],
            corpusVersion: null,
          });
        }}
      >
        {t("workflows.view.run")}
      </AppButton>
    ) : null;
  return (
    <div className="space-y-2 pt-1">
      <div className="flex flex-wrap gap-2">
        {runButton}
        {locked === null ? (
          <>
            <AppButton
              variant="secondary"
              size="sm"
              requires={newThread.decision}
              unavailable={noNewVersion ?? undefined}
              onClick={() => {
                edit("by_hand");
              }}
            >
              {t("workflows.edit.newVersion")}
            </AppButton>
            <AppButton
              variant="secondary"
              size="sm"
              requires={newThread.decision}
              onClick={() => {
                edit("by_hand", true);
              }}
            >
              {t("workflows.edit.derive")}
            </AppButton>
            <AppButton
              variant="secondary"
              size="sm"
              requires={newThread.decision}
              onClick={() => {
                edit("with_the_agent");
              }}
            >
              {t("workflows.edit.inThread")}
            </AppButton>
          </>
        ) : null}
        {/* Reading is enough to download a draft crate (GW-11), so it stays when running and editing give way. */}
        <ButtonLink href={workflowCrateUrl(projectId, reference)} download variant="ghost">
          {t("workflows.view.downloadCrate")}
        </ButtonLink>
      </div>
      {choice.status === "failed" ? (
        <LoadStatus state={choice} loadingLabel={t("versions.edit.loading")} onRetry={readChoiceAgain} compact={true} />
      ) : null}
      {runLocked === null || alike ? null : <BlockedState decision={runLocked} action={t("workflows.view.running")} />}
      {locked === null ? null : (
        <BlockedState
          decision={locked}
          action={t(alike ? "workflows.view.runningOrEditing" : "workflows.view.editing")}
        />
      )}
    </div>
  );
}
