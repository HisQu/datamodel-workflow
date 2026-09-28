import React, { useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { CQDecisionAction, CQDecisionBody, CQDecisionRequest, CQDecisionSource, CQProposal, CQQuestion, Thread, ThreadItem } from "../../threads/types";
import AppButton from "../ui/AppButton";
import { FORM_CONTROL_CLASS, FORM_LABEL_CLASS, FORM_SELECT_CLASS } from "../ui/formStyles";

interface Props {
  thread: Thread;
  items: ThreadItem[];
  busy: boolean;
  onSave: (request: CQDecisionRequest) => Promise<boolean>;
}

interface SourceChoice { key: string; createdAt: string; source: CQDecisionSource; proposal: CQProposal; intentText?: string }
const actions: CQDecisionAction[] = ["keep", "reword", "merge", "split", "defer", "retire"];

function decisionBody(item: ThreadItem): CQDecisionBody | null {
  if (item.type !== "cq_decision") return null;
  const body = item.body as unknown as CQDecisionBody;
  return Array.isArray(body.result?.questions) && Array.isArray(body.result?.unresolved) ? body : null;
}

function sourceChoices(items: ThreadItem[], threadId: string): SourceChoice[] {
  return [...items].sort((a, b) => b.sequence - a.sequence).flatMap<SourceChoice>(item => {
    if (item.type === "user_message" && item.item_id === `${threadId}:initial` && item.body.text?.trim())
      return [{ key: `intent:${item.item_id}`, createdAt: item.created_at,
        source: { kind: "intent", item_id: item.item_id }, proposal: { questions: [], unresolved: [] },
        intentText: item.body.text }];
    const decision = decisionBody(item);
    if (decision) return [{ key: `decision:${item.item_id}`, createdAt: item.created_at,
      source: { kind: "decision" as const, item_id: item.item_id }, proposal: decision.result }];
    const content = item.body.content;
    if (item.type !== "draft" || !content || (content.kind !== "datamodel" && content.kind !== "cqs")) return [];
    const revision = Number(item.body.revision);
    if (!Number.isInteger(revision)) return [];
    return (content.stages ?? []).filter(stage =>
      (stage.proposal_kind === "cq" || stage.proposal_kind === "plan") &&
      stage.report?.valid === true && stage.proposal?.questions?.length)
      .map(stage => ({ key: `draft:${item.item_id}:${stage.stage_id}`, createdAt: item.created_at,
        source: { kind: "draft" as const, item_id: item.item_id, revision, stage_id: stage.stage_id },
        proposal: { questions: stage.proposal!.questions!, unresolved: stage.proposal?.unresolved ?? [] } }));
  });
}

function newQuestion(): CQQuestion {
  return { id: `cq_${crypto.randomUUID().replace(/-/g, "")}`, question: "", rationale: "", scope: "document" };
}

function initialResults(action: CQDecisionAction, selected: CQQuestion[]): CQQuestion[] {
  if (action === "author") return [newQuestion()];
  if (action === "keep" || action === "reword") return selected.length === 1 ? [{ ...selected[0] }] : [];
  if (action === "merge") return [{ ...newQuestion(), scope: selected[0]?.scope ?? "document" }];
  if (action === "split") return [{ ...newQuestion(), scope: selected[0]?.scope ?? "document" },
    { ...newQuestion(), scope: selected[0]?.scope ?? "document" }];
  return [];
}

function validSelection(action: CQDecisionAction, count: number): boolean {
  if (action === "author") return count === 0;
  return action === "merge" ? count >= 2 : action === "defer" || action === "retire" ? count >= 1 : count === 1;
}

export default function CQDecisionEditor({ thread, items, busy, onSave }: Props) {
  const { t } = useTranslation();
  const choices = useMemo(() => sourceChoices(items, thread._id), [items, thread._id]);
  const [sourceKey, setSourceKey] = useState("");
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [action, setAction] = useState<CQDecisionAction>("reword");
  const [results, setResults] = useState<CQQuestion[]>([]);
  const [reason, setReason] = useState("");
  const pending = useRef<{ fingerprint: string; operationId: string } | null>(null);
  const source = choices.find(choice => choice.key === sourceKey);
  const selected = source?.proposal.questions.filter(question => selectedIds.includes(question.id)) ?? [];
  const chooseSource = (key: string) => {
    const nextAction = choices.find(choice => choice.key === key)?.source.kind === "intent" ? "author" : "reword";
    setSourceKey(key); setSelectedIds([]); setAction(nextAction);
    setResults(initialResults(nextAction, [])); pending.current = null;
  };
  const chooseQuestions = (ids: string[]) => {
    setSelectedIds(ids);
    const questions = source?.proposal.questions.filter(question => ids.includes(question.id)) ?? [];
    setResults(initialResults(action, questions)); pending.current = null;
  };
  const chooseAction = (next: CQDecisionAction) => {
    setAction(next); setResults(initialResults(next, selected)); pending.current = null;
  };
  const updateResult = (index: number, change: Partial<CQQuestion>) => {
    setResults(previous => previous.map((question, position) => position === index ? { ...question, ...change } : question));
    pending.current = null;
  };
  const noResults = action === "defer" || action === "retire";
  const completeResults = results.length >= (action === "split" ? 2 : 1) && results.every(result =>
    result.question.trim() && result.rationale?.trim() && ["document", "segment", "corpus"].includes(result.scope ?? ""));
  const valid = Boolean(source && (source.source.kind === "intent" ? action === "author" : action !== "author") &&
    validSelection(action, selected.length) && reason.trim() &&
    (noResults || completeResults));
  const save = async () => {
    if (!source || !valid) return;
    const decision = { source: source.source, action,
      source_question_ids: selectedIds, results: action === "keep" ? [{ ...selected[0] }] : results.map(result => ({ ...result,
        question: result.question.trim(), rationale: result.rationale?.trim(), scope: result.scope })),
      reason: reason.trim() };
    const fingerprint = JSON.stringify(decision);
    if (pending.current?.fingerprint !== fingerprint) pending.current = {
      fingerprint, operationId: `cq_${crypto.randomUUID().replace(/-/g, "")}`,
    };
    const saved = await onSave({ ...decision, expected_revision: thread.revision,
      operation_id: pending.current.operationId });
    if (saved) { setSelectedIds([]); setResults(initialResults(action, [])); setReason(""); pending.current = null; }
  };

  if (!choices.length) return null;
  return <details className="threads-cq-editor">
    <summary>{t("threads.cqConsolidation")}</summary>
    <label className={FORM_LABEL_CLASS} htmlFor="threads-cq-source">{t("threads.cqSource")}</label>
    <select id="threads-cq-source" className={FORM_SELECT_CLASS} value={sourceKey} disabled={busy}
      onChange={event => chooseSource(event.target.value)}>
      <option value="">{t("threads.cqChooseSource")}</option>
      {choices.map(choice => <option key={choice.key} value={choice.key}>{choice.source.kind === "intent" ?
        t("threads.cqIntentSource") : choice.source.kind === "draft" ?
        `${t("threads.cqDraftSource")} ${choice.source.stage_id} · ${t("threads.revision", { revision: choice.source.revision })}` :
        `${t("threads.cqDecisionSource")} · ${new Date(choice.createdAt).toLocaleString()}`}</option>)}
    </select>
    {source && <>
      {source.intentText && <p className="threads-effective-intent"><strong>{t("threads.cqIntentSource")}</strong> {source.intentText}</p>}
      {source.source.kind !== "intent" && <fieldset className="threads-source-selection"><legend>{t("threads.cqSelectedQuestions")}</legend>
        {source.proposal.questions.map(question => <label key={question.id}>
          <input type="checkbox" checked={selectedIds.includes(question.id)} disabled={busy}
            onChange={event => chooseQuestions(event.target.checked ? [...selectedIds, question.id] :
              selectedIds.filter(id => id !== question.id))} /> <strong>{question.id}</strong> {question.question}
          {question.scope && <span className="threads-hint"> · {question.scope}</span>}
          {question.rationale && <small className="threads-hint"> · {question.rationale}</small>}
        </label>)}
      </fieldset>}
      {source.source.kind !== "intent" && <><label className={FORM_LABEL_CLASS} htmlFor="threads-cq-action">{t("threads.cqAction")}</label>
      <select id="threads-cq-action" className={FORM_SELECT_CLASS} value={action} disabled={busy}
        onChange={event => chooseAction(event.target.value as CQDecisionAction)}>
        {actions.map(value => <option key={value} value={value}>{t(`threads.cqDecisionAction.${value}`)}</option>)}
      </select></>}
      {!validSelection(action, selected.length) && selected.length > 0 &&
        <p className="threads-hint">{t("threads.cqSelectionHint")}</p>}
      {results.map((result, index) => <div className="threads-cq-result" key={result.id}>
        <label className={FORM_LABEL_CLASS} htmlFor={`threads-cq-question-${index}`}>
          {t("threads.cqResult", { number: index + 1 })}</label>
        <textarea id={`threads-cq-question-${index}`} className={FORM_CONTROL_CLASS} rows={2}
          value={result.question} disabled={busy || action === "keep"}
          onChange={event => updateResult(index, { question: event.target.value })} />
        {action !== "keep" && <><label className={FORM_LABEL_CLASS} htmlFor={`threads-cq-rationale-${index}`}>
          {t("threads.cqRationale")}</label>
          <textarea id={`threads-cq-rationale-${index}`} className={FORM_CONTROL_CLASS} rows={2}
            value={result.rationale ?? ""} disabled={busy}
            onChange={event => updateResult(index, { rationale: event.target.value })} />
          <label className={FORM_LABEL_CLASS} htmlFor={`threads-cq-scope-${index}`}>
          {t("threads.cqScope")}</label>
          <select id={`threads-cq-scope-${index}`} className={FORM_SELECT_CLASS} value={result.scope ?? "document"}
            disabled={busy} onChange={event => updateResult(index, { scope: event.target.value })}>
            {(["document", "segment", "corpus"] as const).map(scope =>
              <option key={scope} value={scope}>{t(`threads.cqScopeOption.${scope}`)}</option>)}
          </select></>}
      </div>)}
      {(action === "split" || action === "author") && <div className="threads-actions">
        <AppButton size="xs" disabled={busy} onClick={() => setResults(previous =>
          [...previous, { ...newQuestion(), scope: selected[0]?.scope ?? "document" }])}>
          {t("threads.cqAddResult")}</AppButton>
        {results.length > (action === "author" ? 1 : 2) && <AppButton size="xs" disabled={busy}
          onClick={() => setResults(previous => previous.slice(0, -1))}>{t("threads.cqRemoveResult")}</AppButton>}
      </div>}
      <label className={FORM_LABEL_CLASS} htmlFor="threads-cq-reason">{t("threads.cqReason")}</label>
      <textarea id="threads-cq-reason" className={FORM_CONTROL_CLASS} rows={2} value={reason}
        disabled={busy} onChange={event => { setReason(event.target.value); pending.current = null; }} />
      <div className="threads-actions"><AppButton variant="primary" disabled={busy || !valid} onClick={save}>
        {t("threads.cqSaveDecision")}</AppButton><span className="threads-hint">{t("threads.cqUnassessedNotice")}</span></div>
    </>}
  </details>;
}
