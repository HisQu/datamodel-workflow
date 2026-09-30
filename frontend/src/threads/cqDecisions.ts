import { CQCatalogueMenu, CQCatalogueQuestion, CQDecisionAction, CQDecisionBody, CQDecisionLink, CQDecisionSource, CQProposal,
  CQResolvedSource, CQSourceSelection, Thread, ThreadItem } from "./types";

export interface CQSourceChoice {
  key: string;
  createdAt?: string | null;
  source: CQDecisionSource;
  proposal: CQProposal;
  intentText?: string;
  catalogueEvidence?: { source: CQCatalogueMenu["modules"][number]["source"];
    question: CQCatalogueQuestion };
  otherThread?: { title: string };
}

export interface ReadCQDecision {
  body: CQDecisionBody;
  selections: CQSourceSelection[];
  sources: CQResolvedSource[];
  links: Array<Required<CQDecisionLink>>;
  action: CQDecisionAction;
  reason: string;
}

export function cqSourceKey(source: CQDecisionSource): string {
  return source.kind === "catalogue" ?
    `catalogue:${source.closure_sha256}:${source.module_id}:${source.cq_id}` :
    source.kind === "saved_artifact" ?
    JSON.stringify(["saved_artifact", source.selector.thread_id, source.selector.item_id,
      source.selector.stage_id, source.selector.sha256]) :
    source.kind === "thread_decision" ?
    JSON.stringify(["thread_decision", source.thread_id, source.item_id]) :
    source.kind === "draft" ?
    `draft:${source.item_id}:${source.revision}:${source.stage_id}` :
    `${source.kind}:${source.item_id}`;
}

export function cqThreadDecisionChoice(thread: Thread, item: ThreadItem): CQSourceChoice | null {
  if (thread.task !== "datamodel" || item.type !== "cq_decision") return null;
  const decision = readCQDecision(item.body);
  if (!decision?.body.result.questions.length) return null;
  const source: CQDecisionSource = { kind: "thread_decision", thread_id: thread._id, item_id: item.item_id };
  return { key: cqSourceKey(source), source, createdAt: item.created_at,
    proposal: decision.body.result,
    otherThread: { title: thread.intent_preview || thread.message_preview || "" } };
}

/** Historical singular decisions are projected as one-source decisions without rewriting them. */
export function readCQDecision(value: unknown): ReadCQDecision | null {
  const body = value as CQDecisionBody | null;
  if (!body?.request || !Array.isArray(body.result?.questions) || !Array.isArray(body.result?.unresolved))
    return null;
  const request = body.request;
  const selections = "source_selections" in request ? request.source_selections :
    [{ source: request.source, source_question_ids: request.source_question_ids }];
  const sources = body.sources ?? (body.source ? [body.source] : []);
  if (!Array.isArray(selections) || !Array.isArray(sources) || selections.length !== sources.length ||
      !selections.length || !Array.isArray(body.links)) return null;
  return { body, selections, sources, action: request.action, reason: request.reason,
    links: body.links.map(link => ({ ...link, source_selection_index: link.source_selection_index ?? 0 })) };
}

export function cqSourceChoices(items: readonly ThreadItem[], threadId: string,
  catalogue?: CQCatalogueMenu | null): CQSourceChoice[] {
  const threadChoices = [...items].sort((a, b) => b.sequence - a.sequence).flatMap<CQSourceChoice>(item => {
    if (item.type === "user_message" && item.item_id === `${threadId}:initial` && item.body.text?.trim()) {
      const source: CQDecisionSource = { kind: "intent", item_id: item.item_id };
      return [{ key: cqSourceKey(source), createdAt: item.created_at, source,
        proposal: { questions: [], unresolved: [] }, intentText: item.body.text }];
    }
    const decision = item.type === "cq_decision" ? readCQDecision(item.body) : null;
    if (decision?.body.result.questions.length) {
      const source: CQDecisionSource = { kind: "decision", item_id: item.item_id };
      return [{ key: cqSourceKey(source), createdAt: item.created_at, source,
        proposal: decision.body.result }];
    }
    const content = item.body.content;
    if (item.type !== "draft" || !content || !("stages" in content)) return [];
    const revision = Number(item.body.revision);
    if (!Number.isInteger(revision)) return [];
    return (content.stages ?? []).filter(stage =>
      (stage.proposal_kind === "cq" || stage.proposal_kind === "plan") &&
      stage.report?.valid === true && Boolean(stage.proposal?.questions?.length))
      .map(stage => {
        const source: CQDecisionSource = { kind: "draft", item_id: item.item_id,
          revision, stage_id: stage.stage_id };
        return { key: cqSourceKey(source), createdAt: item.created_at, source,
          proposal: { questions: stage.proposal!.questions!, unresolved: stage.proposal?.unresolved ?? [] } };
      });
  });
  const catalogueChoices = catalogue?.modules.flatMap(module => module.questions.map(question => ({
    key: cqSourceKey(question.source), createdAt: "", source: question.source,
    proposal: { questions: [question.proposal], unresolved: [] },
    catalogueEvidence: { source: module.source, question: question.catalogue_question },
  }))) ?? [];
  return [...threadChoices, ...catalogueChoices];
}
