import React, { useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { PreparePublicationRequest, PublicationPreparation, PublicationReadiness, ReviewedFixtureCQ, Thread } from "../../threads/types";
import AppButton from "../ui/AppButton";
import { FORM_CONTROL_CLASS, FORM_LABEL_CLASS } from "../ui/formStyles";
import { SelectDecision, validSelectDecision } from "./ReviewedSelectTable";
import ReviewedQuestionInput, { AskDecision } from "./ReviewedQuestionInput";

interface Props {
  thread: Thread;
  shapeReviewText: string;
  onReadiness: () => Promise<PublicationReadiness>;
  onPrepare: (request: PreparePublicationRequest) => Promise<PublicationPreparation>;
  onPublish: (request: { expected_revision: number; draft_item_id: string; draft_revision: number;
    expected_head_sha: string; acknowledgement_sha256: string; operation_id: string; version: string }) => Promise<{ commit_sha: string; tag: string }>;
}

function emptySelect(variables: string[]): SelectDecision {
  return { mode: "unset", revision: "", variables, rows: [] };
}

export function publicationIdentity(readiness: PublicationReadiness, answers: Record<string, AskDecision>,
  selectAnswers: Record<string, SelectDecision>, fixtureAsk: Record<string, AskDecision>,
  fixtureSelect: Record<string, SelectDecision>, shapeRevision: string): string {
  return JSON.stringify([readiness.expected_head_sha, readiness.expected_revision,
    readiness.draft_item_id, readiness.draft_revision, readiness.questions, answers, selectAnswers,
    fixtureAsk, fixtureSelect, shapeRevision]);
}

export default function ThreadPublicationPanel({ thread, shapeReviewText, onReadiness, onPrepare, onPublish }: Props) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const [readiness, setReadiness] = useState<PublicationReadiness | null>(null);
  const [answers, setAnswers] = useState<Record<string, AskDecision>>({});
  const [selectAnswers, setSelectAnswers] = useState<Record<string, SelectDecision>>({});
  const [fixtureAsk, setFixtureAsk] = useState<Record<string, AskDecision>>({});
  const [fixtureSelect, setFixtureSelect] = useState<Record<string, SelectDecision>>({});
  const [shapeRevision, setShapeRevision] = useState("");
  const [shapeOpened, setShapeOpened] = useState(false);
  const [ownedSourceOpened, setOwnedSourceOpened] = useState(false);
  const [version, setVersion] = useState("");
  const [prepared, setPrepared] = useState<{ identity: string; result: PublicationPreparation } | null>(null);
  const [acknowledged, setAcknowledged] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [published, setPublished] = useState<string | null>(null);
  const operation = useRef<{ identity: string; version: string; id: string } | null>(null);
  const identity = useMemo(() => readiness ? publicationIdentity(readiness, answers, selectAnswers,
    fixtureAsk, fixtureSelect, shapeRevision) : "",
    [readiness, answers, selectAnswers, fixtureAsk, fixtureSelect, shapeRevision]);
  const exactPreparation = prepared?.identity === identity ? prepared.result : null;
  useEffect(() => { setReadiness(null); setPrepared(null); setAcknowledged(false); setPublished(null); },
    [thread._id, thread.revision, thread.current_draft?.item_id]);
  const load = async () => {
    setBusy(true); setError(null); setPrepared(null); setAcknowledged(false); setOwnedSourceOpened(false);
    try {
      const current = await onReadiness();
      if (current.expected_revision !== thread.revision || current.draft_item_id !== thread.current_draft?.item_id)
        throw new Error(t("threads.publicationStale"));
      setReadiness(current);
    }
    catch (cause) { setError(cause instanceof Error ? cause.message : t("threads.actionFailed")); }
    finally { setBusy(false); }
  };
  const unsupported = readiness?.questions.some(question => !["ASK", "SELECT"].includes(question.query_kind)) ?? false;
  const fixtureQuestionIds = readiness?.required_fixture_question_ids ?? [];
  const fixtures = readiness?.accepted_fixture_ids ?? [];
  const fixtureReady = fixtures.every(fixture => fixtureQuestionIds.every(questionId => {
    const question = readiness?.questions.find(item => item.question_id === questionId);
    const key = JSON.stringify([fixture, questionId]);
    return question?.query_kind === "ASK" ? Boolean(fixtureAsk[key]?.answer && fixtureAsk[key]?.revision.trim()) :
      question?.query_kind === "SELECT" ? validSelectDecision(fixtureSelect[key] ?? emptySelect(question.variables ?? []),
        question.variables ?? []) : false;
  }));
  const readyToPrepare = Boolean(readiness && readiness.draft_item_id && readiness.draft_revision &&
    !readiness.blockers.length && !unsupported && fixtureReady && shapeRevision.trim() && shapeReviewText.trim() && readiness.questions.length &&
    readiness.questions.every(question => question.query_kind === "ASK" ? Boolean(
      answers[question.question_id]?.answer && answers[question.question_id]?.revision.trim()) :
      validSelectDecision(selectAnswers[question.question_id] ?? emptySelect(question.variables ?? []),
        question.variables ?? [])));
  const prepare = async () => {
    if (!readiness?.draft_item_id || !readiness.draft_revision || !readyToPrepare) return;
    setBusy(true); setError(null); setPrepared(null); setAcknowledged(false); setOwnedSourceOpened(false);
    try {
      const result = await onPrepare({ expected_revision: readiness.expected_revision,
        draft_item_id: readiness.draft_item_id, draft_revision: readiness.draft_revision,
        expected_head_sha: readiness.expected_head_sha, shapes_review_revision: shapeRevision.trim(),
        reviewed_cqs: readiness.questions.map(question => question.query_kind === "ASK" ?
          { question_id: question.question_id, reviewed_revision: answers[question.question_id].revision.trim(),
            ask: answers[question.question_id].answer === "true" } :
          { question_id: question.question_id, reviewed_revision: selectAnswers[question.question_id].revision.trim(),
            rows: selectAnswers[question.question_id].mode === "empty" ? [] : selectAnswers[question.question_id].rows }),
        reviewed_fixture_cqs: fixtures.flatMap(fixture => fixtureQuestionIds.map(questionId => {
          const question = readiness.questions.find(item => item.question_id === questionId)!;
          const key = JSON.stringify([fixture, questionId]);
          return question.query_kind === "ASK" ? { fixture_id: fixture, question_id: questionId,
            reviewed_revision: fixtureAsk[key].revision.trim(), ask: fixtureAsk[key].answer === "true" } :
            { fixture_id: fixture, question_id: questionId, reviewed_revision: fixtureSelect[key].revision.trim(),
              rows: fixtureSelect[key].mode === "empty" ? [] : fixtureSelect[key].rows };
        })) as ReviewedFixtureCQ[] });
      setPrepared({ identity, result });
    } catch (cause) { setError(cause instanceof Error ? cause.message : t("threads.actionFailed")); }
    finally { setBusy(false); }
  };
  const publish = async () => {
    if (!readiness?.draft_item_id || !readiness.draft_revision || !exactPreparation || !acknowledged ||
      !/^\d+\.\d+\.\d+$/.test(version)) return;
    if (operation.current?.identity !== identity || operation.current.version !== version)
      operation.current = { identity, version, id: `publish_${crypto.randomUUID().replace(/-/g, "")}` };
    setBusy(true); setError(null);
    try {
      const result = await onPublish({ expected_revision: readiness.expected_revision,
        draft_item_id: readiness.draft_item_id, draft_revision: readiness.draft_revision,
        expected_head_sha: exactPreparation.expected_head_sha,
        acknowledgement_sha256: exactPreparation.acknowledgement_sha256,
        operation_id: operation.current.id, version });
      setPublished(`${result.tag} · ${result.commit_sha}`);
      operation.current = null;
    } catch (cause) { setError(cause instanceof Error ? cause.message : t("threads.actionFailed"));
      setAcknowledged(false); setPrepared(null); }
    finally { setBusy(false); }
  };
  return <details className="threads-model-detail threads-publication" open={open}
    onToggle={event => setOpen(event.currentTarget.open)} aria-label={t("threads.publicationTitle")}>
    <summary>{t("threads.publicationTitle")}</summary>
    <p className="threads-hint">{t("threads.publicationNotice")}</p>
    <AppButton size="sm" onClick={() => void load()} disabled={busy}>{t("threads.publicationCheck")}</AppButton>
    {error && <p role="alert" className="threads-error">{error}</p>}
    {readiness && <>
      {readiness.blockers.length > 0 && <div className="threads-error"><h4>{t("threads.publicationBlockers")}</h4>
        <ul>{readiness.blockers.map(blocker => <li key={blocker}>{blocker}</li>)}</ul></div>}
      {unsupported && <p className="threads-notice">{t("threads.unsupportedQuery")}</p>}
      <details><summary>{t("threads.branchHead")}</summary><code>{readiness.expected_head_sha}</code></details>
      {readiness.questions.map(question => <section key={question.question_id} className="threads-review">
        <h4>{question.question}</h4><p className="threads-hint">{question.query_kind} · {question.question_id}</p>
        <details><summary>{t("threads.proposedQuery")}</summary><pre>{question.query}</pre></details>
        <ReviewedQuestionInput inputId={question.question_id} kind={question.query_kind}
          variables={question.variables ?? []} ask={answers[question.question_id] ?? { answer: "", revision: "" }}
          select={selectAnswers[question.question_id] ?? emptySelect(question.variables ?? [])}
          onAsk={value => { setAnswers(previous => ({ ...previous, [question.question_id]: value }));
            setAcknowledged(false); }}
          onSelect={value => { setSelectAnswers(previous => ({ ...previous, [question.question_id]: value }));
            setAcknowledged(false); }} />
      </section>)}
      {fixtures.length > 0 && <details className="threads-model-detail"><summary>{t("threads.acceptedFixtureReview", { count: fixtures.length })}</summary>
        <p className="threads-hint">{t("threads.fixtureReviewNotice")}</p>
        {fixtures.map(fixture => <section key={fixture} className="threads-review"><h4>{fixture}</h4>
          {fixtureQuestionIds.map(questionId => {
            const question = readiness.questions.find(item => item.question_id === questionId);
            if (!question) return null;
            const key = JSON.stringify([fixture, questionId]);
            return <div key={questionId}><h5>{question.question}</h5>
              <ReviewedQuestionInput inputId={`fixture-${fixture}-${questionId}`} kind={question.query_kind}
                variables={question.variables ?? []} ask={fixtureAsk[key] ?? { answer: "", revision: "" }}
                select={fixtureSelect[key] ?? emptySelect(question.variables ?? [])}
                onAsk={value => { setFixtureAsk(previous => ({ ...previous, [key]: value }));
                  setAcknowledged(false); }}
                onSelect={value => { setFixtureSelect(previous => ({ ...previous, [key]: value }));
                  setAcknowledged(false); }} />
            </div>;
          })}
        </section>)}
      </details>}
      {shapeReviewText.trim() ? <><details onToggle={event => { if (event.currentTarget.open) setShapeOpened(true); }}>
        <summary>{t("threads.proposedShapes")}</summary><pre>{shapeReviewText}</pre></details>
        <label><input type="checkbox" checked={Boolean(shapeRevision)} disabled={!shapeOpened} onChange={event => {
          setShapeRevision(event.target.checked ? `review_${crypto.randomUUID().replace(/-/g, "")}` : "");
          setAcknowledged(false);
        }} />{t("threads.confirmShapeReview")}</label></> :
        <p className="threads-notice">{t("threads.shapesMissing")}</p>}
      <AppButton onClick={() => void prepare()} disabled={busy || !readyToPrepare}>{t("threads.preparePublication")}</AppButton>
    </>}
    {exactPreparation && <div className="threads-review">
      <h4>{t("threads.publicationChecks")}</h4>
      <ul>{["syntax", "vocabulary", "shape_syntax", "shacl", "catalogue", "robot"].map(key => {
        const check = exactPreparation.report[key] as { status?: string; detail?: string } | undefined;
        return <li key={key}>{key}: {check?.status ?? "?"}{check?.detail ? ` · ${check.detail}` : ""}</li>;
      })}</ul>
      {Array.isArray(exactPreparation.report.cqs) && <details><summary>{t("threads.cqCheckResults")}</summary><ul>
        {(exactPreparation.report.cqs as Array<{ cq_id: string; execution: { status: string };
          comparison: { status: string } }>).map(check => <li key={check.cq_id}>
          {check.cq_id}: {check.execution.status} · {check.comparison.status}</li>)}
      </ul></details>}
      {Array.isArray(exactPreparation.report.regressions) && <details><summary>{t("threads.regressionResults")}</summary><ul>
        {(exactPreparation.report.regressions as Array<{ fixture_id: string; shacl: { status: string } }>).map(check =>
          <li key={check.fixture_id}>{check.fixture_id}: {check.shacl.status}</li>)}
      </ul></details>}
      <p>{t("threads.publicationFiles", { count: Object.keys(exactPreparation.source_and_output_hashes).length })}</p>
      <details onToggle={event => { if (event.currentTarget.open) setOwnedSourceOpened(true); }}>
        <summary>{t("threads.ownedSourceReview")}</summary>
        {Object.entries(exactPreparation.owned_source_review ?? {}).map(([path, content]) =>
          <details key={path}><summary>{path}</summary><pre>{content}</pre></details>)}
      </details>
      <details><summary>{t("threads.publicationHashes")}</summary><ul>
        {Object.entries(exactPreparation.source_and_output_hashes).map(([path, hash]) => <li key={path}>{path}: {hash}</li>)}
        <li>{t("threads.candidateHash")}: {exactPreparation.candidate_sha256}</li>
      </ul></details>
      <label><input type="checkbox" checked={acknowledged} disabled={!ownedSourceOpened}
        onChange={event => setAcknowledged(event.target.checked)} />
        {t("threads.acknowledgePublication")}</label>
      <label className={FORM_LABEL_CLASS} htmlFor="threads-publication-version">{t("threads.publicationVersion")}</label>
      <input id="threads-publication-version" className={FORM_CONTROL_CLASS} placeholder="1.0.0" value={version}
        onChange={event => { setVersion(event.target.value); setAcknowledged(false); }} />
      <AppButton variant="primary" onClick={() => void publish()} disabled={busy || !acknowledged ||
        !/^\d+\.\d+\.\d+$/.test(version)}>{t("threads.publish")}</AppButton>
    </div>}
    {published && <p role="status" className="threads-notice">{t("threads.published")}: {published}</p>}
  </details>;
}
