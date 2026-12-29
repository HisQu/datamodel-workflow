import {
  lazy,
  Suspense,
  useCallback,
  useContext,
  useEffect,
  useEffectEvent,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { useTranslation } from "react-i18next";
import { itemKindClass, requireProcessTerms } from "../../../../api/content/processTermWords";
import { getItemVersionById } from "../../../../api/content/itemsApi";
import { listWorkflows, listWorkflowsGiving } from "../../../../api/content/workflowsApi";
import { refusalOfProblem } from "../../../../api/access/decisions";
import { isAnswerAboutTheThing } from "../../../../errors/uiError";
import ErrorNotice from "../../../../errors/ErrorNotice";
import { useLoad } from "../../../../shared/loading/useLoad";
import { useProjects } from "../../../../projects/projectContext";
import { parseCollectionVersionRef, parseDocumentVersionRef } from "../../../../shared/references/contentReferences";
import { appPaths } from "../../../../shared/routing/appPaths";
import { useSubmission } from "../../../../shared/state/useSubmission";
import { WorkspaceLink, useEntryState, useWorkspace } from "../../../../shell/workspace";
import AppButton from "../../../../ui/buttons/AppButton";
import LoadingIndicator from "../../../../ui/feedback/LoadingIndicator";
import LoadStatus from "../../../../ui/feedback/LoadStatus";
import ChoiceCard from "../../../../ui/forms/ChoiceCard";
import Field from "../../../../ui/forms/Field";
import FieldGroup from "../../../../ui/forms/FieldGroup";
import { FORM_CONTROL_CLASS, FORM_HELP_TEXT_CLASS } from "../../../../ui/styles/formStyles";
import { ChangeSetStepContext, type ChangeSetStep, type StepSave } from "../../../processAuthoring/draft/changeSetStep";
import { hasHandEditor, hasNewEditor } from "../../../processAuthoring/itemEditForms";
import { DraftGuardContext } from "../../../processAuthoring/draft/draftGuardContext";
import NewThreadBlocked from "../../list/NewThreadBlocked";
import EditedItemEditor from "../../page/currentStep/EditedItemEditor";
import type { PreparationViewProps } from "../preparationView";
import { keepPreparedWay, readPreparedWay } from "../preparedAnswer";
import { shippedWorkflowOf } from "../shippedWorkflow";
import { startAuthoring } from "../startCommands";
import { useNewThread } from "../useNewThread";
import { useThreadPreparation } from "../useThreadPreparation";
import type { EditIntent } from "../threadIntent";
import { authoringTitle, defaultWay, editedItemOfIntent, preparedMessage, type ItemIntent } from "./authorChoices";
import { useStepBeforeThread } from "./editStep";
import TextArea from "../../../../ui/forms/TextArea";

// Every item form and the graph editor load once by hand is the way, not with each preparation.
const NewItemByHand = lazy(() => import("./NewItemByHand"));

/**
 * The ways to make the item: by hand in its form, the agent in the library's "Improve this
 * process" (purpose `change_process`), whose proposal step gives the change set to review, or
 * another Workflow that makes the item. Never a free Run: a reply turn proposes nothing.
 */
const BY_HAND = "by-hand";
const WITH_THE_AGENT = "";

/**
 * The latest listing, with the Workflows module B would start from nothing at hand that make an item of the kind (F37).
 * A failed read of the kinds' classes fails the load, to retry; a kind with no class has no such Workflow.
 */
async function makingWorkflows(projectId: string, itemKind: ItemIntent["itemKind"], signal: AbortSignal) {
  const listing = await listWorkflows(projectId, null, signal);
  await requireProcessTerms();
  const made = itemKindClass(itemKind);
  return {
    ...listing,
    making: made === null ? new Set<string>() : await listWorkflowsGiving(projectId, listing.version, made, signal),
  };
}

/**
 * The version of the item `reference` names that `projectId` shows now: a change moved out of
 * DMW's own project edits the version that project's pins hold, which may be older than the
 * core's (Sol R1 S2). Where it shows none, or the read fails, the named version, which the save
 * then refuses with its own reason.
 */
async function versionShownIn(projectId: string, reference: string): Promise<string> {
  const itemId = parseDocumentVersionRef(reference)?.documentId;
  if (itemId === undefined) return reference;
  try {
    return (await getItemVersionById(projectId, itemId, null)).reference;
  } catch {
    return reference;
  }
}

/**
 * Making a new item or working on one (F37; SB-10 to SB-12, SB-16): one view for "New … with
 * the agent", "Ask the agent", "Write with the agent" and Edit. It offers the item's form (by
 * hand), the agent, and the Workflows module B would start that make the item's kind. The
 * prepared message names the item at its exact version, with a form's draft; it answers the
 * chosen Workflow's first person step. An edit by hand shows the "Edit an item" step's
 * view right here: its save starts the Thread (ADR-0031 D2, WA-11). Asked for by hand
 * ("Bearbeiten …", F116), it is all the view shows. Where no Thread can start, it says why
 * before any choice (`useNewThread`, the tab's served decision); in DMW's own project the new
 * item or the change is offered in a project the person names, where this preparation moves
 * and starts: a change there makes that project's own copy, the DMW item left as it is.
 * The server's refusal, for an address or a tab older than the decision, says the same.
 */
export default function AuthorPreparation({ intent, requestKey, onStarted }: PreparationViewProps<ItemIntent>) {
  const { t } = useTranslation();
  const workspace = useWorkspace();
  const { projectId, itemKind } = intent;
  const load = useCallback(
    (signal: AbortSignal) => makingWorkflows(projectId, itemKind, signal),
    [projectId, itemKind],
  );
  const { state: listing, reload } = useLoad(load);
  /** Whether what was opened here, in a project that allowed the work, still stands. */
  const [opened, setOpened] = useState(false);
  // A form's draft brought to the agent: its form is where it came from, never a second, empty one here.
  const draftsForm = intent.kind === "author" && intent.draft !== null ? intent.returnTo : null;
  // The way shown: the person's choice, kept for this request, else what `defaultWay` said of the first listing.
  const [way, setWay] = useState<string | null>(() => readPreparedWay(requestKey));
  const handEditorOpen = opened && way === BY_HAND;
  // By hand is kept however it came: the form's draft goes to the agent under this request's address and may come back.
  useEffect(() => {
    if (way === BY_HAND) keepPreparedWay(requestKey, way);
  }, [way, requestKey]);
  const { requestClose } = useContext(DraftGuardContext);
  const [message, setMessage] = useEntryState(
    "author.message",
    () => (intent.kind === "author" ? intent.message : undefined) ?? preparedMessage(intent, t),
  );
  const { state: submission, submit } = useSubmission();
  const starting = submission.status === "submitting" || submission.status === "succeeded";
  const newThread = useNewThread(projectId);
  const preparation = useThreadPreparation();
  // The same work moves to the project the person names; an edit there makes that project's copy (IM-PROJECTS, 24 Nov).
  // Only the latest choice moves, and none once the view has gone: invalidated as the view leaves, before any later effect (Sol R2-4, R3-1).
  const latestMove = useRef(0);
  useLayoutEffect(
    () => () => {
      latestMove.current = -1;
    },
    [],
  );
  const startIn = (target: string) => {
    if (intent.kind === "author") {
      preparation.prepare({ ...intent, projectId: target, message }, { inPlace: true });
      return;
    }
    const move = ++latestMove.current;
    void versionShownIn(target, intent.item).then((item) => {
      if (move !== latestMove.current) return;
      // The change set it was to go into is this project's.
      const { into: _into, ...moved } = intent;
      preparation.prepare({ ...moved, projectId: target, item }, { inPlace: true });
    });
  };
  const { selectedProject } = useProjects();
  const projectName = selectedProject?.status === "loaded" ? selectedProject.value.project.name : undefined;
  const basis =
    selectedProject?.status === "loaded" && selectedProject.value.project.projectId === projectId
      ? selectedProject.value.project.basis
      : null;
  const refused =
    submission.status === "failed" && submission.error.kind === "problem"
      ? refusalOfProblem(submission.error.problem.details, null)
      : null;

  // It ends with a refusal of the project, and once the listing's own takes the form away: nothing opens anew unasked.
  const projectRefused = selectedProject?.status === "failed" && isAnswerAboutTheThing(selectedProject.error);
  if (opened && (projectRefused || listing.status !== "loaded")) setOpened(false);
  // An open form stays while the project is read again: its own save says what is refused.
  if (newThread.status === "checking" && !handEditorOpen)
    return <LoadStatus state={{ status: "loading" }} loadingLabel={t("common.loading")} />;
  // An edit moved out of DMW's own project becomes the chosen project's copy: each row says so (visual review E3-V1).
  const copyTo =
    intent.kind === "edit"
      ? (project: { readonly name: string }) => t("threads.prepare.author.copyTo", { project: project.name })
      : undefined;
  if (newThread.status !== "may" && newThread.status !== "checking" && !handEditorOpen)
    return (
      <NewThreadBlocked
        status={newThread.status}
        decision={newThread.decision}
        onChoose={startIn}
        actionLabel={copyTo}
      />
    );
  if (refused?.refusal === "dmw_core")
    return <NewThreadBlocked status="coreReadOnly" decision={refused} onChoose={startIn} actionLabel={copyTo} />;

  // A failed reading for a new language keeps the listing (`useLoad`), and an open form with it; a refusal does not.
  if (listing.status !== "loaded")
    return <LoadStatus state={listing} loadingLabel={t("threads.prepare.run.loadingWorkflows")} onRetry={reload} />;
  const listed = listing.value;
  // Shipped Workflows for one job (editing, memories) start from their own actions.
  const workflows = listed.workflows.filter(
    (candidate) => candidate.purpose === null && listed.making.has(candidate.reference),
  );
  // The agent's way, where it can propose this kind (its proposal step's declared output, ADR-0031 D3).
  const changeWorkflow = shippedWorkflowOf(listed.workflows, "change_process");
  const agentWorkflow = changeWorkflow !== null && listed.making.has(changeWorkflow.reference) ? changeWorkflow : null;
  // An edit by hand is always a Thread of the DMW library's "Edit an item" (ADR-0031 D2), which
  // every project pins (ADR-0037 D6), for a kind with an editor; a new item by hand opens its form.
  const editWorkflow = intent.kind === "edit" ? shippedWorkflowOf(listed.workflows, "edit_item") : null;
  const byHandOffered =
    intent.kind === "edit"
      ? editWorkflow !== null && hasHandEditor(intent.itemKind)
      : intent.draft === null
        ? hasNewEditor(itemKind)
        : draftsForm !== null;
  // A pinned DMW basis without it says so and offers the agent and the basis update (audit E3: a recovery, not a dead end).
  const editWorkflowMissing = intent.kind === "edit" && editWorkflow === null && hasHandEditor(intent.itemKind);
  const preferred =
    way ?? (defaultWay(intent, agentWorkflow !== null, byHandOffered) === "by_hand" ? BY_HAND : WITH_THE_AGENT);
  const chosenWay = preferred === BY_HAND && !byHandOffered ? WITH_THE_AGENT : preferred;
  // Settled as the view opens: a listing read later offers more or less, and never swaps an open form for the agent.
  if (way === null) setWay(chosenWay);
  if (!opened) setOpened(true);
  const workflow =
    chosenWay === WITH_THE_AGENT
      ? agentWorkflow
      : (workflows.find((candidate) => candidate.reference === chosenWay) ?? null);
  const byHand = chosenWay === BY_HAND;
  // Leaving the manual way closes its editor: the tab's draft guard asks first, as on leaving the page.
  const choose = (next: string) => {
    const take = () => {
      setWay(next);
      keepPreparedWay(requestKey, next);
    };
    if (byHand && next !== BY_HAND) requestClose(take);
    else take();
  };
  // "Bearbeiten …" (F116): the Thread view is the item's editor, with no choice of how before it.
  if (intent.kind === "edit" && intent.way === "by_hand" && byHandOffered) {
    return (
      <EditByHand
        intent={intent}
        title={authoringTitle(intent, t)}
        contentVersion={listed.version}
        requestKey={requestKey}
        onStarted={onStarted}
      />
    );
  }

  const start = () => {
    if (byHand && draftsForm !== null) {
      // The tab still open on that form holds the draft: content placement focuses it, else opens it again.
      workspace.open(draftsForm, { placement: "content" });
      return;
    }
    if (workflow === null) return;
    submit(async () => {
      const thread = await startAuthoring({
        projectId,
        title: authoringTitle(intent, t),
        workflow: workflow.reference,
        contentVersion: listed.version,
        message,
        requestKey,
      });
      onStarted(thread.threadId);
    });
  };

  return (
    <div className="space-y-5">
      {intent.kind === "edit" ? (
        <p className="text-sm">
          {t("threads.prepare.author.about", { kind: t(`authoring.ask.kinds.${intent.itemKind}`) })}{" "}
          <WorkspaceLink route={appPaths.item(intent.item)} className="app-link" title={intent.item}>
            {intent.name}
          </WorkspaceLink>
        </p>
      ) : null}
      {editWorkflowMissing ? (
        <BasisLacks
          text={t("threads.prepare.author.noEditWorkflow", { project: projectName ?? "" })}
          update={basis?.updateChangeSetId ?? null}
        />
      ) : null}
      {agentWorkflow === null ? (
        <BasisLacks
          text={t("threads.prepare.author.noAgentWorkflow", { kind: t(`authoring.ask.kinds.${itemKind}`) })}
          update={basis?.updateChangeSetId ?? null}
        />
      ) : null}
      {/* "Bearbeiten im Thread" (F116) and a form's "Ask the agent" ask for the agent: no choice of how, unless the agent can't be asked here. */}
      {intent.kind === "edit" && intent.way === "with_the_agent" && agentWorkflow !== null ? null : (
        <FieldGroup legend={t("threads.prepare.author.how")} className="space-y-2" disabled={starting}>
          {agentWorkflow === null ? null : (
            <ChoiceCard
              name={`${requestKey}-way`}
              checked={chosenWay === WITH_THE_AGENT}
              onChoose={() => {
                choose(WITH_THE_AGENT);
              }}
              title={t("threads.prepare.author.agent")}
              description={t("threads.prepare.author.agentHint")}
            />
          )}
          {byHandOffered ? (
            <ChoiceCard
              name={`${requestKey}-way`}
              checked={chosenWay === BY_HAND}
              onChoose={() => {
                choose(BY_HAND);
              }}
              title={t("threads.prepare.author.byHand")}
              description={t("threads.prepare.author.byHandHint")}
            />
          ) : null}
          {workflows.map((candidate) => (
            <ChoiceCard
              key={candidate.reference}
              name={`${requestKey}-way`}
              checked={chosenWay === candidate.reference}
              onChoose={() => {
                choose(candidate.reference);
              }}
              title={candidate.name}
              description={candidate.description}
            />
          ))}
        </FieldGroup>
      )}
      {byHand && intent.kind === "edit" ? (
        <EditByHand
          intent={intent}
          title={authoringTitle(intent, t)}
          contentVersion={listed.version}
          requestKey={requestKey}
          onStarted={onStarted}
        />
      ) : null}
      {byHand && intent.kind === "author" && draftsForm === null ? (
        <Suspense fallback={<LoadingIndicator label={t("common.loading")} />}>
          <NewItemByHand itemKind={itemKind} projectId={projectId} />
        </Suspense>
      ) : null}
      {byHand ? null : (
        <Field label={t("threads.prepare.author.message")} hint={t("threads.prepare.author.answerHint")}>
          {(control) => (
            <TextArea
              {...control}
              className={`${FORM_CONTROL_CLASS} font-mono text-xs`}
              rows={8}
              value={message}
              disabled={starting}
              onChange={(event) => {
                setMessage(event.target.value);
              }}
            />
          )}
        </Field>
      )}
      {byHand && intent.kind === "edit" ? (
        editWorkflow === null ? null : (
          <p className={FORM_HELP_TEXT_CLASS}>
            {t("threads.prepare.author.byHandThread", { workflow: editWorkflow.name })}
          </p>
        )
      ) : byHand && draftsForm === null ? null : (
        <>
          <p className={FORM_HELP_TEXT_CLASS}>
            {byHand
              ? t("threads.prepare.author.byHandNote")
              : t("threads.prepare.run.title", { title: authoringTitle(intent, t) })}
          </p>
          {submission.status === "failed" ? <ErrorNotice error={submission.error} /> : null}
          <div className="flex justify-end">
            <AppButton
              variant="primary"
              size="sm"
              onClick={start}
              disabled={starting || (!byHand && (workflow === null || message.trim() === ""))}
            >
              {starting
                ? t("threads.prepare.starting")
                : byHand
                  ? t("threads.prepare.author.openForm")
                  : chosenWay === WITH_THE_AGENT
                    ? t("threads.prepare.author.startAgent")
                    : t("threads.prepare.run.start")}
            </AppButton>
          </div>
        </>
      )}
    </div>
  );
}

/** What this project's DMW basis lacks for a way, with the basis update that brings it where one waits (audit E3: a recovery, not a dead end). */
function BasisLacks({ text, update }: { readonly text: string; readonly update: string | null }) {
  const { t } = useTranslation();
  return (
    <p className="text-sm" role="status">
      {text}
      {update === null ? null : (
        <>
          {" "}
          <WorkspaceLink route={appPaths.review(update)} className="app-link">
            {t("projects.basis.update")}
          </WorkspaceLink>
        </>
      )}
    </p>
  );
}

interface EditByHandProps {
  readonly intent: EditIntent;
  readonly title: string;
  /** The model version the preparation lists, which the Thread binds. */
  readonly contentVersion: string;
  readonly requestKey: string;
  readonly onStarted: (threadId: string) => void;
}

/**
 * The "Edit an item" step's view before its Thread: the save starts it, then the Thread opens in
 * place of the preparation, once the saved editor has left, so its draft guard has nothing to ask.
 * Saved into a change set already in review, no Thread started: that review opens instead.
 */
function EditByHand({ intent, title, contentVersion, requestKey, onStarted }: EditByHandProps) {
  const { t } = useTranslation();
  const workspace = useWorkspace();
  const [opened, setOpened] = useState<Extract<StepSave, { kind: "answered" | "joined" }> | null>(null);
  const beforeThread = useStepBeforeThread({
    projectId: intent.projectId,
    title,
    edited: editedItemOfIntent(intent),
    requestKey,
  });
  const step = useMemo<ChangeSetStep>(
    () => ({
      shownIn: beforeThread.shownIn,
      save: async (projectId, choice, builders, own) => {
        const saved = await beforeThread.save(projectId, choice, builders, own);
        if (saved.kind === "answered" || saved.kind === "joined") setOpened(saved);
        return saved;
      },
      ...(intent.into === undefined ? {} : { into: intent.into }),
    }),
    [beforeThread, intent.into],
  );
  // Once per save: the page's own `onStarted` is new on each of its renders.
  const open = useEffectEvent((saved: NonNullable<typeof opened>) => {
    if (saved.kind === "joined") workspace.open(appPaths.review(saved.changeSetId));
    else onStarted(saved.threadId);
  });
  useEffect(() => {
    if (opened !== null) open(opened);
  }, [opened]);
  const commit = parseCollectionVersionRef(contentVersion)?.commit ?? null;
  if (opened !== null) return <p className={FORM_HELP_TEXT_CLASS}>{t("threads.prepare.starting")}</p>;
  if (commit === null) return <p className={FORM_HELP_TEXT_CLASS}>{t("threads.editStep.noItem")}</p>;
  return (
    <ChangeSetStepContext.Provider value={step}>
      <EditedItemEditor
        edited={editedItemOfIntent(intent)}
        projectId={intent.projectId}
        contentCommit={commit}
        carry={intent.carry ?? null}
      />
    </ChangeSetStepContext.Provider>
  );
}
