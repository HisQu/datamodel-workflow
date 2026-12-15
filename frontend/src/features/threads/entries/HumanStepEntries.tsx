import type { TFunction } from "i18next";
import { useCallback, useMemo, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { sentenceCase, spaced } from "../../../api/content/processTermWords";
import type { HumanInputPayload, HumanStepRequestedPayload, StructuredOutput, ThreadEntry } from "../../../api/threads/liveMessages";
import { answerHumanStep, newClientKey, type HumanInputRequest } from "../../../api/threads/threadsApi";
import { clearPreparedAnswer, readPreparedAnswer } from "../prepare/preparedAnswer";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useSubmission } from "../../../shared/state/useSubmission";
import { ShownReports, useShownReports } from "../../../shared/loading/shownToConfirm";
import AppButton from "../../../ui/buttons/AppButton";
import RunMarkdown, { RunTextValue } from "./RunMarkdown";
import SourceView from "../../../ui/content/source/SourceView";
import Field from "../../../ui/forms/Field";
import FieldGroup from "../../../ui/forms/FieldGroup";
import OptionLabel from "../../../ui/forms/OptionLabel";
import { classNames } from "../../../ui/styles/classNames";
import { FORM_CONTROL_CLASS } from "../../../ui/styles/formStyles";
import { answerProblems, NO_ANSWER_PROBLEMS, sameAnnotations } from "../../annotation/annotationEditing";
import AnnotationSetView from "../../annotation/AnnotationSetView";
import { useAnnotationSetEditing } from "../../annotation/useAnnotationSetEditing";
import ReleasePartAnswer from "../../knowledgeData/releases/ReleasePartAnswer";
import { readReleaseRequest, type ReleasePart } from "../../knowledgeData/releases/releaseRequest";
import ReleaseRequestSummary from "../../knowledgeData/releases/ReleaseRequestSummary";
import { CheckReportChip, CheckResultList, ReviewedChangeSet } from "../../reviews";
import { readCheckReport, type CheckReport } from "../../../api/content/reviewDecoders";
import { JsonContractError } from "../../../api/http/jsonDecoding";
import CurrentStepLink from "../page/currentStep/CurrentStepLink";
import { useThreadContext } from "../page/threadPageContext";
import { actionDecision } from "../page/viewerActions";
import { refusalText } from "../../../ui/feedback/refusalWords";
import { requestWaitText, workflowLeftText } from "../status/requestWaitWords";
import { StatementCorrectionContext } from "../../chatReferences";
import TalkWithAgent from "../talk/TalkWithAgent";
import { useClosedWorkspace } from "../hosting/useClosedWorkspace";
import WorkspaceAccessLine from "../hosting/WorkspaceAccessLine";
import useTalkCorrection from "../talk/useTalkCorrection";
import { requestTranslation, responseDefinition, reviewedInputOf, reviewPartOf, type HumanStepInput, type RequestTranslation } from "./humanStepResponse";
import EntryLink from "./EntryLink";
import { ProposedInstanceData } from "./InstanceDataOutput";
import TextArea from "../../../ui/forms/TextArea";

/**
 * Human steps (workflows.md W-11): the frozen instructions and inputs in the log, and, while
 * the step waits, the answer in the current step's place (F33; one editor per request): a
 * comment, a choice, or the reviewed result, confirmed or edited. A
 * review of annotations edits them in v1's span editor; the person's set is what the
 * Workflow proposes (decision.dmw.review-makes-the-proposal).
 */
export function HumanStepRequestedBody({ entry, payload }: { entry: ThreadEntry; payload: HumanStepRequestedPayload }) {
  const { t, i18n } = useTranslation();
  const instructions = requestTranslation(payload, i18n.resolvedLanguage)?.instructions ?? payload.instructions;
  const { overview, nameOf, viewerIsHost, openHumanStepEntry, requestInStep, supersededRequests } = useThreadContext();
  const waiting = openHumanStepEntry === entry.number ? (overview.projection.open_human_step ?? null) : null;
  // Module C's decision for this viewer on this request (W-22 slice 2).
  const answering = actionDecision(overview.viewer, "answer_request", String(entry.number));
  const mayAnswer = answering.allowed;
  // The current step shows this request's inputs where it is answered: shown once (F104).
  const inStep = requestInStep === entry.number;
  const superseded = supersededRequests.has(entry.number);
  const hostName = viewerIsHost ? null : nameOf(overview.host);
  // While it waits and no step shows it (W-22 slice 1): once the Workflow was left, who brings it back, for everyone; else
  // whom it waits for, or where it is answered. Shown in the current step, the step says it, once (IM-THREAD).
  const waitLine =
    waiting === null || inStep ? null
    : waiting.workflow_left === true ? workflowLeftText(hostName, t)
    : !mayAnswer ? requestWaitText(waiting, answering.refusal, hostName, t)
    : t("threads.humanStep.answerInCurrentStep");
  return (
    <div className="space-y-2">
      {/* Shown in the current step, its instructions are said there, as its inputs are (F104; run-frame P1). */}
      {inStep ? null : (
        <>
          {/* Settled (answered, skipped or left), it reads as what happened, not as a request (#209 1.3); its text stays as recorded. */}
          <p className="app-text-muted text-xs">{t(waiting === null ? "threads.humanStep.asked" : "threads.humanStep.requested")}</p>
          <RunMarkdown content={instructions} className="app-markdown text-sm" />
        </>
      )}
      {superseded ? <p className="app-text-muted text-xs">{t("threads.humanStep.superseded")}</p> : null}
      {inStep ? (
        <CurrentStepLink purpose={mayAnswer ? "answer" : "look"} />
      ) : (
        <HumanStepInputs payload={payload} inLog={true} />
      )}
      {waitLine === null ? null : <p className="app-text-muted text-xs">{waitLine}</p>}
    </div>
  );
}

/**
 * An input in words (P-F): the label its step declared, in the reader's language where the request recorded one
 * (W-22 T-1b), as the Workflow graph shows it; else what it holds where that is a kind of result, such as
 * "Instance data", else its slot's name spaced, never its key.
 */
function inputName(input: HumanStepInput, translation: RequestTranslation | null, t: TFunction): string {
  const declared = translation?.input_labels?.[input.slot] ?? input.label;
  if (declared != null && declared !== "") return declared;
  const kind = input.value?.output_kind;
  return kind === undefined || kind === "value" ? sentenceCase(spaced(input.slot)) : t(`threads.toolTurn.valueKinds.${kind}`);
}

/**
 * A request's inputs, each folded but the only one and the one its step reviews (`reviewedInputOf`), which the person
 * reads first, and those `opened` asks for; `edited` draws one slot's input in its place. In the log (`inLog`), an
 * annotation set, or instance data a step output entry of this Run drew, is not drawn again: the request names it and
 * links to it, so the log mounts one regest per result (F104; M4 P3). A fork's correction base is drawn here: its fork
 * entry draws none (Sol r1 P2-1).
 */
export function HumanStepInputs({ payload, edited, opened, inLog = false }: { payload: HumanStepRequestedPayload; edited?: { slot: string; view: ReactNode }; opened?: (input: HumanStepInput) => boolean; inLog?: boolean }) {
  const { t, i18n } = useTranslation();
  // A slot the Workflow left unwired, with nothing from this Run, has nothing to show: no empty fold (14 Dec walk).
  const inputs = payload.inputs.filter((input) => input.value !== null || input.from_entry !== null || input.text.trim() !== "" || input.slot === edited?.slot);
  const reviewed = reviewedInputOf(payload)?.slot;
  const translation = requestTranslation(payload, i18n.resolvedLanguage);
  const { stepOutputEntries } = useThreadContext();
  return inputs.map((input) => {
    const name = inputName(input, translation, t);
    const report = inputCheckReport(input);
    const from = input.from_entry;
    // An annotation set or instance data is drawn where it was made, an agent's result or a person's answer ("as sent"); other inputs
    // may come from an entry that only names them (a release part's answer), and a change set is drawn at its review
    // while the entry that made it links there (`changeSetReviews`).
    if (inLog && from !== null && (input.value?.output_kind === "annotations" || (input.value?.output_kind === "instance_data" && stepOutputEntries.has(from)))) {
      return (
        <p key={input.slot} className="app-text-muted text-xs">
          {name} · <EntryLink entry={from}>{t("threads.humanStep.inputFrom", { entry: from })}</EntryLink>
        </p>
      );
    }
    // Its heading says what a folded check found (P2-3); beside it, at the line's end and after it for Tab, a link
    // says which entry of this Run the input comes from: never inside the summary, the fold's toggle (S2).
    return (
      <div key={input.slot} className="relative">
        {/* The request's only input opens; one left alone by dropping empty ones stays folded, as it was (a past review's change set). */}
        <details open={payload.inputs.length === 1 || input.slot === reviewed || input.slot === edited?.slot || opened?.(input) === true}>
          <summary className={classNames("app-text-muted cursor-pointer text-xs", from === null ? null : "mr-32")}>
            {name}
            {report === null ? null : <> <CheckReportChip report={report} /></>}
          </summary>
          {input.slot === edited?.slot ? edited.view : <HumanStepInputView input={input} name={name} report={report} />}
        </details>
        {from === null ? null : (
          <span className="absolute right-0 top-0 text-xs">
            <EntryLink entry={from}>{t("threads.humanStep.inputFrom", { entry: from })}</EntryLink>
          </span>
        )}
      </div>
    );
  });
}

/** The check report an input holds, if it holds one. */
function inputCheckReport(input: HumanStepInput): CheckReport | null {
  const value = input.value;
  return value?.output_kind === "value" && value.value_kind === "check_report" ? checkReportOf(value.value) : null;
}

/** A tool's text (such as a converter's findings) reads as Markdown; instance data in its one
 * view, the regest (F154); a change set as its review shows it, a corpus import's as a link to
 * its proposal; everything else as the text the server rendered, under the input's `name`. */
function HumanStepInputView({ input, name, report }: { input: HumanStepInput; name: string; report: CheckReport | null }) {
  const { t } = useTranslation();
  const { overview, threadId } = useThreadContext();
  const value = input.value;
  if (report !== null) {
    // A tool's report, such as a consolidation's repeat and duplicate flags, reads as the review's checks do.
    return (
      <div className="mt-1 space-y-1">
        {report.summary === null ? null : <p className="text-sm">{report.summary}</p>}
        <CheckResultList results={report.results} />
        {report.processResults === null ? null : <CheckResultList results={report.processResults} />}
      </div>
    );
  }
  if (value?.output_kind === "value" && value.value_kind === "text" && typeof value.value === "string") {
    return <RunTextValue text={value.value} className="app-markdown app-surface-muted mt-1 max-h-96 overflow-auto rounded p-2 text-sm" />;
  }
  if (value?.output_kind === "annotations") {
    return <AnnotationSetView output={value} />;
  }
  if (value?.output_kind === "instance_data") {
    return <ProposedInstanceData set={value} entry={input.from_entry === null ? null : `${threadId}#${String(input.from_entry)}`} projectId={overview.projectId} recordedAs={null} />;
  }
  const release = readReleaseRequest(value);
  if (release !== null) {
    // The summary leads; exact references remain available on request.
    return (
      <div className="mt-1 space-y-1">
        <ReleaseRequestSummary projectId={overview.projectId} request={release} />
        <details>
          <summary className="app-link cursor-pointer text-xs">{t("threads.turn.details")}</summary>
          <SourceView label={name} language="plaintext" value={input.text} />
        </details>
      </div>
    );
  }
  // A change set shows in place, as its review does (ADR-0031 D4); a corpus import's proposal is listed under import proposals.
  if (value?.output_kind === "change_set" && value.collection !== "corpus") return <ReviewedChangeSet changeSetId={value.change_set_id} />;
  if (value?.output_kind === "change_set") return <p className="mt-1 text-sm">{t("threads.output.changeSetProposed")}</p>;
  return <SourceView label={name} language="plaintext" value={input.text} className="mt-1" />;
}

/** A check report as the review's checks read it; `null` where the value is none, so its text shows instead. */
function checkReportOf(value: unknown): CheckReport | null {
  try {
    return readCheckReport(value);
  } catch (error) {
    if (error instanceof JsonContractError) return null;
    throw error;
  }
}

/** The answer to the person step that waits: the current step shows it (F33). A release
 * step's answer is its part of the release, in that part's form. */
export function HumanStepAnswer({ entry, payload }: { entry: ThreadEntry; payload: HumanStepRequestedPayload }) {
  const definition = responseDefinition(payload.response);
  return definition.kind === "release_part" ? <ReleaseStepAnswer entry={entry} payload={payload} part={definition.part} /> : <ResponseAnswer entry={entry} payload={payload} />;
}

/** Who may answer is the Run's viewer decision, which a release Run's needs refuse to whoever may not release. */
function ReleaseStepAnswer({ entry, payload, part }: { entry: ThreadEntry; payload: HumanStepRequestedPayload; part: ReleasePart }) {
  const { threadId, overview } = useThreadContext();
  return (
    <div className="app-surface-muted rounded p-3">
      {/* Each request its own form: the next part's request may arrive with this answer. */}
      <ReleasePartAnswer key={entry.number} projectId={overview.projectId} threadId={threadId} answersEntry={entry.number} part={part} earlier={readReleaseRequest(reviewedInputOf(payload)?.value)} />
    </div>
  );
}

function ResponseAnswer({ entry, payload }: { entry: ThreadEntry; payload: HumanStepRequestedPayload }) {
  const { t, i18n } = useTranslation();
  const choiceLabels = requestTranslation(payload, i18n.resolvedLanguage)?.choice_labels ?? null;
  const { threadId, overview } = useThreadContext();
  const definition = responseDefinition(payload.response);
  const [comment, setComment] = useState(() => readPreparedAnswer(threadId) ?? "");
  const [choice, setChoice] = useState<string | null>(null);
  const [workspaceFile, setWorkspaceFile] = useState("");
  const [clientRequestId] = useState(newClientKey);
  const { state, submit, reset } = useSubmission();
  const reviewed = reviewedInputOf(payload)?.value ?? null;
  // An edit changes what would be sent: a refusal of the earlier set no longer applies.
  const failed = state.status === "failed";
  const forgetRefusal = useCallback(() => { if (failed) reset(); }, [failed, reset]);
  // Annotations are edited in the span editor; instance data, change sets and a tool's value
  // (such as a release request) are confirmed as they are.
  const review = useAnnotationSetEditing(reviewed?.output_kind === "annotations" ? reviewed : null, forgetRefusal);
  const result = review?.edited ?? reviewed;
  const problems = useMemo(() => (state.status === "failed" ? answerProblems(state.error) : NO_ANSWER_PROBLEMS), [state]);
  // The step's declaration says whether its comment is needed (a free-text step is answered by it), not what is typed (#209 3.3).
  const commentRequired = definition.kind === "text" || (definition.kind === "review_output" && definition.commentRequired);
  const commentMissing = commentRequired && comment.trim() === "";
  const fileMissing = definition.kind === "workspace_file" && !fitsSuffixes(workspaceFile.trim(), definition.suffixes);
  // A path the Run's file access can't open waits, kept, until the host changes it (Sol r1 on e4e54e4ba, R4).
  const closedOn = useClosedWorkspace(definition.kind === "workspace_file");
  // What the step shows as the thing confirmed is fully shown first (the orchestrator, 17 Nov).
  const shown = useShownReports();
  const waitsForShown = shown.shown === "shown" ? undefined : t(`common.shownToConfirm.${shown.shown}`);
  const ready = shown.shown === "shown" && !commentMissing && !fileMissing && closedOn === null && (definition.kind !== "choice" || choice !== null);
  const settled = state.status === "submitting" || state.status === "succeeded";
  // Where it offers the talk, a chosen statement of the result is corrected through it, not asked about in chat (N-A).
  // A talk runs the agent as a reply does, so module C's reply decision says who may, here as below a review (Sol review,
  // 25 Nov, P2).
  const talks = definition.kind === "review_output" && definition.talk;
  const talking = actionDecision(overview.viewer, "request_reply");
  const { correction, talkKey, opening } = useTalkCorrection(entry.number);

  const send = () => {
    submit(async () => {
      await answerHumanStep(threadId, {
        answersEntry: entry.number,
        comment: comment.trim() === "" ? null : comment.trim(),
        choice: definition.kind === "choice" ? choice : null,
        result: result === null ? null : sentResult(result),
        workspaceFile: definition.kind === "workspace_file" ? workspaceFile.trim() : null,
        clientRequestId,
      });
      review?.markSent();
      clearPreparedAnswer(threadId);
    });
  };

  const editedView = review === null || definition.kind !== "review_output" ? undefined : {
    slot: definition.input,
    view: <AnnotationSetView output={review.edited} editing={settled ? undefined : review.editor} problems={problems} />,
  };
  return (
    <>
      <ShownReports.Provider value={shown.report}>
        <StatementCorrectionContext.Provider value={talks && !settled && talking.refusal === null ? correction : null}>
          <HumanStepInputs payload={payload} edited={editedView} />
        </StatementCorrectionContext.Provider>
      </ShownReports.Provider>
      <div className="app-surface-muted space-y-2 rounded p-3">
        {definition.kind === "choice" ? (
          <FieldGroup legend={t("threads.humanStep.choose")}>
            {definition.options.map((option) => (
              <OptionLabel key={option.key}>
                <input type="radio" name={`choice-${String(entry.number)}`} checked={choice === option.key} onChange={() => { setChoice(option.key); }} />
                {choiceLabels?.[option.key] ?? option.label}
              </OptionLabel>
            ))}
          </FieldGroup>
        ) : null}
        {definition.kind === "review_output" ? (
          <p className="app-text text-xs">{t(review === null ? "threads.humanStep.reviewHint" : "threads.humanStep.reviewAnnotationsHint")}</p>
        ) : null}
        {closedOn === null ? null : <WorkspaceAccessLine closedOn={closedOn} />}
        {definition.kind === "workspace_file" ? (
          <Field label={t("threads.humanStep.workspaceFile", { suffixes: definition.suffixes.join(", ") })} hint={t("threads.humanStep.workspaceFileHint")}>
            {(control) => (
              <input {...control} className={FORM_CONTROL_CLASS} value={workspaceFile} placeholder="my-corpus/document.pdf" onChange={(event) => { setWorkspaceFile(event.target.value); }} />
            )}
          </Field>
        ) : null}
        <Field label={commentRequired ? t("threads.humanStep.commentRequired") : t("threads.humanStep.comment")}>
          {(control) => (
            <TextArea {...control} className={FORM_CONTROL_CLASS} rows={2} value={comment} onChange={(event) => { setComment(event.target.value); }} />
          )}
        </Field>
        {state.status === "failed" ? <ErrorNotice error={state.error} /> : null}
        <div className="flex flex-wrap gap-2">
          <AppButton variant="primary" size="sm" disabled={!ready || settled} unavailable={waitsForShown} onClick={send}>
            {definition.kind !== "review_output" ? t("threads.humanStep.send") : review?.changed === true ? t("threads.humanStep.submitEdited") : t("threads.humanStep.confirm")}
          </AppButton>
          {review?.changed === true && !settled ? (
            <AppButton variant="secondary" size="sm" onClick={review.discard}>
              {t("editing.discard")}
            </AppButton>
          ) : null}
        </div>
        {talks ? (
          <TalkWithAgent
            key={talkKey}
            opening={opening}
            threadId={threadId}
            reviewEntry={entry.number}
            reviewed={reviewed?.output_kind ?? null}
            result={review?.changed === true && result !== null ? sentResult(result) : null}
            disabled={settled}
            unavailable={talking.refusal === null ? undefined : refusalText(t, talking.refusal)}
            onSent={() => { review?.markSent(); }}
          />
        ) : null}
      </div>
    </>
  );
}

/** The result as the answer sends it, with the defaults the server's body expects. */
function sentResult(result: StructuredOutput): HumanInputRequest["result"] {
  switch (result.output_kind) {
    case "change_set":
      return { ...result, collection: result.collection ?? "project_content" };
    case "value":
      return result;
    case "annotations":
      return { ...result, documents: result.documents ?? [] };
    case "instance_data":
      // The server leaves an explicit claim out of what it sends (R6), and its body names one.
      return {
        ...result,
        documents: result.documents ?? [],
        statements: result.statements.map((statement) => ({ ...statement, claim: statement.claim ?? "explicit" })),
      };
  }
}

/** A workspace path the server will take: relative, with `/`, ending with an allowed suffix. */
function fitsSuffixes(path: string, suffixes: readonly string[]): boolean {
  if (path === "" || path.startsWith("/") || path.includes("\\") || path.split("/").some((part) => part === "" || part === "." || part === "..")) {
    return false;
  }
  return suffixes.length === 0 || suffixes.some((suffix) => path.toLowerCase().endsWith(suffix));
}

/**
 * An answer, and the result it sent: an annotation set shows in the span view, marked
 * confirmed or edited against the set the step reviewed (as v1 showed the reviewed
 * result). It says "reviewed" only where the step reviewed a result; an answer whose request the loaded log lacks (a
 * page further back) only says that a result was sent.
 */
export function HumanInputBody({ payload, reviewed, request }: { payload: HumanInputPayload; reviewed?: StructuredOutput; request?: ThreadEntry["payload"] }) {
  const { t, i18n } = useTranslation();
  const asked = request?.kind === "human_step_requested" ? request : null;
  const choices = asked === null ? null : responseDefinition(asked.response);
  const labels = asked === null ? null : (requestTranslation(asked, i18n.resolvedLanguage)?.choice_labels ?? null);
  const choice = (payload.choice !== null ? labels?.[payload.choice] : null) ?? (choices?.kind === "choice" ? choices.options.find((option) => option.key === payload.choice)?.label : null) ?? null;
  const result = payload.result;
  const edited = result?.output_kind === "annotations" && reviewed?.output_kind === "annotations" ? !sameAnnotations(reviewed, result) : null;
  // A release step's answer is its part of the release, not a reviewed result; the part is worded as the graph words it.
  const releasePart = choices?.kind === "release_part" ? t(`workflows.node.releaseParts.${choices.part}`) : null;
  const reviews = reviewed !== undefined || (choices !== null && reviewPartOf(choices) !== null);
  // A curator's answer in a review step says what they decided, a send-back above all (14 Dec).
  const decided = payload.review?.decision;
  const resultNote =
    decided !== undefined ? t(`threads.humanStep.decided.${decided}`)
    : releasePart !== null ? t("threads.humanStep.sentReleasePart", { part: releasePart })
    : edited !== null ? t(edited ? "threads.humanStep.editedResult" : "threads.humanStep.confirmedResult")
    : t(reviews ? "threads.humanStep.sentResult" : "threads.humanStep.sentAResult");
  return (
    <div className="space-y-1 text-sm">
      <p className="app-text-muted text-xs">
        <EntryLink entry={payload.answers_entry}>{t("threads.humanStep.answered", { entry: payload.answers_entry })}</EntryLink>
        {choice === null ? null : ` · ${t("threads.humanStep.chose", { choice })}`}
        {result === null && decided === undefined ? null : ` · ${resultNote}`}
      </p>
      {payload.comment === null ? null : <RunMarkdown content={payload.comment} className="app-markdown text-sm" />}
      {result?.output_kind === "annotations" ? (
        // A confirmed set is the one the request shows; an edited one opens, since it differs.
        <details open={edited !== false}>
          <summary className="app-text-muted cursor-pointer text-xs">{t("threads.humanStep.sentSet")}</summary>
          <AnnotationSetView output={result} />
        </details>
      ) : null}
    </div>
  );
}
