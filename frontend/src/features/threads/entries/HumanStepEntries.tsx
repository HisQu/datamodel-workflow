import { useCallback, useMemo, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import type { HumanInputPayload, HumanStepRequestedPayload, ThreadEntry } from "../../../api/threads/liveMessages";
import { isJsonObject } from "../../../api/http/jsonDecoding";
import { answerHumanStep, newClientKey } from "../../../api/threads/threadsApi";
import { appPaths } from "../../../shared/routing/appPaths";
import { clearFirstMessage, readFirstMessage } from "../start/firstMessage";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import MarkdownRenderer from "../../../ui/content/MarkdownRenderer";
import { FORM_CONTROL_CLASS, FORM_LABEL_WITH_SPACING_CLASS } from "../../../ui/styles/formStyles";
import { answerProblems, NO_ANSWER_PROBLEMS } from "../../annotation/annotationEditing";
import AnnotationSetView from "../../annotation/AnnotationSetView";
import { useAnnotationSetEditing } from "../../annotation/useAnnotationSetEditing";
import { useThreadContext } from "../page/threadPageContext";

/**
 * Human steps (workflows.md W-11): the frozen instructions and inputs, and, while the step
 * waits, the answer: a comment, a choice, or the reviewed result, confirmed or edited. A
 * review of annotations edits them in v1's span editor; the person's set is what the
 * Workflow proposes (decision.dmw.review-makes-the-proposal).
 */
export function HumanStepRequestedBody({ entry, payload }: { entry: ThreadEntry; payload: HumanStepRequestedPayload }) {
  const { t } = useTranslation();
  const { openHumanStepEntry, mayWrite } = useThreadContext();
  const open = openHumanStepEntry === entry.number;
  return (
    <div className="space-y-2">
      <p className="app-text-muted text-xs">{t("threads.humanStep.requested", { step: payload.step_key })}</p>
      <MarkdownRenderer content={payload.instructions} className="app-markdown text-sm" />
      {open && mayWrite ? <HumanStepAnswer entry={entry} payload={payload} /> : <HumanStepInputs inputs={payload.inputs} />}
      {open && !mayWrite ? <p className="app-text-muted text-xs">{t("threads.humanStep.cannotAnswer")}</p> : null}
    </div>
  );
}

type HumanStepInput = HumanStepRequestedPayload["inputs"][number];

/** Each input, folded unless it is the only one; `edited` draws one slot's input in its place. */
function HumanStepInputs({ inputs, edited }: { inputs: readonly HumanStepInput[]; edited?: { slot: string; view: ReactNode } }) {
  const { t } = useTranslation();
  return inputs.map((input) => (
    <details key={input.slot} open={inputs.length === 1 || input.slot === edited?.slot}>
      <summary className="app-text-muted cursor-pointer text-xs">
        {t("threads.humanStep.input", { slot: input.slot })}
        {input.from_entry === null ? null : ` · #${String(input.from_entry)}`}
      </summary>
      {input.slot === edited?.slot ? edited.view : <HumanStepInputView input={input} />}
    </details>
  ));
}

/** A tool's text (such as a converter's findings) reads as Markdown; a change set links to
 * its review; everything else as the text the server rendered. */
function HumanStepInputView({ input }: { input: HumanStepInput }) {
  const { t } = useTranslation();
  const value = input.value;
  if (value?.output_kind === "value" && value.value_kind === "text" && typeof value.value === "string") {
    return <MarkdownRenderer content={value.value} className="app-markdown app-surface-muted mt-1 max-h-96 overflow-auto rounded p-2 text-sm" />;
  }
  if (value?.output_kind === "annotations") {
    return <AnnotationSetView output={value} />;
  }
  if (value?.output_kind === "change_set") {
    const path = value.collection === "corpus" ? appPaths.importProposal(value.change_set_id) : appPaths.review(value.change_set_id);
    return (
      <p className="mt-1 text-sm">
        <Link to={path} className="app-link underline">{t("threads.output.openReview")}</Link>
      </p>
    );
  }
  return <pre className="app-code-panel mt-1 max-h-64 overflow-auto whitespace-pre-wrap p-2 text-xs">{input.text}</pre>;
}

type ResponseDefinition =
  | { readonly kind: "text" }
  | { readonly kind: "choice"; readonly options: readonly { key: string; label: string }[] }
  | { readonly kind: "review_output"; readonly input: string; readonly commentRequired: boolean }
  | { readonly kind: "workspace_file"; readonly suffixes: readonly string[] };

/** The step's response definition, read leniently: the entry stores it as plain JSON. */
function responseDefinition(response: HumanStepRequestedPayload["response"]): ResponseDefinition {
  const kind = response["kind"];
  if (kind === "choice" && Array.isArray(response["options"])) {
    const options = (response["options"] as unknown[]).flatMap((option) => {
      if (!isJsonObject(option)) return [];
      const { key, label } = option;
      return typeof key === "string" && typeof label === "string" ? [{ key, label }] : [];
    });
    return { kind: "choice", options };
  }
  if (kind === "review_output" && typeof response["input"] === "string") {
    return { kind: "review_output", input: response["input"], commentRequired: response["comment"] === "required" };
  }
  if (kind === "workspace_file") {
    const suffixes = Array.isArray(response["suffixes"]) ? (response["suffixes"] as unknown[]).filter((suffix): suffix is string => typeof suffix === "string") : [];
    return { kind: "workspace_file", suffixes };
  }
  return { kind: "text" };
}

function HumanStepAnswer({ entry, payload }: { entry: ThreadEntry; payload: HumanStepRequestedPayload }) {
  const { t } = useTranslation();
  const { threadId } = useThreadContext();
  const definition = responseDefinition(payload.response);
  const [comment, setComment] = useState(() => readFirstMessage(threadId) ?? "");
  const [choice, setChoice] = useState<string | null>(null);
  const [workspaceFile, setWorkspaceFile] = useState("");
  const [clientRequestId] = useState(newClientKey);
  const { state, submit, reset } = useSubmission();
  const reviewed = definition.kind === "review_output" ? (payload.inputs.find((input) => input.slot === definition.input)?.value ?? null) : null;
  // An edit changes what would be sent: a refusal of the earlier set no longer applies.
  const failed = state.status === "failed";
  const forgetRefusal = useCallback(() => { if (failed) reset(); }, [failed, reset]);
  // Annotations are edited in the span editor; instance data and change sets are confirmed
  // as they are; a tool's value is shown for review but not sent back.
  const review = useAnnotationSetEditing(reviewed?.output_kind === "annotations" ? reviewed : null, forgetRefusal);
  const result = review?.edited ?? (reviewed?.output_kind === "value" ? null : reviewed);
  const problems = useMemo(() => (state.status === "failed" ? answerProblems(state.error) : NO_ANSWER_PROBLEMS), [state]);
  const commentMissing = (definition.kind === "text" || (definition.kind === "review_output" && definition.commentRequired)) && comment.trim() === "";
  const fileMissing = definition.kind === "workspace_file" && !fitsSuffixes(workspaceFile.trim(), definition.suffixes);
  const ready = !commentMissing && !fileMissing && (definition.kind !== "choice" || choice !== null);
  const settled = state.status === "submitting" || state.status === "succeeded";

  const send = () => {
    submit(async () => {
      await answerHumanStep(threadId, {
        answersEntry: entry.number,
        comment: comment.trim() === "" ? null : comment.trim(),
        choice: definition.kind === "choice" ? choice : null,
        result: result?.output_kind === "change_set" ? { ...result, collection: result.collection ?? "project_content" } : result === null ? null : { ...result, documents: result.documents ?? [] },
        workspaceFile: definition.kind === "workspace_file" ? workspaceFile.trim() : null,
        clientRequestId,
      });
      clearFirstMessage(threadId);
    });
  };

  const editedView = review === null || definition.kind !== "review_output" ? undefined : {
    slot: definition.input,
    view: <AnnotationSetView output={review.edited} editing={settled ? undefined : review.editor} problems={problems} />,
  };
  return (
    <>
      <HumanStepInputs inputs={payload.inputs} edited={editedView} />
      <div className="app-surface-muted space-y-2 rounded p-3">
        {definition.kind === "choice" ? (
          <fieldset className="space-y-1">
            <legend className={FORM_LABEL_WITH_SPACING_CLASS}>{t("threads.humanStep.choose")}</legend>
            {definition.options.map((option) => (
              <label key={option.key} className="app-text flex items-center gap-2 text-sm">
                <input type="radio" name={`choice-${String(entry.number)}`} checked={choice === option.key} onChange={() => { setChoice(option.key); }} />
                {option.label}
              </label>
            ))}
          </fieldset>
        ) : null}
        {definition.kind === "review_output" ? (
          <p className="app-text text-xs">{review === null ? t("threads.humanStep.reviewHint", { input: definition.input }) : t("threads.humanStep.reviewAnnotationsHint")}</p>
        ) : null}
        {definition.kind === "workspace_file" ? (
          <label className="block text-sm">
            <span className={FORM_LABEL_WITH_SPACING_CLASS}>{t("threads.humanStep.workspaceFile", { suffixes: definition.suffixes.join(", ") })}</span>
            <input className={FORM_CONTROL_CLASS} value={workspaceFile} placeholder="my-corpus/document.pdf" onChange={(event) => { setWorkspaceFile(event.target.value); }} />
            <span className="app-help-text text-xs">{t("threads.humanStep.workspaceFileHint")}</span>
          </label>
        ) : null}
        <label className="block text-sm">
          <span className={FORM_LABEL_WITH_SPACING_CLASS}>{commentMissing ? t("threads.humanStep.commentRequired") : t("threads.humanStep.comment")}</span>
          <textarea className={FORM_CONTROL_CLASS} rows={3} value={comment} onChange={(event) => { setComment(event.target.value); }} />
        </label>
        {state.status === "failed" ? <ErrorNotice error={state.error} /> : null}
        <AppButton variant="primary" size="sm" disabled={!ready || settled} onClick={send}>
          {definition.kind !== "review_output" ? t("threads.humanStep.send") : review?.changed === true ? t("threads.humanStep.submitEdited") : t("threads.humanStep.confirm")}
        </AppButton>
      </div>
    </>
  );
}

/** A workspace path the server will take: relative, with `/`, ending with an allowed suffix. */
function fitsSuffixes(path: string, suffixes: readonly string[]): boolean {
  if (path === "" || path.startsWith("/") || path.includes("\\") || path.split("/").some((part) => part === "" || part === "." || part === "..")) {
    return false;
  }
  return suffixes.length === 0 || suffixes.some((suffix) => path.toLowerCase().endsWith(suffix));
}

export function HumanInputBody({ payload }: { payload: HumanInputPayload }) {
  const { t } = useTranslation();
  return (
    <div className="space-y-1 text-sm">
      <p className="app-text-muted text-xs">
        {t("threads.humanStep.answered", { entry: payload.answers_entry })}
        {payload.choice === null ? null : ` · ${t("threads.humanStep.chose", { choice: payload.choice })}`}
        {payload.result === null ? null : ` · ${t("threads.humanStep.sentResult")}`}
      </p>
      {payload.comment === null ? null : <MarkdownRenderer content={payload.comment} className="app-markdown text-sm" />}
    </div>
  );
}
