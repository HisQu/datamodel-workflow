import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { ApiClient } from "../../api/client";
import { createThreadApi } from "../../threads/api";
import { cqThreadDecisionChoice, CQSourceChoice } from "../../threads/cqDecisions";
import { Thread, ThreadItem } from "../../threads/types";
import { useThreadList } from "../../threads/useThreadList";
import AppButton from "../ui/AppButton";
import { FORM_CONTROL_CLASS, FORM_LABEL_CLASS } from "../ui/formStyles";

interface Props {
  api: ApiClient;
  branch: string;
  currentThreadId: string;
  disabled?: boolean;
  onChoose: (choice: CQSourceChoice) => void;
}

const PAGE_SIZE = 50;

/** Lists only owned datamodel threads, then only their saved CQ decisions. */
export default function CQThreadDecisionPicker({ api, branch, currentThreadId, disabled = false, onChoose }: Props) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  return <details className="threads-model-detail threads-cq-other-thread"
    onToggle={event => setOpen(event.currentTarget.open)}>
    <summary>{t("threads.cqFromAnotherThread")}</summary>
    {open && <DecisionChoices key={JSON.stringify([branch, currentThreadId])}
      api={api} branch={branch}
      currentThreadId={currentThreadId} disabled={disabled} onChoose={onChoose} />}
  </details>;
}

function DecisionChoices({ api, branch, currentThreadId, disabled = false, onChoose }: Props) {
  const { t, i18n } = useTranslation();
  const threadApi = useMemo(() => createThreadApi(api), [api]);
  const list = useThreadList(threadApi, undefined, branch, "datamodel");
  const decisionRequest = useRef(0);
  const [decisionsClient, setDecisionsClient] = useState(threadApi);
  const [selectedThread, setSelectedThread] = useState<Thread | null>(null);
  const [decisions, setDecisions] = useState<ThreadItem[]>([]);
  const [decisionsLoading, setDecisionsLoading] = useState(false);
  const [decisionsError, setDecisionsError] = useState(false);
  const [decisionsMore, setDecisionsMore] = useState(false);
  const [decisionAfter, setDecisionAfter] = useState(0);

  const loadDecisions = useCallback(async (thread: Thread, after = 0) => {
    const request = ++decisionRequest.current;
    setDecisionsLoading(true); setDecisionsError(false);
    try {
      const rows = await threadApi.cqDecisionItems(thread._id, after, PAGE_SIZE);
      if (request !== decisionRequest.current) return;
      setDecisions(previous => after ? [...previous, ...rows] : rows);
      setDecisionsMore(rows.length === PAGE_SIZE);
      setDecisionAfter(rows.length ? rows[rows.length - 1].sequence : after);
    } catch {
      if (request === decisionRequest.current) setDecisionsError(true);
    } finally { if (request === decisionRequest.current) setDecisionsLoading(false); }
  }, [threadApi]);
  useEffect(() => {
    decisionRequest.current += 1;
    setDecisionsClient(threadApi);
    setSelectedThread(null); setDecisions([]); setDecisionsLoading(false); setDecisionsError(false);
    setDecisionsMore(false); setDecisionAfter(0);
    return () => { decisionRequest.current += 1; };
  }, [branch, currentThreadId, threadApi]);
  const chooseThread = (thread: Thread) => {
    decisionRequest.current += 1;
    setDecisionsClient(threadApi);
    setSelectedThread(thread); setDecisions([]); setDecisionsMore(false); setDecisionAfter(0);
    void loadDecisions(thread);
  };
  const date = (value: string | null | undefined) => {
    if (!value) return "";
    const parsed = new Date(value);
    return Number.isNaN(parsed.getTime()) ? "" : parsed.toLocaleDateString(i18n.language);
  };
  const visibleThread = decisionsClient === threadApi ? selectedThread : null;
  const available = visibleThread ? decisions.map(item => cqThreadDecisionChoice(visibleThread, item))
    .filter((choice): choice is CQSourceChoice => Boolean(choice)) : [];
  const threads = list.threads.filter(thread => thread._id !== currentThreadId);
  return <>
    {list.error && <p className="threads-hint">{t("threads.cqOtherThreadUnavailable")}
      <AppButton size="xs" onClick={() => void list.reload()}>{t("threads.retry")}</AppButton></p>}
    <label className={FORM_LABEL_CLASS} htmlFor="threads-cq-other-search">{t("threads.find")}</label>
    <input id="threads-cq-other-search" className={FORM_CONTROL_CLASS} value={list.queryInput}
      onChange={event => list.setQueryInput(event.target.value)} maxLength={120}
      placeholder={t("threads.findPlaceholder")} />
    {list.loading && <p role="status" className="threads-hint">{t("threads.loadingList")}</p>}
    {!list.loading && !list.error && !threads.length &&
      <p className="threads-hint">{t("threads.cqOtherThreadsEmpty")}</p>}
    {threads.length > 0 && <><p className="threads-hint">{t("threads.cqChooseOtherThread")}</p>
      <ul>{threads.map(thread => <li key={thread._id}>
        <AppButton size="xs" variant={visibleThread?._id === thread._id ? "primary" : "secondary"}
          onClick={() => chooseThread(thread)}>{thread.intent_preview || thread.message_preview || t("threads.untitled")}
          {date(thread.updated_at) && <> · {date(thread.updated_at)}</>}</AppButton>
      </li>)}</ul></>}
    {list.hasMore && <AppButton size="xs" disabled={list.loadingMore} onClick={() => void list.loadMore()}>
      {t("threads.loadMore")}</AppButton>}
    {visibleThread && <>
      <p className="threads-hint">{t("threads.cqChooseOtherDecision")}</p>
      {decisionsError && <p className="threads-hint">{t("threads.cqOtherDecisionsUnavailable")}
        <AppButton size="xs" onClick={() => void loadDecisions(visibleThread, decisionAfter)}>
          {t("threads.retry")}</AppButton></p>}
      {decisionsLoading && <p role="status" className="threads-hint">{t("threads.loadingList")}</p>}
      {!decisionsLoading && !decisionsError && !available.length &&
        <p className="threads-hint">{t("threads.cqOtherDecisionsEmpty")}</p>}
      <ul>{available.map(choice => <li key={choice.key}><AppButton size="xs" disabled={disabled}
        onClick={() => { if (!disabled) onChoose(choice); }}>
        {choice.proposal.questions[0].question}
        {choice.proposal.questions.length > 1 && <> · +{choice.proposal.questions.length - 1}</>}
        {date(choice.createdAt) && <> · {date(choice.createdAt)}</>}</AppButton></li>)}</ul>
      {decisionsMore && <AppButton size="xs" disabled={decisionsLoading}
        onClick={() => void loadDecisions(visibleThread, decisionAfter)}>{t("threads.loadMore")}</AppButton>}
    </>}
  </>;
}
