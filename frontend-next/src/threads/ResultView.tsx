import { internalLinkProps } from "../ui/internalLink";
import type { InternalLinkEvent } from "../ui/internalLink";
import type { components } from "../api/schema.generated";
import type { OntologyPin, Reference, StepResult } from "./threadTypes";
import { jsonObject } from "./threadTypes";
import ReferenceChip from "./ReferenceChip";
import AnnotationResult from "./AnnotationResult";
import { annotationDraft } from "./annotationPayload";
import type { SourceDocument } from "./annotationPayload";
import { useState } from "react";
import { useAuth } from "../auth";
import ModelReview from "../ontology/ModelReview";

export function CQProposalDetails({ questions, unresolved = [] }: {
  questions: components["schemas"]["ProposedQuestion"][];
  unresolved?: string[];
}) {
  return <><h4>Questions</h4><ol>{questions.map(question => <li key={question.id}>
    <strong>{question.question}</strong><p>{question.rationale}</p>
  </li>)}</ol>{unresolved.length > 0 && <><h4>Unresolved</h4><ul>{unresolved.map((issue, index) => <li key={index}>{issue}</li>)}</ul></>}</>;
}

export function CodeDetails({ title, value }: { title: string; value: string }) {
  return <details><summary>{title}</summary><pre>{value}</pre></details>;
}

export default function ResultView({ result, source, onOpenReference, onOpenOntology, labelClasses, snapshotClosure }: {
  result: StepResult; source?: SourceDocument; onOpenReference: (reference: Reference, event?: InternalLinkEvent) => void;
  onOpenOntology?: (pin: OntologyPin, event?: InternalLinkEvent) => void;
  labelClasses?: Readonly<Record<string, string>>; snapshotClosure?: string;
}) {
  const { account } = useAuth();
  const [showModelReview, setShowModelReview] = useState(false);
  const payload = result.payload;
  const kind = result.reference.kind;
  const questionResult = (kind === "cqs" || kind === "plan") && Array.isArray(payload.questions);
  const summary = typeof payload.summary === "string" ? payload.summary : null;
  const target = jsonObject(payload.target) && typeof payload.target.kind === "string" && typeof payload.target.sha256 === "string"
    ? payload.target as Reference : null;
  const decision = kind === "decision" && typeof payload.decision === "string" ? payload.decision : null;
  const annotations = kind === "annotations" ? annotationDraft(payload) : undefined;
  function classForLabel(label: string) {
    return labelClasses && Object.hasOwn(labelClasses, label) ? labelClasses[label] : undefined;
  }
  function openLabel(label: string, event?: InternalLinkEvent) {
    const iri = classForLabel(label);
    if (iri && snapshotClosure) {
      const pin: OntologyPin = { view: "ontology", term_iri: iri, release_sha256: snapshotClosure };
      if (event) onOpenOntology?.(pin, event); else onOpenOntology?.(pin);
    }
  }
  function annotationLabel(label: string) {
    return classForLabel(label) && snapshotClosure && onOpenOntology
      ? <button type="button" aria-label={`Open ontology class for ${label}`} {...internalLinkProps(openLabel, label)}>{label}</button>
      : <strong>{label}</strong>;
  }
  return <section className="thread-result" aria-label={`${kind} result`}>
    <h4>{kind === "accepted" ? "Accepted result" : decision === "accept" ? "Reviewed" : decision === "change" ? "Changes requested" : decision === "reject" ? "Rejected" : `${kind} draft`}</h4>
    {kind === "accepted" && typeof payload.actor_id === "string" && <p>Accepted by {payload.actor_id}</p>}
    {typeof payload.reason === "string" && <p>{payload.reason}</p>}
    {summary && <p>{summary}</p>}
    <p>{result.report.valid ? "Technical checks passed" : "Technical checks need attention"}</p>
    {result.report.issues?.map((issue, index) => <p key={index}>{issue.location}: {issue.message}</p>)}
    {questionResult && <CQProposalDetails questions={payload.questions as components["schemas"]["ProposedQuestion"][]} unresolved={Array.isArray(payload.unresolved) ? payload.unresolved as string[] : []} />}
    {kind === "annotations" && <><h4>Annotations</h4>{Object.entries(payload).map(([section, entities]) => Array.isArray(entities) && <ul key={section}>{entities.flatMap((value, group) => (Array.isArray(value) ? value : [value]).filter(jsonObject).map((entity, index) => <li key={`${group}-${index}`}>{annotationLabel(String(entity.type ?? ""))} {String(entity.value ?? "")} <small>{section}{section === "subentries" ? ` ${group + 1}` : ""}</small></li>))}</ul>)}</>}
    {annotations && source && <AnnotationResult draft={annotations} source={source} onSelectLabel={onOpenOntology && labelClasses && snapshotClosure ? openLabel : undefined} />}
    {kind === "model" && account && <details onToggle={event => setShowModelReview(event.currentTarget.open)}>
      <summary>Model review and frozen candidate</summary>
      {showModelReview && <ModelReview reference={result.reference} accountId={account.id} onOpenOntology={onOpenOntology} />}
    </details>}
    {["tbox", "abox", "shapes", "tbox_removals_nt", "shape_removals_nt"].map(field => typeof payload[field] === "string" && <CodeDetails key={field} title={field} value={payload[field] as string} />)}
    {target && <ReferenceChip reference={target} onOpen={onOpenReference} />}
    <ReferenceChip reference={result.reference} onOpen={onOpenReference} />
    <details><summary>Recorded result and check evidence</summary><pre>{JSON.stringify(result, null, 2)}</pre></details>
  </section>;
}
