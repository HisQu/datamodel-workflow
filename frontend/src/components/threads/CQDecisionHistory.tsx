import React from "react";
import { useTranslation } from "react-i18next";
import { readCQDecision } from "../../threads/cqDecisions";
import { CQDecisionSource, ThreadItem } from "../../threads/types";
import { ReportDetails } from "./DraftReviewDetails";
import CQCatalogueEvidence from "./CQCatalogueEvidence";
import AppButton from "../ui/AppButton";

interface Props { item: Extract<ThreadItem, {type: "cq_decision"}>; onOpenThread?: (threadId: string) => void }

export default function CQDecisionHistory({ item, onOpenThread }: Props) {
  const { t, i18n } = useTranslation();
  const decision = readCQDecision(item.body);
  if (!decision) return null;
  const { body, selections, sources, links, action, reason } = decision;
  const collectionLabel = (index: number) => index === 0 ?
    t("threads.cqBaseCollection") : t("threads.cqCompareCollection", { number: index });
  const sourceLabel = (source: CQDecisionSource) => source.kind === "intent" ?
    t("threads.cqIntentSource") : source.kind === "draft" ?
    `${t("threads.cqDraftSource")} ${source.stage_id} · ${t("threads.revision", {
      revision: source.revision })}` : source.kind === "catalogue" ?
      `${t("threads.cqCatalogueSource")} ${source.module_id} / ${source.cq_id}` :
      source.kind === "thread_decision" ? t("threads.cqOtherThreadDecision") :
      source.kind === "saved_artifact" ? `${t("threads.cqDraftSource")} ${source.selector.stage_id}` :
      t("threads.cqDecisionSource");
  const time = item.created_at ? new Date(item.created_at) : null;
  return <li className="threads-artifact" key={item.item_id}>
    <details><summary><strong>{t("threads.cqDecisionHistory", {
      action: t(`threads.cqDecisionAction.${action}`) })}</strong>
      {time && !Number.isNaN(time.getTime()) && <time dateTime={item.created_at ?? undefined}>
        {time.toLocaleString(i18n.language, { dateStyle: "medium", timeStyle: "short" })}</time>}</summary>
      <div className="threads-cq-history">
        <p><strong>{t("threads.cqReason")}</strong>: {reason}</p>
        {selections.map((selection, index) => {
          const frozen = sources[index];
          const sourceSelection = selection.source;
          const sourceThreadId = sourceSelection.kind === "thread_decision" ? sourceSelection.thread_id :
            sourceSelection.kind === "saved_artifact" ? sourceSelection.selector.thread_id : undefined;
          const selected = (frozen.collection.questions ?? []).filter(question =>
            selection.source_question_ids.includes(question.id));
          return <div key={index}>
            <p><strong>{collectionLabel(index)}</strong> · {sourceLabel(sourceSelection)}</p>
            {sourceThreadId && onOpenThread && <AppButton size="xs"
              onClick={() => onOpenThread(sourceThreadId)}>{t("threads.cqOpenSourceThread")}</AppButton>}
            {sourceSelection.kind === "intent" ?
              <p>{String(frozen.kind === "intent" ? frozen.intent_text : "")}</p> : <>
                <p><strong>{t("threads.cqSelectedQuestions")}</strong></p>
                <ul>{selected.map(question => <li key={question.id}><strong>{question.question}</strong>
                  {question.scope && <span> · {question.scope}</span>}
                  {question.rationale && <small className="threads-hint"> · {question.rationale}</small>}</li>)}</ul>
              </>}
          </div>;
        })}
        <p><strong>{t("threads.cqResultingCollection")}</strong> · {t("threads.cqUnassessed")}</p>
        {body.result.questions?.length ? <ul>{body.result.questions?.map(question =>
          <li key={question.id}><strong>{question.question}</strong>
            {question.scope && <span> · {question.scope}</span>}
            {question.rationale && <small className="threads-hint"> · {question.rationale}</small>}</li>)}</ul> :
          <p>{t("threads.cqNoActiveQuestions")}</p>}
        {(body.result.unresolved ?? []).length > 0 && <p className="threads-hint">
          {t("threads.unresolved")}: {body.result.unresolved?.join(" · ")}</p>}
        <details><summary>{t("threads.cqProvenance")}</summary>
          <p>{t("threads.cqActorId")}: {body.actor_id}</p>
          {sources.map((source, index) => {
            const selectedSource = selections[index].source;
            return <div key={index}>
            <p><strong>{collectionLabel(index)}</strong> · {sourceLabel(selectedSource)}</p>
            {selectedSource.kind === "catalogue" && source.kind === "catalogue" ? <>
              <p>{t("threads.cqCatalogueClosure")}: <code className="break-all">
                {selectedSource.closure_sha256}</code></p>
              {source.catalogue_source && <p>{t("threads.cqCataloguePinnedSource")}: <code className="break-all">
                {source.catalogue_source.repository} / {source.catalogue_source.path} @ {source.catalogue_source.commit_sha}
              </code></p>}
              {source.catalogue_question && <CQCatalogueEvidence source={source.catalogue_source}
                question={source.catalogue_question} />}
            </> : selectedSource.kind === "thread_decision" ? <>
              <p>{t("threads.cqOtherThread")}: <code className="break-all">{selectedSource.thread_id}</code></p>
              <p>{t("threads.cqSourceItem")}: <code className="break-all">{selectedSource.item_id}</code></p>
              {source.kind === "thread_decision" && source.source_decision_sha256 && <p>{t("threads.cqOtherDecisionSnapshot")}:
                <code className="break-all"> {source.source_decision_sha256}</code></p>}
            </> : selectedSource.kind === "saved_artifact" ? <>
              <p>{t("threads.cqOtherThread")}: <code className="break-all">{selectedSource.selector.thread_id}</code></p>
              <p>{t("threads.cqSourceItem")}: <code className="break-all">{selectedSource.selector.item_id}</code></p>
              <p>{t("threads.cqSourceStage")}: <code className="break-all">{selectedSource.selector.stage_id}</code></p>
              <p>{t("threads.cqSourceHash")}: <code className="break-all">{selectedSource.selector.sha256}</code></p>
            </> : <p>{t("threads.cqSourceItem")}: {"item_id" in selectedSource ? selectedSource.item_id : ""}</p>}
            {selections[index].source_question_ids.length > 0 && <p>
              {t("threads.cqSelectedQuestionIds")}: {selections[index].source_question_ids.join(", ")}</p>}
            {"attempt_item_id" in source && typeof source.attempt_item_id === "string" &&
              <p>{t("threads.cqPreparedAttempt")}: {source.attempt_item_id}</p>}
            {"input_sha256" in source && typeof source.input_sha256 === "string" &&
              <p>{t("threads.cqPreparedInput")}: {source.input_sha256}</p>}
            {"prompt_sha256" in source && typeof source.prompt_sha256 === "string" &&
              <p>{t("threads.cqPrompt")}: {source.prompt_sha256}</p>}
            <p>{t("threads.cqSource")}: {source.source_sha256}</p>
            <ReportDetails title={t("threads.cqSourceSnapshot")} report={source.collection} />
          </div>; })}
          {links.length > 0 && <p>{links.map(link =>
            `${collectionLabel(link.source_selection_index)} ${link.source_question_id} → ${link.result_question_id}`)
            .join(" · ")}</p>}
          <p>{t("threads.cqResultingCollection")}: {body.result_sha256}</p>
          <ReportDetails title={t("threads.cqResultSnapshot")} report={body.result} />
        </details>
      </div>
    </details>
  </li>;
}
