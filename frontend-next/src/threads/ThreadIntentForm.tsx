import { useRef, useState } from "react";
import { useMutation, useQueries, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, requireData } from "../api/client";
import AppButton from "../ui/AppButton";
import DocumentSelection from "../sources/DocumentSelection";
import { useAuth } from "../auth";
import type { components } from "../api/schema.generated";
import { recipeChoiceKey, sameRecipeSource } from "./recipeChoices";
import type { RecipeChoice, RecipeSource } from "./recipeChoices";
import { documentQuery } from "../documents/useDocument";
import type { DocumentIdentity } from "../sources/references";

export default function ThreadIntentForm({ recipeId, recipeSource, recipes, branch, documentIds, corpusId, vocabulary, onCreated }: {
  recipeId?: string; recipeSource?: RecipeSource; recipes?: RecipeChoice[]; branch: string; documentIds: string[];
  corpusId?: string; vocabulary?: components["schemas"]["CorpusVocabulary"]; onCreated: (threadId: string) => void;
}) {
  const { account } = useAuth();
  const [selectedRecipe, setSelectedRecipe] = useState("");
  const [selectedDocuments, setSelectedDocuments] = useState(documentIds);
  const [primaryDocument, setPrimaryDocument] = useState(documentIds.length === 1 ? documentIds[0] : "");
  const [identities, setIdentities] = useState<Record<string, DocumentIdentity>>({});
  const [choosingDocuments, setChoosingDocuments] = useState(false);
  const [documentError, setDocumentError] = useState<string>();
  const [intent, setIntent] = useState("");
  const threadId = useRef(crypto.randomUUID());
  const queries = useQueryClient();
  const starters = useQuery({ queryKey: ["pipeline-starters", account?.id, branch], enabled: !recipes && Boolean(account),
    queryFn: async ({ signal }) => requireData(await api.GET("/api/pipelines/starters", { signal })) });
  const choices = recipes ?? starters.data?.items ?? [];
  const steps = useQuery({ queryKey: ["step-catalogue", account?.id], enabled: Boolean(account),
    queryFn: async ({ signal }) => requireData(await api.GET("/api/steps", { signal })) });
  const choice = choices.find(choice => recipeId ? choice.recipe_id === recipeId && (!recipeSource || sameRecipeSource(choice.source, recipeSource)) : recipeChoiceKey(choice) === selectedRecipe);
  const chosenRecipe = recipeId ?? choice?.recipe_id;
  const chosenSource = recipeSource ?? choice?.source;
  const supportingIds = selectedDocuments.filter(id => id !== primaryDocument);
  const supporting = useQueries({ queries: supportingIds.map(id => ({
    ...documentQuery(identities[id] ?? { corpus_id: corpusId ?? "", document_id: id }, branch),
    enabled: Boolean(primaryDocument && (identities[id]?.corpus_id || corpusId)),
  })) });
  const rolesReady = (selectedDocuments.length === 0 || Boolean(primaryDocument)) && supporting.every(item => Boolean(item.data));
  const materials = Object.fromEntries(supporting.flatMap((item, index) => item.data ? [[`supporting_${index + 1}`, item.data.source.revision.document]] : []));
  const hasInstruction = choice?.prompt_set.steps.some(step => steps.data?.find(spec => spec.kind === step.kind)?.needs.includes("instruction")
    || Object.values(step.inputs ?? {}).some(binding => choice.prompt_set.external_inputs?.[binding.replace(/^external\./, "")] === "instruction"));
  const create = useMutation({
    mutationFn: async () => requireData(await api.POST("/api/threads", { body: {
      thread_id: threadId.current, recipe_id: chosenRecipe, recipe_source: chosenSource, intent: intent.trim(), branch,
      document_ids: primaryDocument ? [primaryDocument] : [],
      ...(supportingIds.length ? { context_choice: { materials } } : {}),
    } })),
    onSuccess: async thread => { setIntent(""); threadId.current = crypto.randomUUID(); await queries.invalidateQueries({ queryKey: ["threads"] }); onCreated(thread._id); },
  });
  return <section aria-label="New thread">
    <form onSubmit={event => { event.preventDefault(); if (chosenRecipe && chosenSource && rolesReady && !create.isPending) create.mutate(); }}>
      {!recipeId && <label>Pipeline<select value={selectedRecipe} disabled={create.isPending} onChange={event => { setSelectedRecipe(event.target.value); threadId.current = crypto.randomUUID(); }}>
        <option value="">Choose pipeline</option>{choices.map(item => <option key={recipeChoiceKey(item)} value={recipeChoiceKey(item)}>{item.name}{item.source.scope === "personal" ? ` · ${item.source.owner_id ?? "Personal"}` : ""}</option>)}
      </select></label>}
      <label>Intent<textarea className="app-input" value={intent} disabled={create.isPending} onChange={event => { setIntent(event.target.value); threadId.current = crypto.randomUUID(); }} /></label>
      <p>{hasInstruction ? "Optional request. This pipeline uses instruction context: describe the changes or questions you want it to address." : "Optional request or correction for the selected pipeline."}</p>
      {chosenSource && <details><summary>Selected recipe source</summary><p>{chosenSource.repository} · {chosenSource.path} · {chosenSource.commit_sha}</p></details>}
      {selectedDocuments.length > 0 && <label>Primary document<select value={primaryDocument} disabled={create.isPending} onChange={event => { setPrimaryDocument(event.target.value); threadId.current = crypto.randomUUID(); }}><option value="">Choose one primary source</option>{selectedDocuments.map(id => <option key={id} value={id}>{id}</option>)}</select></label>}
      <ul>{selectedDocuments.map(id => <li key={id}>{id} — {id === primaryDocument ? "Primary" : "Supporting reference"} <AppButton disabled={create.isPending} size="xs" onClick={() => { setSelectedDocuments(current => current.filter(value => value !== id)); if (primaryDocument === id) setPrimaryDocument(""); threadId.current = crypto.randomUUID(); }}>Remove {id}</AppButton></li>)}</ul>
      <p>Choose one primary document. Other selected documents provide supporting context. Supporting revisions are verified before creation; the primary revision is frozen by the server.</p>
      {supportingIds.length > 0 && !rolesReady && primaryDocument && <p role="status">Verifying supporting document revisions…</p>}
      {supporting.map((item, index) => item.error && <p role="alert" key={supportingIds[index]}>{item.error.message}</p>)}
      <AppButton disabled={create.isPending} onClick={() => setChoosingDocuments(current => !current)}>Choose documents</AppButton>
      <AppButton type="submit" disabled={!chosenRecipe || !chosenSource || !rolesReady || create.isPending}>Create thread</AppButton>
      {(create.error || starters.error || steps.error) && <p role="alert">{(create.error ?? starters.error ?? steps.error)?.message}</p>}
      {documentError && <p role="alert">{documentError}</p>}
    </form>
    {choosingDocuments && <DocumentSelection corpusId={corpusId} vocabulary={vocabulary} onSelect={reference => {
      if (corpusId && reference.corpus_id !== corpusId) { setDocumentError(`Choose a document from the project corpus ${corpusId}.`); return; }
      setDocumentError(undefined); setIdentities(current => ({ ...current, [reference.document_id]: reference }));
      if (!selectedDocuments.length) setPrimaryDocument(reference.document_id);
      setSelectedDocuments(current => [...new Set([...current, reference.document_id])]); threadId.current = crypto.randomUUID();
    }} />}
  </section>;
}
