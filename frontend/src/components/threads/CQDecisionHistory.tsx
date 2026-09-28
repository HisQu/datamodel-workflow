import React from "react";
import { useTranslation } from "react-i18next";
import { CQDecisionBody, ThreadItem } from "../../threads/types";

interface Props { item: ThreadItem }

export default function CQDecisionHistory({ item }: Props) {
  const { t, i18n } = useTranslation();
  const decision = item.body as unknown as CQDecisionBody;
  const request = decision.request;
  if (!request || !decision.source?.collection || !decision.result) return null;
  const source = request.source;
  const sourceLabel = source.kind === "intent" ?
    `${t("threads.cqIntentSource")} ${source.item_id}` : source.kind === "draft" ?
    `${t("threads.cqDraftSource")} ${source.item_id} · ${t("threads.revision", { revision: source.revision })} · ${source.stage_id}` :
    `${t("threads.cqDecisionSource")} ${source.item_id}`;
  const selected = decision.source.collection.questions.filter(question =>
    request.source_question_ids.includes(question.id));
  const time = new Date(item.created_at);
  return <li className="threads-artifact" key={item.item_id}>
    <details><summary><strong>{t("threads.cqDecisionHistory", {
      action: t(`threads.cqDecisionAction.${request.action}`) })}</strong>
      <time dateTime={item.created_at}>{Number.isNaN(time.getTime()) ? item.created_at :
        time.toLocaleString(i18n.language, { dateStyle: "medium", timeStyle: "short" })}</time></summary>
      <div className="threads-cq-history">
        <p><strong>{decision.actor_id}</strong> · {sourceLabel}</p>
        <p>{t("threads.cqReason")}: {request.reason}</p>
        {source.kind === "intent" && <p><strong>{t("threads.cqIntentSource")}</strong> {String(decision.source.intent_text ?? "")}</p>}
        {source.kind !== "intent" && <><p><strong>{t("threads.cqSelectedQuestions")}</strong></p>
        <ul>{selected.map(question => <li key={question.id}><strong>{question.id}</strong> {question.question}
          {question.scope && <span> · {question.scope}</span>}
          {question.rationale && <small className="threads-hint"> · {question.rationale}</small>}</li>)}</ul></>}
        <p><strong>{t("threads.cqResultingCollection")}</strong> · {t("threads.cqUnassessed")}</p>
        {decision.result.questions.length ? <ul>{decision.result.questions.map(question =>
          <li key={question.id}><strong>{question.id}</strong> {question.question}
            {question.scope && <span> · {question.scope}</span>}
            {question.rationale && <small className="threads-hint"> · {question.rationale}</small>}</li>)}</ul> :
          <p>{t("threads.cqNoActiveQuestions")}</p>}
        {decision.links.length > 0 && <p className="threads-hint">{decision.links.map(link =>
          `${link.source_question_id} → ${link.result_question_id}`).join(" · ")}</p>}
        {decision.result.unresolved.length > 0 && <p className="threads-hint">
          {t("threads.unresolved")}: {decision.result.unresolved.join(" · ")}</p>}
        <details><summary>{t("threads.cqProvenance")}</summary>
          {typeof decision.source.attempt_item_id === "string" &&
            <p>{t("threads.cqPreparedAttempt")}: {decision.source.attempt_item_id}</p>}
          {typeof decision.source.input_sha256 === "string" &&
            <p>{t("threads.cqPreparedInput")}: {decision.source.input_sha256}</p>}
          {typeof decision.source.prompt_sha256 === "string" &&
            <p>{t("threads.cqPrompt")}: {decision.source.prompt_sha256}</p>}
          <p>{t("threads.cqSource")}: {decision.source.source_sha256}</p>
          <p>{t("threads.cqResultingCollection")}: {decision.result_sha256}</p>
        </details>
      </div>
    </details>
  </li>;
}
