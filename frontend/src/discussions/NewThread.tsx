import React, { useRef, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import useBackendClient from "../api/useBackendClient";
import AppButton from "../components/ui/AppButton";
import { recipeKey, requireData, requireOwner } from "./contracts";
import type { Schema, Thread } from "./contracts";
import { useActiveScope } from "./useActiveScope";

export default function NewThread({ ownerId, branch, documentId, recipes, onCreated, onCancel }: {
  ownerId: string; branch: string; documentId?: string; recipes: Schema["PromptStarter"][];
  onCreated: (thread: Thread) => void; onCancel: () => void;
}) {
  const client = useBackendClient();
  const queries = useQueryClient();
  const active = useActiveScope();
  const [choiceKey, setChoiceKey] = useState("");
  const [intent, setIntent] = useState("");
  const id = useRef(crypto.randomUUID());
  const choice = recipes.find(recipe => recipeKey(recipe) === choiceKey);
  const create = useMutation({
    mutationFn: async () => {
      if (!active.current || !choice) throw new Error("Choose a recipe.");
      const body: Schema["StartIntent"] = { thread_id: id.current, branch, recipe_id: choice.recipe_id,
        recipe_source: choice.source, intent: intent.trim(), document_ids: documentId ? [documentId] : [] };
      const created = requireOwner(requireData(await client.POST("/api/threads", { body })), ownerId);
      if (created._id !== body.thread_id || created.branch !== branch) throw new Error("The response does not match the new thread.");
      return created;
    },
    onSuccess: thread => {
      void queries.invalidateQueries({ queryKey: ["discussions", ownerId, "inbox"] });
      if (active.current) onCreated(thread);
    },
  });
  return <form className="discussion-form" aria-label="New thread" onSubmit={event => {
    event.preventDefault(); if (choice && !create.isPending) create.mutate();
  }}>
    <h2 className="app-section-title">New thread</h2>
    <label className="app-label">Recipe<select className="app-input app-select w-full" value={choiceKey}
      disabled={create.isPending} onChange={event => { setChoiceKey(event.target.value); id.current = crypto.randomUUID(); }}>
      <option value="">Choose recipe</option>{recipes.map(recipe => <option key={recipeKey(recipe)} value={recipeKey(recipe)}>
        {recipe.name}{recipe.source.scope === "personal" ? " · Personal" : ""} · {recipe.source.path}</option>)}
    </select></label>
    {choice && <details><summary>Recipe source</summary><p className="app-text-muted">{choice.source.repository} · {choice.source.path} · {choice.source.commit_sha}</p></details>}
    <label className="app-label">Intent<textarea className="app-input w-full" value={intent} rows={3} disabled={create.isPending}
      onChange={event => { setIntent(event.target.value); id.current = crypto.randomUUID(); }} /></label>
    {documentId && <p className="app-text-muted">Document: {documentId}</p>}
    <div className="discussion-actions"><AppButton type="submit" variant="primary" disabled={!choice || create.isPending}>Create thread</AppButton>
      <AppButton disabled={create.isPending} onClick={onCancel}>Cancel</AppButton></div>
    {create.error && <p role="alert">{create.error.message}</p>}
  </form>;
}
