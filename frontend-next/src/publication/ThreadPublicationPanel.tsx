import { useId, useLayoutEffect, useMemo, useRef, useState } from "react";
import { useUiTranslation } from "../i18n/useUiTranslation";
import type { PreparePublication, PublicationPreparation, PublicationReadiness, ReviewedCQ, ReviewedFixtureCQ, RecipeThread, ArtifactRef, PublishPublication, PublicationReceipt } from "./types";
import AppButton from "../ui/AppButton";
import { FORM_CONTROL_CLASS, FORM_LABEL_CLASS } from "../ui/formStyles";
import { type SelectDecision, validSelectDecision } from "./reviewDecisions";
import ReviewedQuestionInput from "./ReviewedQuestionInput";
import type { AskDecision } from "./reviewDecisions";

interface Props {
  thread: RecipeThread;
  modelReference: ArtifactRef;
  onPublished?: (receipt: PublicationReceipt, command: PublishPublication) => void;
  shapeReviewText: string;
  onReadiness: () => Promise<PublicationReadiness>;
  onPrepare: (request: PreparePublication) => Promise<PublicationPreparation>;
  onPublish: (request: PublishPublication) => Promise<PublicationReceipt>;
}

function emptySelect(variables: string[]): SelectDecision {
  return { mode: "unset", revision: "", variables, rows: [] };
}

type ReviewQuestion = PublicationReadiness["questions"][number];
type AskAnswers = Record<string, AskDecision>;
type SelectAnswers = Record<string, SelectDecision>;

function reviewedAnswerReady(question: ReviewQuestion, key: string, asks: AskAnswers, selects: SelectAnswers): boolean {
  if (question.query_kind === "ASK") return Boolean(asks[key]?.answer && asks[key]?.revision.trim());
  if (question.query_kind === "SELECT")
    return validSelectDecision(selects[key] ?? emptySelect(question.variables ?? []), question.variables ?? []);
  return false;
}

function reviewedAnswer(question: ReviewQuestion, key: string, asks: AskAnswers,
  selects: SelectAnswers): ReviewedCQ {
  if (question.query_kind === "ASK") return {
    question_id: question.question_id, reviewed_revision: asks[key].revision.trim(),
    ask: asks[key].answer === "true",
  };
  if (question.query_kind === "SELECT") return {
    question_id: question.question_id, reviewed_revision: selects[key].revision.trim(),
    rows: selects[key].mode === "empty" ? [] : selects[key].rows,
  };
  throw new Error("unsupported reviewed question");
}

import { publicationIdentity } from "./publicationIdentity";

export default function ThreadPublicationPanel({ thread, modelReference, shapeReviewText, onReadiness, onPrepare, onPublish, onPublished }: Props) {
  const { t } = useUiTranslation();
  const versionId = `${useId()}-publication-version`;
  const [open, setOpen] = useState(false);
  const [readiness, setReadiness] = useState<PublicationReadiness | null>(null);
  const [answers, setAnswers] = useState<Record<string, AskDecision>>({});
  const [selectAnswers, setSelectAnswers] = useState<Record<string, SelectDecision>>({});
  const [fixtureAsk, setFixtureAsk] = useState<Record<string, AskDecision>>({});
  const [fixtureSelect, setFixtureSelect] = useState<Record<string, SelectDecision>>({});
  const [currentAsk, setCurrentAsk] = useState<Record<string, AskDecision>>({});
  const [currentSelect, setCurrentSelect] = useState<Record<string, SelectDecision>>({});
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
  const viewIdentity = JSON.stringify([thread.owner_id, thread.thread_id, thread.revision, modelReference, shapeReviewText]);
  const currentView = useRef(viewIdentity);
  currentView.current = viewIdentity;
  const requestEpoch = useRef(0);
  const requestToken = () => ({ view: viewIdentity, epoch: requestEpoch.current });
  const isCurrent = (token: ReturnType<typeof requestToken>) =>
    currentView.current === token.view && requestEpoch.current === token.epoch;
  const identity = useMemo(() => readiness ? publicationIdentity(readiness, answers, selectAnswers,
    fixtureAsk, fixtureSelect, shapeRevision, currentAsk, currentSelect) : "",
    [readiness, answers, selectAnswers, fixtureAsk, fixtureSelect, shapeRevision, currentAsk, currentSelect]);
  const exactPreparation = prepared?.identity === identity ? prepared.result : null;
  const currentIdentity = useRef(identity);
  currentIdentity.current = identity;
  const currentVersion = useRef(version);
  currentVersion.current = version;
  useLayoutEffect(() => {
    requestEpoch.current += 1;
    setReadiness(null); setPrepared(null); setAcknowledged(false); setPublished(null);
    setBusy(false); setError(null); operation.current = null;
    setAnswers({}); setSelectAnswers({}); setCurrentAsk({}); setCurrentSelect({});
    setFixtureAsk({}); setFixtureSelect({}); setShapeRevision(""); setShapeOpened(false);
    setOwnedSourceOpened(false); setVersion("");
    return () => { requestEpoch.current += 1; };
  }, [viewIdentity]);
  const load = async () => {
    const token = requestToken();
    setBusy(true); setError(null); setPrepared(null); setAcknowledged(false); setOwnedSourceOpened(false);
    setAnswers({}); setSelectAnswers({}); setCurrentAsk({}); setCurrentSelect({});
    setFixtureAsk({}); setFixtureSelect({}); setShapeRevision(""); setShapeOpened(false);
    try {
      const current = await onReadiness();
      if (!isCurrent(token)) return;
      if (current.expected_revision !== thread.revision || current.draft_item_id !== modelReference.origin?.item_id ||
        modelReference.kind !== "model" || modelReference.sha256 !== modelReference.origin?.sha256 ||
        modelReference.origin?.thread_id !== thread.thread_id ||
        current.draft_revision !== modelReference.origin?.draft_revision)
        throw new Error(t("threads.publicationStale"));
      setReadiness(current);
    }
    catch (cause) { if (isCurrent(token)) setError(cause instanceof Error ? cause.message : t("threads.actionFailed")); }
    finally { if (isCurrent(token)) setBusy(false); }
  };
  const unsupported = [...(readiness?.questions ?? []), ...(readiness?.existing_questions ?? [])]
    .some(question => !["ASK", "SELECT"].includes(question.query_kind));
  const currentReady = (readiness?.existing_questions ?? []).every(question =>
    reviewedAnswerReady(question, question.question_id, currentAsk, currentSelect));
  const fixtureQuestionIds = readiness?.required_fixture_question_ids ?? [];
  const fixtures = readiness?.accepted_fixture_ids ?? [];
  const fixtureReady = fixtures.every(fixture => fixtureQuestionIds.every(questionId => {
    const question = readiness?.questions.find(item => item.question_id === questionId);
    const key = JSON.stringify([fixture, questionId]);
    return Boolean(question && reviewedAnswerReady(question, key, fixtureAsk, fixtureSelect));
  }));
  const readyToPrepare = Boolean(readiness && readiness.draft_item_id && readiness.draft_revision &&
    !readiness.blockers.length && !unsupported && currentReady && fixtureReady && shapeRevision.trim() && shapeReviewText.trim() && readiness.questions.length &&
    readiness.questions.every(question => reviewedAnswerReady(question, question.question_id, answers, selectAnswers)));
  const prepare = async () => {
    if (!readiness?.draft_item_id || !readiness.draft_revision || !readyToPrepare) return;
    const token = requestToken();
    setBusy(true); setError(null); setPrepared(null); setAcknowledged(false); setOwnedSourceOpened(false);
    try {
      const result = await onPrepare({ expected_revision: readiness.expected_revision,
        draft_item_id: readiness.draft_item_id, draft_revision: readiness.draft_revision,
        expected_head_sha: readiness.expected_head_sha, shapes_review_revision: shapeRevision.trim(),
        reviewed_cqs: readiness.questions.map(question =>
          reviewedAnswer(question, question.question_id, answers, selectAnswers)),
        current_sample_cqs: readiness.existing_questions.map(question =>
          reviewedAnswer(question, question.question_id, currentAsk, currentSelect)),
        reviewed_fixture_cqs: fixtures.flatMap(fixture => fixtureQuestionIds.map(questionId => {
          const question = readiness.questions.find(item => item.question_id === questionId)!;
          const key = JSON.stringify([fixture, questionId]);
          return { ...reviewedAnswer(question, key, fixtureAsk, fixtureSelect), fixture_id: fixture };
        })) as ReviewedFixtureCQ[] });
      if (isCurrent(token) && currentIdentity.current === identity) setPrepared({ identity, result });
    } catch (cause) { if (isCurrent(token)) setError(cause instanceof Error ? cause.message : t("threads.actionFailed")); }
    finally { if (isCurrent(token)) setBusy(false); }
  };
  const publish = async () => {
    if (!readiness?.draft_item_id || !readiness.draft_revision || !exactPreparation || !acknowledged ||
      exactPreparation.report.blocking || !/^\d+\.\d+\.\d+$/.test(version)) return;
    const token = requestToken();
    if (operation.current?.identity !== identity || operation.current.version !== version)
      operation.current = { identity, version, id: `publish_${crypto.randomUUID().replace(/-/g, "")}` };
    setBusy(true); setError(null);
    try {
      const command: PublishPublication = { expected_revision: readiness.expected_revision,
        draft_item_id: readiness.draft_item_id, draft_revision: readiness.draft_revision,
        expected_head_sha: exactPreparation.expected_head_sha,
        acknowledgement_sha256: exactPreparation.acknowledgement_sha256,
        operation_id: operation.current.id, version };
      const result = await onPublish(command);
      if (isCurrent(token) && currentIdentity.current === identity && currentVersion.current === version) {
        setPublished(`${result.tag} · ${result.commit_sha}`);
        operation.current = null;
        onPublished?.(result, command);
      }
    } catch (cause) { if (isCurrent(token) && currentIdentity.current === identity && currentVersion.current === version) {
      setError(cause instanceof Error ? cause.message : t("threads.actionFailed"));
      setAcknowledged(false); setPrepared(null);
    } }
    finally { if (isCurrent(token)) setBusy(false); }
  };
  return <details className="app-card space-y-3 p-4" open={open}
    onToggle={event => setOpen(event.currentTarget.open)} aria-label={t("threads.publicationTitle")}>
    <summary>{t("threads.publicationTitle")}</summary>
    <p className="app-text-muted text-sm">{t("threads.publicationNotice")}</p>
    <AppButton size="sm" onClick={() => void load()} disabled={busy}>{t("threads.publicationCheck")}</AppButton>
    {error && <p role="alert" className="app-error-text">{error}</p>}
    {readiness && <>
      {readiness.blockers.length > 0 && <div className="app-error-text"><h4>{t("threads.publicationBlockers")}</h4>
        <ul>{readiness.blockers.map(blocker => <li key={blocker}>{blocker}</li>)}</ul></div>}
      {unsupported && <p className="app-help-text">{t("threads.unsupportedQuery")}</p>}
      <details><summary>{t("threads.branchHead")}</summary><code>{readiness.expected_head_sha}</code></details>
      {readiness.questions.map(question => <section key={question.question_id} className="app-panel space-y-3 p-3">
        <h4>{question.question}</h4><p className="app-text-muted text-sm">{question.query_kind} · {question.question_id}</p>
        <details><summary>{t("threads.proposedQuery")}</summary><pre>{question.query}</pre></details>
        <ReviewedQuestionInput inputId={question.question_id} kind={question.query_kind}
          variables={question.variables ?? []} ask={answers[question.question_id] ?? { answer: "", revision: "" }}
          select={selectAnswers[question.question_id] ?? emptySelect(question.variables ?? [])}
          onAsk={value => { setAnswers(previous => ({ ...previous, [question.question_id]: value }));
            setAcknowledged(false); }}
          onSelect={value => { setSelectAnswers(previous => ({ ...previous, [question.question_id]: value }));
            setAcknowledged(false); }} />
      </section>)}
      {readiness.existing_questions.length > 0 && <details className="threads-model-detail">
        <summary>{t("threads.currentSampleReview", { count: readiness.existing_questions.length })}</summary>
        <p className="app-text-muted text-sm">{t("threads.currentSampleReviewNotice")}</p>
        {readiness.existing_questions.map(question => <section key={question.question_id} className="app-panel space-y-3 p-3">
          <h4>{question.question}</h4><p className="app-text-muted text-sm">{question.query_kind} · {question.question_id}</p>
          <details><summary>{t("threads.proposedQuery")}</summary><pre>{question.query}</pre></details>
          <ReviewedQuestionInput inputId={`current-${question.question_id}`} kind={question.query_kind}
            variables={question.variables ?? []}
            ask={currentAsk[question.question_id] ?? { answer: "", revision: "" }}
            select={currentSelect[question.question_id] ?? emptySelect(question.variables ?? [])}
            onAsk={value => { setCurrentAsk(previous => ({ ...previous, [question.question_id]: value }));
              setAcknowledged(false); }}
            onSelect={value => { setCurrentSelect(previous => ({ ...previous, [question.question_id]: value }));
              setAcknowledged(false); }} />
        </section>)}
      </details>}
      {fixtures.length > 0 && <details className="threads-model-detail"><summary>{t("threads.acceptedFixtureReview", { count: fixtures.length })}</summary>
        <p className="app-text-muted text-sm">{t("threads.fixtureReviewNotice")}</p>
        {fixtures.map(fixture => <section key={fixture} className="app-panel space-y-3 p-3"><h4>{fixture}</h4>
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
        <p className="app-help-text">{t("threads.shapesMissing")}</p>}
      <AppButton onClick={() => void prepare()} disabled={busy || !readyToPrepare}>{t("threads.preparePublication")}</AppButton>
    </>}
    {exactPreparation && <div className="app-panel space-y-3 p-3">
      <h4>{t("threads.publicationChecks")}</h4>
      <ul>{(["syntax", "vocabulary", "shape_syntax", "shacl", "catalogue", "robot"] as const).map(key => {
        const check = exactPreparation.report[key];
        return <li key={key}>{key}: {check?.status ?? "?"}{check?.detail ? ` · ${check.detail}` : ""}</li>;
      })}</ul>
      {Array.isArray(exactPreparation.report.cqs) && <details><summary>{t("threads.cqCheckResults")}</summary><ul>
        {exactPreparation.report.cqs.map(check => <li key={check.cq_id}>
          {check.cq_id}: {check.execution.status} · {check.comparison.status}</li>)}
      </ul></details>}
      {Array.isArray(exactPreparation.report.regressions) && <details><summary>{t("threads.regressionResults")}</summary><ul>
        {exactPreparation.report.regressions.map(check =>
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
      <label className={FORM_LABEL_CLASS} htmlFor={versionId}>{t("threads.publicationVersion")}</label>
      <input id={versionId} className={FORM_CONTROL_CLASS} placeholder="1.0.0" value={version}
        onChange={event => { setVersion(event.target.value); setAcknowledged(false); }} />
      <AppButton variant="primary" onClick={() => void publish()} disabled={busy || !acknowledged || exactPreparation.report.blocking ||
        !/^\d+\.\d+\.\d+$/.test(version)}>{t("threads.publish")}</AppButton>
    </div>}
    {published && <p role="status" className="app-help-text">{t("threads.published")}: {published}</p>}
  </details>;
}
