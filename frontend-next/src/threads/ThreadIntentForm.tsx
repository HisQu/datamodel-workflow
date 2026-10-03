import { useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, requireData } from "../api/client";
import AppButton from "../ui/AppButton";
import DocumentSelection from "../sources/DocumentSelection";
import { useAuth } from "../auth";
import type { components } from "../api/schema.generated";
import { recipeChoiceKey, sameRecipeSource } from "./recipeChoices";
import type { RecipeChoice, RecipeSource } from "./recipeChoices";

export default function ThreadIntentForm({ recipeId, recipeSource, recipes, branch, documentIds, corpusId, vocabulary, onCreated }: {
  recipeId?: string; recipeSource?: RecipeSource; recipes?: RecipeChoice[]; branch: string; documentIds: string[];
  corpusId?: string; vocabulary?: components["schemas"]["CorpusVocabulary"]; onCreated: (threadId: string) => void;
}) {
  const { account } = useAuth();
  const [selectedRecipe, setSelectedRecipe] = useState("");
  const [selectedDocuments, setSelectedDocuments] = useState(documentIds);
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
  const hasInstruction = choice?.prompt_set.steps.some(step => steps.data?.find(spec => spec.kind === step.kind)?.needs.includes("instruction")
    || Object.values(step.inputs ?? {}).some(binding => choice.prompt_set.external_inputs?.[binding.replace(/^external\./, "")] === "instruction"));
  const create = useMutation({
    mutationFn: async () => requireData(await api.POST("/api/threads", { body: {
      thread_id: threadId.current, recipe_id: chosenRecipe, recipe_source: chosenSource, intent: intent.trim(), branch, document_ids: selectedDocuments,
    } })),
    onSuccess: async thread => { setIntent(""); threadId.current = crypto.randomUUID(); await queries.invalidateQueries({ queryKey: ["threads"] }); onCreated(thread._id); },
  });
  return <section aria-label="New thread">
    <form onSubmit={event => { event.preventDefault(); if (chosenRecipe && chosenSource && !create.isPending) create.mutate(); }}>
      {!recipeId && <label>Pipeline<select value={selectedRecipe} disabled={create.isPending} onChange={event => { setSelectedRecipe(event.target.value); threadId.current = crypto.randomUUID(); }}>
        <option value="">Choose pipeline</option>{choices.map(item => <option key={recipeChoiceKey(item)} value={recipeChoiceKey(item)}>{item.name}{item.source.scope === "personal" ? ` · ${item.source.owner_id ?? "Personal"}` : ""}</option>)}
      </select></label>}
      <label>Intent<textarea className="app-input" value={intent} disabled={create.isPending} onChange={event => { setIntent(event.target.value); threadId.current = crypto.randomUUID(); }} /></label>
      <p>{hasInstruction ? "Optional request. This pipeline uses instruction context: describe the changes or questions you want it to address." : "Optional request or correction for the selected pipeline."}</p>
      {chosenSource && <details><summary>Selected recipe source</summary><p>{chosenSource.repository} · {chosenSource.path} · {chosenSource.commit_sha}</p></details>}
      <ul>{selectedDocuments.map(id => <li key={id}>{id} <AppButton disabled={create.isPending} size="xs" onClick={() => { setSelectedDocuments(current => current.filter(value => value !== id)); threadId.current = crypto.randomUUID(); }}>Remove {id}</AppButton></li>)}</ul>
      <p>Document versions are resolved and frozen when the run is previewed.</p>
      <AppButton disabled={create.isPending} onClick={() => setChoosingDocuments(current => !current)}>Choose documents</AppButton>
      <AppButton type="submit" disabled={!chosenRecipe || !chosenSource || create.isPending}>Create thread</AppButton>
      {(create.error || starters.error || steps.error) && <p role="alert">{(create.error ?? starters.error ?? steps.error)?.message}</p>}
      {documentError && <p role="alert">{documentError}</p>}
    </form>
    {choosingDocuments && <DocumentSelection corpusId={corpusId} vocabulary={vocabulary} onSelect={reference => {
      if (corpusId && reference.corpus_id !== corpusId) { setDocumentError(`Choose a document from the project corpus ${corpusId}.`); return; }
      setDocumentError(undefined); setSelectedDocuments(current => [...new Set([...current, reference.document_id])]); threadId.current = crypto.randomUUID();
    }} />}
  </section>;
}
