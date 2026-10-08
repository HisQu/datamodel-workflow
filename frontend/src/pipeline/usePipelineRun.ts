import { useEffect, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { requireData } from "../api/useBackendClient";
import type useBackendClient from "../api/useBackendClient";
import { sameReference, sourceKey, type Recipe, type Schema } from "./types";
import useCommandScope, { type Captured } from "./useCommandScope";

type Backend = ReturnType<typeof useBackendClient>;
type RunCommand = Pick<Schema["RunRecipe"], "thread_id" | "expected_revision" | "recipe_id" | "recipe" | "recipe_source" |
  "intent" | "document_ids" | "input_references" | "selection" | "context_reference" | "context_choice" | "automation">;
type PreviewReceipt = { prepared: Schema["RunPreview"]; request: Captured<RunCommand> };

export default function usePipelineRun(api: Backend, ownerId: string, branch: string,
  recipe: Recipe | undefined, requestedThreadId?: string, documentIds: string[] = [], resultSeed?: Schema["ArtifactRef"],
  modelAuthority?: Schema["ArtifactRef"], release?: Schema["ExtractionReleaseView"], needsModel = false) {
  const queries = useQueryClient();
  const [localThreadId, setLocalThreadId] = useState<string>();
  const threadId = localThreadId ?? requestedThreadId;
  const [runId, setRunId] = useState("");
  const [intent, setIntent] = useState<string>();
  const [documents, setDocuments] = useState<string>();
  const [references, setReferences] = useState<string>();
  const [selectionKey, setSelectionKey] = useState<string>();
  const [contextReference, setContextReference] = useState<Schema["ArtifactRef"]>();
  const [contextChoice, setContextChoice] = useState<Schema["WorkflowContextChoice"]>();
  const [automation, setAutomation] = useState<Schema["AutomationPolicy"]>();
  const [preview, setPreview] = useState<PreviewReceipt>();
  const [resultAlias, setResultAlias] = useState("");
  const threadKey = ["pipeline-run", ownerId, branch, threadId];
  const thread = useQuery({ queryKey: threadKey, enabled: !!threadId,
    queryFn: async ({ signal }) => requireData(await api.GET("/api/runs/{thread_id}", {
      params: { path: { thread_id: threadId! } }, signal })),
    refetchInterval: value => ["queued", "running"].includes(value.state.data?.status ?? "") ? 2500 : false });
  const hasRun = !!threadId && (!!runId || !!thread.data?.prepared);
  const nodes = useQuery({ queryKey: [...threadKey, "nodes", runId || "latest", thread.data?.revision], enabled: hasRun,
    queryFn: async ({ signal }) => requireData(await api.GET("/api/runs/{thread_id}/nodes", {
      params: { path: { thread_id: threadId! }, query: { run_id: runId || undefined } }, signal })) });
  const recording = useQuery({ queryKey: [...threadKey, "recording", nodes.data?.run_id, thread.data?.revision], enabled: hasRun && !!nodes.data,
    queryFn: async ({ signal }) => requireData(await api.GET("/api/runs/{thread_id}/recording", {
      params: { path: { thread_id: threadId! }, query: { run_id: nodes.data!.run_id } }, signal })) });
  const models = useQuery({ queryKey: ["pipeline-models", ownerId, branch],
    queryFn: async ({ signal }) => requireData(await api.GET("/api/models/catalog", {
      params: { query: { text_generation_only: true } }, signal })) });
  const effectiveIntent = intent ?? thread.data?.intent ?? "";
  const effectiveDocuments = documents ?? (documentIds.length ? documentIds : thread.data?.document_ids ?? []).join("\n");
  const effectiveReferences = references ?? "{}";
  const compatibleAliases = Object.entries(recipe?.external_inputs ?? {}).filter(([, kind]) => resultSeed && (kind === "*" || kind === resultSeed.kind))
    .map(([alias]) => `external.${alias}`);
  const seedBound = !resultSeed || compatibleAliases.includes(resultAlias);
  const effectiveContextReference = resultSeed ? resultSeed.origin ? resultSeed : undefined : contextReference;
  const authority = effectiveContextReference ? undefined : modelAuthority ?? release?.result_reference;
  const selectedModel = models.data?.models.find(value => value.selection && JSON.stringify(value.selection) === selectionKey);
  const sourceIds = Array.from(new Set(effectiveDocuments.split(/[\n,]/).map(value => value.trim()).filter(Boolean)));
  const signature = JSON.stringify([ownerId, branch, threadId, thread.data?.revision, recipe, effectiveIntent,
    effectiveDocuments, effectiveReferences, selectionKey, selectedModel?.is_available, selectedModel?.selection,
    effectiveContextReference, contextChoice, automation, resultSeed, resultAlias, authority, release, needsModel]);
  const scope = useCommandScope(signature);
  const creation = useRef<{ signature: string; id: string } | undefined>(undefined);
  const seed = useRef("");
  const seededRecording = recording.data;
  useEffect(() => {
    if (resultSeed || !seededRecording || seed.current === seededRecording.prepared.run_id) return;
    seed.current = seededRecording.prepared.run_id;
    setReferences(JSON.stringify(Object.fromEntries(Object.entries(seededRecording.prepared.bound_inputs ?? {})
      .map(([alias, value]) => [alias, value.reference])), null, 2));
    setSelectionKey(seededRecording.prepared.selection ? JSON.stringify(seededRecording.prepared.selection) : "");
    setContextReference(seededRecording.prepared.context_reference ?? undefined);
    setContextChoice(seededRecording.prepared.context_choice ?? undefined);
    setAutomation(seededRecording.prepared.automation);
  }, [seededRecording, resultSeed]);
  async function refresh() { await queries.invalidateQueries({ queryKey: ["pipeline-run", ownerId, branch, threadId] }); }
  const prepare = useMutation({ mutationFn: async (request: Captured<{ recipe: Recipe; intent: string; document_ids: string[];
    input_references: NonNullable<Schema["RunRecipe"]["input_references"]>; selection: Schema["CompletionSelection"] | null;
    context_reference?: Schema["ArtifactRef"]; context_choice?: Schema["WorkflowContextChoice"]; automation?: Schema["AutomationPolicy"] }>) => {
    if (!scope.current(request.ticket)) throw new Error("Inputs changed. Preview the current inputs.");
    const command = request.command;
    let selectedThread = thread.data;
    if (!selectedThread || selectedThread.recipe_id !== command.recipe.id) {
      if (creation.current?.signature !== request.ticket.signature) creation.current = { signature: request.ticket.signature,
        id: `thread_${crypto.randomUUID().replace(/-/g, "")}` };
      const created = requireData(await api.POST("/api/threads", { body: {
        thread_id: creation.current.id, branch, recipe_id: command.recipe.id, recipe_source: command.recipe.source,
        intent: command.intent, document_ids: command.document_ids, context_choice: command.context_choice,
      } }));
      if (!scope.current(request.ticket)) return undefined;
      selectedThread = requireData(await api.GET("/api/runs/{thread_id}", { params: { path: { thread_id: created._id } } }));
    }
    if (!scope.current(request.ticket)) return undefined;
    if (selectedThread.owner_id !== ownerId || selectedThread.branch !== branch) throw new Error("The thread belongs to a different account or branch.");
    const { recipe: selectedRecipe, ...settings } = command;
    const releaseBound = settings.input_references["external.model"]?.kind === "release";
    const runCommand: RunCommand = { thread_id: selectedThread.thread_id, expected_revision: selectedThread.revision,
      recipe_id: selectedRecipe.id, ...settings, ...(!releaseBound ? { recipe: selectedRecipe, recipe_source: selectedRecipe.source } : {}) };
    const prepared = requireData(await api.POST("/api/runs/preview", { body: runCommand }));
    if (prepared.recipe.id !== command.recipe.id || sourceKey(prepared.recipe.source, prepared.recipe.id) !== sourceKey(command.recipe.source, command.recipe.id)
      || prepared.scope.owner_id !== ownerId) throw new Error("Preview differs from the selected recipe or owner.");
    return { prepared, request: { ticket: request.ticket, command: runCommand } };
  }, onSuccess: (value, request) => { if (value && scope.current(request.ticket)) setPreview(value); } });
  const start = useMutation({ mutationFn: async (request: PreviewReceipt) => {
    if (!scope.current(request.request.ticket)) throw new Error("Inputs changed. Preview again before starting.");
    return requireData(await api.POST("/api/runs", { body: { ...request.request.command,
      expected_prepared_sha256: request.prepared.input_sha256 } }));
  }, onSuccess: (value, request) => {
    queries.setQueryData(["pipeline-run", ownerId, branch, value.thread_id], value);
    void queries.invalidateQueries({ queryKey: ["threads"] });
    if (!scope.current(request.request.ticket)) return;
    scope.invalidate(); setPreview(undefined); setLocalThreadId(value.thread_id); setRunId("");
    void queries.invalidateQueries({ queryKey: ["pipeline-run", ownerId, branch, value.thread_id] });
  }, onError: () => { void refresh(); } });
  const activePreview = preview && scope.current(preview.request.ticket) ? preview : undefined;
  const [inputError, setInputError] = useState<string>();
  function previewInputs() {
    if (!recipe) return;
    try {
      const inputReferences: NonNullable<Schema["RunRecipe"]["input_references"]> = JSON.parse(effectiveReferences);
      if (!inputReferences || typeof inputReferences !== "object" || Array.isArray(inputReferences)) throw new Error("Enter saved-result references as an object.");
      if (!seedBound) throw new Error("Choose a compatible saved-result input.");
      if (resultSeed) inputReferences[resultAlias] = resultSeed;
      if (authority && Object.hasOwn(recipe.external_inputs ?? {}, "model") && (!inputReferences["external.model"] || !sameReference(inputReferences["external.model"], authority)))
        throw new Error("Bind the selected exact model authority.");
      if (authority?.kind === "candidate" && sourceIds.length !== 1) throw new Error("A candidate pilot requires one primary document.");
      if (selectionKey && (!selectedModel?.is_available || !selectedModel.selection)) throw new Error("Choose an available model connection.");
      if (needsModel && !selectedModel?.selection) throw new Error("Choose an available model connection.");
      setInputError(undefined);
      prepare.mutate(scope.capture({ recipe, intent: effectiveIntent, document_ids: effectiveContextReference ? [] : sourceIds,
        input_references: inputReferences, selection: selectedModel?.selection ?? null,
        context_reference: effectiveContextReference, context_choice: effectiveContextReference ? undefined : contextChoice, automation }));
    } catch (error) { setInputError(error instanceof Error ? error.message : "Check run inputs."); }
  }
  return { threadId, thread, nodes, recording, models, runId, setRunId, intent: effectiveIntent, setIntent,
    documents: effectiveDocuments, setDocuments, references: effectiveReferences, setReferences,
    selectionKey: selectionKey ?? "", setSelectionKey, contextReference: effectiveContextReference, automation, setAutomation,
    resultSeed, resultAlias, setResultAlias, compatibleAliases, seedBound, authority, release, recipe, sourceIds,
    selectedModel, contextChoice, signature, needsModel,
    bindAuthority: () => {
      try {
        const values = JSON.parse(effectiveReferences);
        if (!values || typeof values !== "object" || Array.isArray(values)) throw new Error("Enter saved-result references as an object.");
        if (authority) { setReferences(JSON.stringify({ ...values, "external.model": authority }, null, 2)); setInputError(undefined); }
      } catch (error) { setInputError(error instanceof Error ? error.message : "Check saved-result references."); }
    },
    preview: activePreview, previewInputs, start: () => activePreview && start.mutate(activePreview),
    busy: prepare.isPending || start.isPending, started: start.isSuccess && !!thread.data?.prepared,
    error: inputError ?? (prepare.error && prepare.variables && scope.current(prepare.variables.ticket) ? prepare.error.message : undefined)
      ?? (start.error && start.variables && scope.current(start.variables.request.ticket) ? start.error.message : undefined), refresh,
  };
}
