import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { ApiClient } from "../../api/client";
import { createThreadApi } from "../../threads/api";
import { CQCatalogueMenu, CQDecisionAction, CQDecisionRequest, CQQuestion, Thread, ThreadItem } from "../../threads/types";
import { cqSourceChoices, CQSourceChoice } from "../../threads/cqDecisions";
import AppButton from "../ui/AppButton";
import CQCatalogueEvidence from "./CQCatalogueEvidence";
import CQThreadDecisionPicker from "./CQThreadDecisionPicker";
import { FORM_CONTROL_CLASS, FORM_LABEL_CLASS, FORM_SELECT_CLASS } from "../ui/formStyles";

const SCOPE_OPTIONS = ["document", "segment", "corpus"] as const;

interface Props {
  api?: ApiClient;
  thread: Thread;
  items: ThreadItem[];
  busy: boolean;
  onSave: (request: CQDecisionRequest) => Promise<boolean>;
}

interface SelectedCollection { key: string; selectedIds: string[] }
const actions: CQDecisionAction[] = ["keep", "reword", "merge", "split", "defer", "retire"];

function selectedQuestions(collections: SelectedCollection[], choices: CQSourceChoice[]): CQQuestion[] {
  return collections.flatMap(collection => choices.find(choice => choice.key === collection.key)?.proposal.questions
    .filter(question => collection.selectedIds.includes(question.id)) ?? []);
}

function newQuestion(existingIds: ReadonlySet<string> = new Set()): CQQuestion {
  const base = `cq_${crypto.randomUUID().replace(/-/g, "")}`;
  let id = base;
  for (let suffix = 2; existingIds.has(id); suffix++) id = `${base}_${suffix}`;
  return { id, question: "", rationale: "", scope: "document" };
}

function allInputIds(collections: SelectedCollection[], choices: CQSourceChoice[]): Set<string> {
  return new Set(collections.flatMap(collection => choices.find(choice => choice.key === collection.key)
    ?.proposal.questions.map(question => question.id) ?? []));
}

function initialResults(action: CQDecisionAction, selected: CQQuestion[], existingIds: ReadonlySet<string>): CQQuestion[] {
  if (action === "author") return [newQuestion(existingIds)];
  if (action === "keep" || action === "reword") return selected.length === 1 ? [{ ...selected[0] }] : [];
  if (action === "merge") return [{ ...newQuestion(existingIds), scope: selected[0]?.scope ?? "document" }];
  if (action === "split") {
    const first = newQuestion(existingIds);
    return [{ ...first, scope: selected[0]?.scope ?? "document" },
      { ...newQuestion(new Set([...Array.from(existingIds), first.id])), scope: selected[0]?.scope ?? "document" }];
  }
  return [];
}

function validSelection(action: CQDecisionAction, count: number): boolean {
  if (action === "author") return count === 0;
  return action === "merge" ? count >= 2 : action === "defer" || action === "retire" ? count >= 1 : count === 1;
}

export default function CQDecisionEditor({ api, thread, items, busy, onSave }: Props) {
  const { t, i18n } = useTranslation();
  const [catalogue, setCatalogue] = useState<CQCatalogueMenu | null>(null);
  const [catalogueAttempted, setCatalogueAttempted] = useState(false);
  const [catalogueLoading, setCatalogueLoading] = useState(false);
  const [catalogueError, setCatalogueError] = useState(false);
  const [otherChoices, setOtherChoices] = useState<CQSourceChoice[]>([]);
  const catalogueRequest = useRef(0);
  const editorDetails = useRef<HTMLDetailsElement>(null);
  const loadCatalogue = useCallback(() => {
    if (!api) return;
    const request = ++catalogueRequest.current;
    setCatalogueAttempted(true); setCatalogueLoading(true); setCatalogueError(false);
    void createThreadApi(api).cqCatalogue(thread._id).then(menu => {
      if (request === catalogueRequest.current) setCatalogue(menu);
    }).catch(() => {
      if (request === catalogueRequest.current) setCatalogueError(true);
    }).finally(() => { if (request === catalogueRequest.current) setCatalogueLoading(false); });
  }, [api, thread._id]);
  useEffect(() => {
    catalogueRequest.current += 1;
    setCatalogue(null); setCatalogueAttempted(false); setCatalogueLoading(false); setCatalogueError(false);
    if (editorDetails.current?.open) loadCatalogue();
    return () => { catalogueRequest.current += 1; };
  }, [api, thread._id, thread.branch, loadCatalogue]);
  const choices = useMemo(() => [...cqSourceChoices(items, thread._id, catalogue), ...otherChoices],
    [items, thread._id, catalogue, otherChoices]);
  const [collections, setCollections] = useState<SelectedCollection[]>([]);
  const [action, setAction] = useState<CQDecisionAction>("reword");
  const [results, setResults] = useState<CQQuestion[]>([]);
  const [reason, setReason] = useState("");
  const pending = useRef<{ fingerprint: string; operationId: string } | null>(null);
  useEffect(() => {
    setOtherChoices([]); setCollections([]); setAction("reword"); setResults([]); setReason(""); pending.current = null;
  }, [thread._id, thread.branch]);
  const source = choices.find(choice => choice.key === collections[0]?.key);
  const selected = selectedQuestions(collections, choices);
  const inputIds = allInputIds(collections, choices);
  const sourceDate = (choice: CQSourceChoice) => {
    if (!choice.createdAt) return "";
    const date = new Date(choice.createdAt);
    return Number.isNaN(date.getTime()) ? "" : ` · ${date.toLocaleDateString(i18n.language)}`;
  };
  const sourceLabel = (choice: CQSourceChoice) => choice.source.kind === "intent" ?
    t("threads.cqIntentSource") : choice.source.kind === "draft" ?
    `${t("threads.cqDraftSource")} ${choice.source.stage_id} · ${t("threads.revision", {
      revision: choice.source.revision })}${sourceDate(choice)}` :
    choice.source.kind === "catalogue" ?
      `${t("threads.cqCatalogueSource")} ${choice.source.module_id} / ${choice.source.cq_id} · ${choice.proposal.questions[0]?.question ?? ""}` :
    choice.source.kind === "thread_decision" ?
      `${t("threads.cqOtherThreadDecision")} · ${choice.otherThread?.title || t("threads.untitled")}${sourceDate(choice)}` :
      `${t("threads.cqDecisionSource")}${sourceDate(choice)}`;
  const resetResults = (next: SelectedCollection[], nextAction: CQDecisionAction) => {
    setResults(initialResults(nextAction, selectedQuestions(next, choices), allInputIds(next, choices)));
    pending.current = null;
  };
  const chooseSource = (key: string) => {
    const nextAction = choices.find(choice => choice.key === key)?.source.kind === "intent" ? "author" : "reword";
    const next = key ? [{ key, selectedIds: [] }] : [];
    setCollections(next); setAction(nextAction); resetResults(next, nextAction);
  };
  const chooseQuestions = (index: number, ids: string[]) => {
    const next = collections.map((collection, position) =>
      position === index ? { ...collection, selectedIds: ids } : collection);
    setCollections(next); resetResults(next, action);
  };
  const chooseAction = (next: CQDecisionAction) => {
    const nextCollections = next === "merge" ? collections : collections.slice(0, 1);
    setCollections(nextCollections); setAction(next); resetResults(nextCollections, next);
  };
  const addCollection = (key: string) => {
    if (!key || collections.some(collection => collection.key === key)) return;
    const next = [...collections, { key, selectedIds: [] }];
    setCollections(next); resetResults(next, action);
  };
  const chooseOtherDecision = (choice: CQSourceChoice) => {
    if (busy || collections.some(collection => collection.key === choice.key)) return;
    setOtherChoices(previous => previous.some(item => item.key === choice.key) ? previous : [...previous, choice]);
    const compare = action === "merge" && collections.length > 0;
    const nextAction = compare ? "merge" : "reword";
    const next = compare ? [...collections, { key: choice.key, selectedIds: [] }] :
      [{ key: choice.key, selectedIds: [] }];
    const nextChoices = [...choices, choice];
    setCollections(next); setAction(nextAction);
    setResults(initialResults(nextAction, selectedQuestions(next, nextChoices), allInputIds(next, nextChoices)));
    pending.current = null;
  };
  const removeCollection = (index: number) => {
    const next = collections.filter((_, position) => position !== index);
    setCollections(next); resetResults(next, action);
  };
  const updateResult = (index: number, change: Partial<CQQuestion>) => {
    setResults(previous => previous.map((question, position) => position === index ? { ...question, ...change } : question));
    pending.current = null;
  };
  const noResults = action === "defer" || action === "retire";
  const completeResults = results.length >= (action === "split" ? 2 : 1) && results.every(result =>
    result.question.trim() && result.rationale?.trim() && ["document", "segment", "corpus"].includes(result.scope ?? ""));
  const valid = Boolean(source && (source.source.kind === "intent" ? action === "author" : action !== "author") &&
    (action === "merge" || collections.length === 1) &&
    new Set(collections.map(collection => collection.key)).size === collections.length &&
    collections.every(collection => choices.some(choice => choice.key === collection.key) &&
      (action === "author" || collection.selectedIds.length > 0)) &&
    validSelection(action, selected.length) && reason.trim() &&
    (action !== "merge" || results.every(result => !inputIds.has(result.id))) &&
    (noResults || completeResults));
  const save = async () => {
    if (!source || !valid) return;
    const decision = { source_selections: collections.map(collection => ({
      source: choices.find(choice => choice.key === collection.key)!.source,
      source_question_ids: collection.selectedIds,
    })), action,
      results: action === "keep" ? [{ ...selected[0] }] : results.map(result => ({ ...result,
        question: result.question.trim(), rationale: result.rationale?.trim(), scope: result.scope })),
      reason: reason.trim() };
    const fingerprint = JSON.stringify(decision);
    if (pending.current?.fingerprint !== fingerprint) pending.current = {
      fingerprint, operationId: `cq_${crypto.randomUUID().replace(/-/g, "")}`,
    };
    const saved = await onSave({ ...decision, expected_revision: thread.revision,
      operation_id: pending.current.operationId });
    if (saved) {
      const next = [{ key: source.key, selectedIds: [] }];
      setCollections(next); resetResults(next, action); setReason(""); pending.current = null;
    }
  };

  if (!choices.length && !api) return null;
  return <details ref={editorDetails} className="threads-cq-editor" onToggle={event => {
    if (event.currentTarget.open && !catalogueAttempted) loadCatalogue();
  }}>
    <summary>{t("threads.cqConsolidation")}</summary>
    {catalogueLoading && <p role="status" className="threads-hint">{t("threads.cqCatalogueLoading")}</p>}
    {catalogueError && <p className="threads-hint">{t("threads.cqCatalogueUnavailable")}
      <AppButton size="xs" onClick={loadCatalogue} disabled={catalogueLoading}>{t("threads.retry")}</AppButton></p>}
    {api && <CQThreadDecisionPicker api={api} branch={thread.branch} currentThreadId={thread._id} disabled={busy}
      onChoose={chooseOtherDecision} />}
    {!choices.length && !catalogueLoading && !catalogueError &&
      <p className="threads-hint">{t("threads.cqNoSources")}</p>}
    {choices.length > 0 && <>
    <label className={FORM_LABEL_CLASS} htmlFor="threads-cq-source">{t("threads.cqBaseSource")}</label>
    <select id="threads-cq-source" className={FORM_SELECT_CLASS} value={collections[0]?.key ?? ""} disabled={busy}
      onChange={event => chooseSource(event.target.value)}>
      <option value="">{t("threads.cqChooseSource")}</option>
      {choices.map(choice => <option key={choice.key} value={choice.key}>{sourceLabel(choice)}</option>)}
    </select>
    {source && <>
      {source.intentText && <p className="threads-effective-intent"><strong>{t("threads.cqIntentSource")}</strong> {source.intentText}</p>}
      {source.source.kind !== "intent" && collections.map((collection, index) => {
        const choice = choices.find(candidate => candidate.key === collection.key);
        if (!choice) return null;
        return <fieldset className="threads-source-selection" key={collection.key}>
          <legend>{index === 0 ? t("threads.cqBaseCollection") :
            t("threads.cqCompareCollection", { number: index })}: {sourceLabel(choice)}</legend>
          {choice.catalogueEvidence && <CQCatalogueEvidence key={choice.key}
            source={choice.catalogueEvidence.source} question={choice.catalogueEvidence.question} />}
          {choice.proposal.questions.map(question => <label key={question.id}>
            <input type="checkbox" checked={collection.selectedIds.includes(question.id)} disabled={busy}
              onChange={event => chooseQuestions(index, event.target.checked ?
                [...collection.selectedIds, question.id] : collection.selectedIds.filter(id => id !== question.id))} />
            {choice.source.kind !== "thread_decision" &&
              <strong>{choice.source.kind === "catalogue" ? choice.source.cq_id : question.id}</strong>} {question.question}
            {question.scope && <span className="threads-hint"> · {question.scope}</span>}
            {question.rationale && <small className="threads-hint"> · {question.rationale}</small>}
          </label>)}
          {index > 0 && <AppButton size="xs" disabled={busy} onClick={() => removeCollection(index)}>
            {t("threads.cqRemoveCollection")}</AppButton>}
        </fieldset>;
      })}
      {source.source.kind !== "intent" && <><label className={FORM_LABEL_CLASS} htmlFor="threads-cq-action">{t("threads.cqAction")}</label>
      <select id="threads-cq-action" className={FORM_SELECT_CLASS} value={action} disabled={busy}
        onChange={event => chooseAction(event.target.value as CQDecisionAction)}>
        {actions.map(value => <option key={value} value={value}>{t(`threads.cqDecisionAction.${value}`)}</option>)}
      </select></>}
      {action === "merge" && <><label className={FORM_LABEL_CLASS} htmlFor="threads-cq-compare-source">
        {t("threads.cqCompareWith")}</label>
        <select id="threads-cq-compare-source" className={FORM_SELECT_CLASS} value="" disabled={busy}
          onChange={event => addCollection(event.target.value)}>
          <option value="">{t("threads.cqChooseCompare")}</option>
          {choices.filter(choice => choice.source.kind !== "intent" &&
            !collections.some(collection => collection.key === choice.key)).map(choice =>
            <option key={choice.key} value={choice.key}>{sourceLabel(choice)}</option>)}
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
            disabled={busy} onChange={event => {
              const scope = SCOPE_OPTIONS.find(option => option === event.target.value);
              if (scope) updateResult(index, { scope });
            }}>
            {SCOPE_OPTIONS.map(scope =>
              <option key={scope} value={scope}>{t(`threads.cqScopeOption.${scope}`)}</option>)}
          </select></>}
      </div>)}
      {(action === "split" || action === "author") && <div className="threads-actions">
        <AppButton size="xs" disabled={busy} onClick={() => setResults(previous =>
          [...previous, { ...newQuestion(new Set([...Array.from(inputIds), ...previous.map(result => result.id)])),
            scope: selected[0]?.scope ?? "document" }])}>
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
    </>}
  </details>;
}
