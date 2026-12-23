import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import type { Decision } from "../../../../api/access/decisions";
import type { HumanStepRequestedPayload, ThreadEntry } from "../../../../api/threads/liveMessages";
import AppButton from "../../../../ui/buttons/AppButton";
import BlockedState from "../../../../ui/feedback/BlockedState";
import { FORM_HELP_TEXT_CLASS } from "../../../../ui/styles/formStyles";
import { StatementCorrectionContext } from "../../../chatReferences";
import AcceptResultStep from "../../../knowledgeData/results/AcceptResultStep";
import KeepMemoryStep from "../../../memories/steps/KeepMemoryStep";
import ReviewMemoryStep from "../../../memories/steps/ReviewMemoryStep";
import ReviewWorkspace from "../../../reviews/page/ReviewWorkspace";
import { HumanStepAnswer, HumanStepInputs } from "../../entries/HumanStepEntries";
import { responseDefinition, reviewedChangeSetOf, reviewPartOf } from "../../entries/humanStepResponse";
import { hostLacksReason, hostLacksText, requestWaitText } from "../../status/requestWaitWords";
import TalkAnswer from "../../talk/TalkAnswer";
import TalkWithAgent from "../../talk/TalkWithAgent";
import useTalkCorrection from "../../talk/useTalkCorrection";
import { refusalText } from "../../../../ui/feedback/refusalWords";
import { useThreadContext } from "../threadPageContext";
import ForkLink from "../ForkLink";
import { forkPastHeldStep } from "../threadForks";
import { actionDecision, asDecision, heldStepOffersFork, type ActionDecision } from "../viewerActions";
import EditStepView from "./EditStepView";

interface WaitingStepViewProps {
  readonly entry: ThreadEntry;
  readonly payload: HumanStepRequestedPayload;
}

/**
 * The view of the person step that waits, in the current step's place (F33, ADR-0031): a
 * review step is the change set's review, whose decision is the step's answer (D4); an edit
 * step is the item's form, whose save is its answer (D2); a memory's keep and review steps
 * are the keep form and the memory with Confirm or Discard (D5); an acceptance step is the
 * result with Accept or Reject (ADR-0026 slice 3a); every other step is its
 * answer form. Curators who are not the host answer a review too, also while the Thread is saved
 * (P3), so the review checks its own permissions.
 */
export default function WaitingStepView({ entry, payload }: WaitingStepViewProps) {
  const { t } = useTranslation();
  const { threadId, overview, nameOf, viewerIsHost, forks } = useThreadContext();
  const definition = responseDefinition(payload.response);
  const answering = actionDecision(overview.viewer, "answer_request", String(entry.number));
  const waiting = overview.projection.open_human_step;
  const { correction, talkKey, opening } = useTalkCorrection(entry.number);
  if (!answering.allowed) {
    // A step its host can't answer, as its host or anyone else reads it, says where a fork of the Run went on (walk 4 on
    // 07cdaf562: Konrad, its host, alone wasn't told).
    const done = forkPastHeldStep(answering, viewerIsHost, overview.projectId, forks, overview.workflow);
    // Module C's decision comes first, also before an owner's own view (a review, a result, a memory) adds its rules: a
    // closed Run takes no answer. Its log entry leaves the inputs to this view (F104), so they show here, to read. A
    // permission the person lacks, such as releasing in a release Run (Johannes, 17 Nov 09:07), says what would open it. A
    // saved Run whose host lacks it never gets its answer, so who may is offered a fork, never the host's PC (Sol P2-4).
    return (
      <>
        <HumanStepInputs payload={payload} />
        {done === null ? null : (
          <p className="text-sm">
            {t("threads.waits.completedInFork")} <ForkLink fork={done} />
          </p>
        )}
        {answering.refusal === "missing_permission" ? (
          <OwnRemedy decision={asDecision(answering, overview.projectId)} folded={done !== null} />
        ) : answering.refusal === "host_lacks_permission" ? (
          <HeldByItsHost answering={answering} done={done !== null} />
        ) : waiting == null ? null : (
          <p className={FORM_HELP_TEXT_CLASS}>
            {requestWaitText(waiting, answering.refusal, viewerIsHost ? null : nameOf(overview.host), t)}
          </p>
        )}
      </>
    );
  }
  // E2: every review offers Talk with the agent below it, as its common part says (proposal 0.8, O1); an input review shows
  // it in its own answer form. A talk runs the agent as a reply does (writer, own route, no open turn), so module C's reply
  // decision says who may.
  const talking = actionDecision(overview.viewer, "request_reply");
  const review = definition.kind === "review_output" ? null : reviewPartOf(definition);
  const talk =
    review?.talk === true ? (
      <TalkWithAgent
        key={talkKey}
        opening={opening}
        threadId={threadId}
        reviewEntry={entry.number}
        reviewed={payload.inputs.find((input) => input.slot === review.input)?.value?.output_kind ?? null}
        result={null}
        disabled={false}
        unavailable={talking.refusal === null ? undefined : refusalText(t, talking.refusal)}
        onSent={() => undefined}
      />
    ) : null;
  // Where the viewer may talk, a chosen statement of the result is corrected through the talk, not asked about in the
  // chat (Johannes, 25 Nov 15:16, N-A); a question about a selection still goes to the chat.
  // A review a talk renewed opens on the person's question and the agent's answer, whatever it reviews (F105, TR-B1b-04).
  return (
    <StatementCorrectionContext.Provider value={talk === null || talking.refusal !== null ? null : correction}>
      {payload.answered_talk == null ? null : <TalkAnswer talk={payload.answered_talk} />}
      <WaitingAnswer entry={entry} payload={payload} talk={talk} />
    </StatementCorrectionContext.Provider>
  );
}

/** The waiting step's own answer: the review, result, memory or form its response asks for, with the talk below a review. */
function WaitingAnswer({ entry, payload, talk }: WaitingStepViewProps & { talk: ReactNode }) {
  const { t } = useTranslation();
  const { threadId, overview } = useThreadContext();
  const definition = responseDefinition(payload.response);
  if (definition.kind === "review_change_set") {
    const changeSetId = reviewedChangeSetOf(payload);
    // The review opens on the change and its decision; directly under the decision, what the change was made from as its
    // evidence: the annotations open, their spans visible (10:46), the check and the question flags folded; the review's
    // detail below (P2-4, decided 16:12). Not at the review's end, where folded lines went unseen (4 Nov).
    // An optional input the Workflow binds to nothing has nothing to show, so no folded line names it (14 Dec 14:22).
    const madeFrom = payload.inputs.filter((input) => input.slot !== definition.input && input.value != null);
    const evidence =
      madeFrom.length === 0 ? undefined : (
        <HumanStepInputs
          payload={{ ...payload, inputs: madeFrom }}
          opened={(input) => input.value?.output_kind === "annotations"}
        />
      );
    return changeSetId === null ? (
      <p className={FORM_HELP_TEXT_CLASS}>{t("reviews.inThread.noChangeSet")}</p>
    ) : (
      <>
        <ReviewWorkspace
          key={changeSetId}
          changeSetId={changeSetId}
          place={{ kind: "step", threadId }}
          evidence={evidence}
        />
        {talk}
      </>
    );
  }
  if (definition.kind === "decide_results") {
    // A result's curators answer, not the Thread's writers (ADR-0026 slice 3a); the server decides who may.
    return (
      <>
        <AcceptResultStep threadId={threadId} entry={entry} payload={payload} />
        {talk}
      </>
    );
  }
  if (definition.kind === "review_memory") {
    // Whoever may approve answers, as curators do a change set's review; the memory says who may.
    return (
      <>
        <ReviewMemoryStep threadId={threadId} projectId={overview.projectId} entry={entry} payload={payload} />
        {talk}
      </>
    );
  }
  if (definition.kind === "propose_change") return <EditStepView entry={entry} payload={payload} />;
  if (definition.kind === "keep_memory")
    return <KeepMemoryStep threadId={threadId} projectId={overview.projectId} entry={entry} payload={payload} />;
  return <HumanStepAnswer entry={entry} payload={payload} />;
}

/**
 * What would let the viewer answer the step here (module A's remedy). Where a fork of the Run completed its process
 * schema, that line leads, and the remedy stays, folded (walk 5 on 09cfe156d, h1).
 */
function OwnRemedy({ decision, folded }: { decision: Decision; folded: boolean }) {
  const { t } = useTranslation();
  if (!folded) return <BlockedState decision={decision} />;
  return (
    <details className="text-sm">
      <summary className="app-link cursor-pointer">{t("threads.waits.remedyHere")}</summary>
      <div className="mt-2">
        <BlockedState decision={decision} />
      </div>
    </details>
  );
}

/**
 * The step a saved Run's host can't answer (`host_lacks_permission`): why, and the viewer's way on, a fork, where they are
 * offered it, else who can go on (the walk on d0763d1ea, fault 1). Where a fork of the Run completed its process schema
 * (`done`, said above it), a fork is no longer the way on it urges (fault 2).
 */
function HeldByItsHost({ answering, done }: { answering: ActionDecision; done: boolean }) {
  const { t } = useTranslation();
  const { overview, nameOf, onForkAt } = useThreadContext();
  const host = nameOf(overview.host);
  const fork =
    onForkAt === null || !heldStepOffersFork(overview.viewer) ? null : (
      <AppButton
        variant={done ? "secondary" : "primary"}
        size="xs"
        onClick={() => {
          onForkAt(overview.lastEntryNumber);
        }}
      >
        {t("threads.header.forkAndRun")}
      </AppButton>
    );
  if (done) {
    return (
      <div className="flex flex-wrap items-center gap-2">
        <p className={FORM_HELP_TEXT_CLASS}>{hostLacksReason(answering, host, t)}</p>
        {fork}
      </div>
    );
  }
  return (
    <div className="flex flex-wrap items-center gap-2">
      <p className={FORM_HELP_TEXT_CLASS}>{hostLacksText(answering, host, fork !== null, t)}</p>
      {fork}
    </div>
  );
}
