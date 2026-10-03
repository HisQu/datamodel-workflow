import { useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, requireData } from "../api/client";
import AppButton from "../ui/AppButton";
import DocumentSelection from "../sources/DocumentSelection";
import { useAuth } from "../auth";

export default function ThreadIntentForm({ recipeId, branch, documentIds, onCreated }: {
  recipeId?: string; branch: string; documentIds: string[]; onCreated: (threadId: string) => void;
}) {
  const { account } = useAuth();
  const [selectedRecipe, setSelectedRecipe] = useState("");
  const [selectedDocuments, setSelectedDocuments] = useState(documentIds);
  const [choosingDocuments, setChoosingDocuments] = useState(false);
  const [intent, setIntent] = useState("");
  const threadId = useRef(crypto.randomUUID());
  const queries = useQueryClient();
  const starters = useQuery({ queryKey: ["pipeline-starters", account?.id, branch], enabled: !recipeId && Boolean(account),
    queryFn: async ({ signal }) => requireData(await api.GET("/api/pipelines/starters", { signal })) });
  const chosenRecipe = recipeId ?? selectedRecipe;
  const create = useMutation({
    mutationFn: async () => requireData(await api.POST("/api/threads", { body: {
      thread_id: threadId.current, recipe_id: chosenRecipe, intent: intent.trim(), branch, document_ids: selectedDocuments,
    } })),
    onSuccess: async thread => { setIntent(""); threadId.current = crypto.randomUUID(); await queries.invalidateQueries({ queryKey: ["threads"] }); onCreated(thread._id); },
  });
  return <section aria-label="New thread">
    <form onSubmit={event => { event.preventDefault(); if (intent.trim() && chosenRecipe && !create.isPending) create.mutate(); }}>
      {!recipeId && <label>Pipeline<select value={selectedRecipe} disabled={create.isPending} onChange={event => { setSelectedRecipe(event.target.value); threadId.current = crypto.randomUUID(); }}>
        <option value="">Choose pipeline</option>{starters.data?.items.map(item => <option key={item.recipe_id} value={item.recipe_id}>{item.name}</option>)}
      </select></label>}
      <label>Intent<textarea className="app-input" value={intent} disabled={create.isPending} onChange={event => { setIntent(event.target.value); threadId.current = crypto.randomUUID(); }} /></label>
      <ul>{selectedDocuments.map(id => <li key={id}>{id} <AppButton disabled={create.isPending} size="xs" onClick={() => { setSelectedDocuments(current => current.filter(value => value !== id)); threadId.current = crypto.randomUUID(); }}>Remove {id}</AppButton></li>)}</ul>
      <p>Document versions are resolved and frozen when the run is previewed.</p>
      <AppButton disabled={create.isPending} onClick={() => setChoosingDocuments(current => !current)}>Choose documents</AppButton>
      <AppButton type="submit" disabled={!intent.trim() || !chosenRecipe || create.isPending}>Create thread</AppButton>
      {(create.error || starters.error) && <p role="alert">{(create.error ?? starters.error)?.message}</p>}
    </form>
    {choosingDocuments && <DocumentSelection onSelect={reference => { setSelectedDocuments(current => [...new Set([...current, reference.document_id])]); threadId.current = crypto.randomUUID(); }} />}
  </section>;
}
