import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { requireData } from "../api/useBackendClient";
import type useBackendClient from "../api/useBackendClient";
import { recipeContent, type Recipe, type RecipeGraph } from "./graph";
import { sourceKey, sourceQuery, type Schema } from "./types";
import useCommandScope, { type Captured } from "./useCommandScope";

type Backend = ReturnType<typeof useBackendClient>;
type Choice = { id: string; source: Schema["PromptSource"] };

export default function useRecipeDesign(api: Backend, ownerId: string, branch: string, resultSeed?: Schema["ArtifactRef"]) {
  const queries = useQueryClient();
  const [choice, setChoice] = useState<Choice>();
  const [draft, setDraft] = useState<Recipe>();
  const [validated, setValidated] = useState<RecipeGraph>();
  const [blob, setBlob] = useState<string>();
  const [copyId, setCopyId] = useState("");
  const [layoutDraft, setLayoutDraft] = useState<Schema["RecipeLayout"]>();
  const starters = useQuery({ queryKey: ["pipeline-starters", ownerId, branch],
    queryFn: async ({ signal }) => requireData(await api.GET("/api/pipelines/starters", { signal })) });
  const availableStarters = starters.data?.items.filter(value => !resultSeed || Object.values(value.prompt_set.external_inputs ?? {})
    .some(kind => kind === "*" || kind === resultSeed.kind)) ?? [];
  const first = availableStarters[0];
  const selected = choice ?? (first ? { id: first.recipe_id, source: first.source } : undefined);
  const identity = selected ? sourceKey(selected.source, selected.id) : "";
  const graphKey = ["recipe-graph", ownerId, branch, identity];
  const graphQuery = useQuery({ queryKey: graphKey, enabled: !!selected,
    queryFn: async ({ signal }) => requireData(await api.GET("/api/recipes/{recipe_id}/graph", {
      params: { path: { recipe_id: selected!.id }, query: sourceQuery(selected!.source) }, signal })) });
  const layoutKey = ["recipe-layout", ownerId, branch, identity];
  const layoutQuery = useQuery({ queryKey: layoutKey, enabled: !!selected,
    queryFn: async ({ signal }) => requireData(await api.GET("/api/recipes/{recipe_id}/layout", {
      params: { path: { recipe_id: selected!.id }, query: sourceQuery(selected!.source) }, signal })) });
  const steps = useQuery({ queryKey: ["pipeline-steps", ownerId, branch],
    queryFn: async ({ signal }) => requireData(await api.GET("/api/steps", { signal })) });
  const graph = validated ?? graphQuery.data;
  const recipe = draft ?? graph?.recipe;
  const dirty = !!recipe && !!graph && recipeContent(recipe) !== recipeContent(graph.recipe);
  const unsaved = !!graph && graph.semantic_sha256 !== graphQuery.data?.semantic_sha256;
  const layout = layoutDraft ?? layoutQuery.data?.layout ?? { positions: {} };
  const scope = useCommandScope(JSON.stringify([ownerId, branch, identity, recipe, copyId, blob]));
  function choose(source: Schema["PromptSource"], id: string) {
    scope.invalidate(); setChoice({ source, id }); setDraft(undefined); setValidated(undefined);
    setBlob(undefined); setCopyId(""); setLayoutDraft(undefined);
  }
  function change(value: Recipe) { scope.invalidate(); setDraft(value); }
  const validate = useMutation({ mutationFn: async (request: Captured<Recipe>) => {
    if (!scope.current(request.ticket)) throw new Error("Recipe changed. Validate the current recipe.");
    return requireData(await api.POST("/api/recipes/{recipe_id}/validate", {
      params: { path: { recipe_id: request.command.id } },
      body: { content: recipeContent(request.command), ...sourceQuery(request.command.source) },
    }));
  }, onSuccess: (value, request) => {
    if (scope.current(request.ticket)) { setValidated(value); setDraft(value.recipe); }
  } });
  const canUpdate = recipe?.source.scope === "personal" && recipe.source.owner_id === ownerId && !!blob;
  const targetId = canUpdate ? recipe?.id ?? "" : copyId.trim();
  const save = useMutation({ mutationFn: async (request: Captured<{ recipe: Recipe; target: string; blob: string | null }>) => {
    if (!scope.current(request.ticket)) throw new Error("Recipe changed. Save the current recipe.");
    const value = request.command;
    return requireData(await api.PUT("/api/pipelines/personal/{set_id}", {
      params: { path: { set_id: value.target }, query: { repository: value.recipe.source.repository } },
      body: { content: recipeContent({ ...value.recipe, id: value.target }), expected_blob_sha: value.blob },
    }));
  }, onSuccess: (value, request) => {
    void queries.invalidateQueries({ queryKey: ["pipeline-starters", ownerId, branch] });
    if (!scope.current(request.ticket)) return;
    choose(value.source, value.set_id); setBlob(value.blob_sha);
  } });
  const saveLayout = useMutation({ mutationFn: async (request: Captured<{ choice: Choice; layout: Schema["RecipeLayout"]; revision: number; hash: string }>) => {
    if (!scope.current(request.ticket)) throw new Error("Recipe changed. Save the current layout.");
    const value = request.command;
    return requireData(await api.PUT("/api/recipes/{recipe_id}/layout", {
      params: { path: { recipe_id: value.choice.id }, query: sourceQuery(value.choice.source) },
      body: { layout: value.layout, expected_revision: value.revision, semantic_sha256: value.hash },
    }));
  }, onSuccess: (value, request) => {
    if (!scope.current(request.ticket)) return;
    queries.setQueryData(layoutKey, value);
    setLayoutDraft(current => JSON.stringify(current) === JSON.stringify(request.command.layout) ? undefined : current);
  } });
  const activeMutations = [validate, save, saveLayout];
  const busy = activeMutations.some(value => value.isPending && value.variables && scope.current(value.variables.ticket));
  const error = activeMutations.find(value => value.error && value.variables && scope.current(value.variables.ticket))?.error;
  return { starters, availableStarters, steps, selected, graphQuery, layoutQuery, recipe, graph, dirty, unsaved, layout,
    layoutDraft, setLayoutDraft, choose, change, copyId, setCopyId, canUpdate, targetId, busy,
    error, savedRecipe: !dirty && !unsaved ? graphQuery.data?.recipe : undefined,
    validate: () => recipe && validate.mutate(scope.capture(recipe)),
    save: () => recipe && !dirty && /^[a-z][a-z0-9_-]*$/.test(targetId) && save.mutate(scope.capture({ recipe, target: targetId, blob: canUpdate ? blob! : null })),
    saveLayout: () => selected && graphQuery.data && saveLayout.mutate(scope.capture({ choice: selected,
      layout, revision: layoutQuery.data?.revision ?? 0, hash: graphQuery.data.semantic_sha256 })),
  };
}
