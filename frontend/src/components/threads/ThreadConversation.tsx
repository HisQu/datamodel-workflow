import React, { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { Thread, ThreadItem } from "../../threads/types";
import { getThreadWorkspace, threadWorkspaceGeneration, updateThreadWorkspace } from "../../threads/workspaceMemory";
import AppButton from "../ui/AppButton";
import { FORM_CONTROL_CLASS } from "../ui/formStyles";

interface Props {
  thread: Thread;
  items: ThreadItem[];
  ownerId: string;
  busy: boolean;
  onAddMessage: (text: string) => Promise<boolean>;
  children?: React.ReactNode;
}

function itemTime(value: string, locale: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "" : date.toLocaleString(locale, { dateStyle: "medium", timeStyle: "short" });
}

export default function ThreadConversation({ thread, items, ownerId, busy, onAddMessage, children }: Props) {
  const { t, i18n } = useTranslation();
  const [draft, setDraft] = useState(() => getThreadWorkspace(ownerId, thread.branch, thread._id).draft);
  const scrollRef = useRef<HTMLDivElement>(null);
  const initialized = useRef(false);
  const mounted = useRef(true);
  const nearBottom = useRef(getThreadWorkspace(ownerId, thread.branch, thread._id).nearBottom);
  const ordered = useMemo(() => [...items].sort((left, right) => left.sequence - right.sequence), [items]);
  const lastSequence = ordered.length ? ordered[ordered.length - 1].sequence : 0;
  const canPost = thread.status === "needs_input" || thread.status === "needs_review" || thread.status === "failed";
  useEffect(() => () => { mounted.current = false; }, []);

  useLayoutEffect(() => {
    const element = scrollRef.current;
    if (!element || !ordered.length) return;
    const saved = getThreadWorkspace(ownerId, thread.branch, thread._id);
    element.scrollTop = !initialized.current || nearBottom.current ?
      (saved.nearBottom ? element.scrollHeight : saved.scrollTop) : saved.scrollTop;
    initialized.current = true;
  }, [lastSequence, ordered.length, ownerId, thread.branch, thread._id]);

  const rememberScroll = () => {
    const element = scrollRef.current;
    if (!element) return;
    nearBottom.current = element.scrollHeight - element.clientHeight - element.scrollTop < 80;
    updateThreadWorkspace(ownerId, thread.branch, thread._id, {
      scrollTop: element.scrollTop, nearBottom: nearBottom.current,
    });
  };
  const post = async () => {
    const text = draft.trim();
    if (!text) return;
    const generation = threadWorkspaceGeneration();
    const saved = await onAddMessage(text);
    if (saved && generation === threadWorkspaceGeneration()) {
      nearBottom.current = true;
      if (mounted.current) setDraft("");
      updateThreadWorkspace(ownerId, thread.branch, thread._id, { draft: "", nearBottom: true });
    }
  };

  return <section className="threads-conversation" aria-label={t("threads.conversation")}>
    <div className="threads-timeline" ref={scrollRef} onScroll={rememberScroll}>
      <ol>{ordered.map(item => {
        const time = itemTime(item.created_at, i18n.language);
        if (item.type === "user_message") return <li className="threads-message" key={item.item_id}>
          <div className="threads-message-meta"><strong>{t("threads.you")}</strong><time dateTime={item.created_at}>{time}</time></div>
          <p>{item.body.text}</p>
        </li>;
        if (item.type === "draft") {
          const report = item.body.content?.report;
          const revision = typeof item.body.revision === "number" ? item.body.revision : null;
          const heading = <>{t("threads.draftActivity", { revision: revision ?? "?" })} ·
            {report ? (report.valid ? t("threads.validDraft") : t("threads.invalidDraft")) : t("threads.draftSaved")}
            <time dateTime={item.created_at}>{time}</time></>;
          return <li className="threads-artifact" key={item.item_id}>{report?.issues?.length ?
            <details><summary>{heading}</summary><ul>{report.issues.map((issue, index) =>
              <li key={index}>{issue.location}: {issue.message}</li>)}</ul></details> :
            <div className="threads-activity-line">{heading}</div>}</li>;
        }
        const heading = <>{t(`threads.item.${item.type}`, { defaultValue: item.type })}<time dateTime={item.created_at}>{time}</time></>;
        const detail = item.type === "status" ? String(item.body.to ?? "") :
          item.type === "attempt" && item.body.prepared?.document ?
            `${item.body.prepared.document.document_id} · ${item.body.prepared.document.revision}` : "";
        return <li className="threads-activity" key={item.item_id}>{detail ?
          <details><summary>{heading}</summary><p>{detail}</p></details> :
          <div className="threads-activity-line">{heading}</div>}</li>;
      })}</ol>
    </div>
    {children}
    {canPost && <div className="threads-message-composer">
      <label htmlFor="threads-message-input">{t("threads.addMessage")}</label>
      <textarea id="threads-message-input" className={FORM_CONTROL_CLASS} rows={3} maxLength={16000}
        value={draft} disabled={busy} onChange={event => {
          setDraft(event.target.value);
          updateThreadWorkspace(ownerId, thread.branch, thread._id, { draft: event.target.value });
        }} />
      <div className="threads-actions"><AppButton variant="primary" disabled={busy || !draft.trim()} onClick={post}>{t("threads.saveMessage")}</AppButton>
        <span className="threads-hint">{thread.task === "datamodel" ? t("threads.modellingUnavailable") : t("threads.messageOnly")}</span></div>
    </div>}
  </section>;
}
