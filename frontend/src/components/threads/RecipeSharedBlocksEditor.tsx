import React, { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { ApiClient } from "../../api/client";
import { recipeApi, recipeTemplateUsesMarker, RecipeDocument, RecipeSet, RecipeTask } from "../../threads/recipes";
import AppButton from "../ui/AppButton";
import { FORM_CONTROL_CLASS, FORM_LABEL_CLASS } from "../ui/formStyles";

interface Props {
  api: ApiClient; task: RecipeTask; ownerId: string | null; recipe: RecipeSet; busy: boolean;
  catalogue: Array<{ set_id: string; commit_sha: string }>;
  onChange: (recipe: RecipeSet) => void;
}

/** Reuse the personal recipe catalogue and pin an inline block's exact Git revision. */
export default function RecipeSharedBlocksEditor({ api, task, ownerId, recipe, busy, catalogue, onChange }: Props) {
  const { t } = useTranslation();
  const [sourceId, setSourceId] = useState("");
  const [document, setDocument] = useState<RecipeDocument | null>(null);
  const [blockId, setBlockId] = useState("");
  const [alias, setAlias] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(false);
  const serial = useRef(0);
  const currentRecipe = useRef(recipe);
  currentRecipe.current = recipe;
  useEffect(() => {
    serial.current += 1; setDocument(null); setSourceId(""); setBlockId(""); setAlias("");
    return () => { serial.current += 1; };
  }, [ownerId, task]);
  const chooseRecipe = async (id: string) => {
    const request = ++serial.current;
    setSourceId(id); setDocument(null); setBlockId(""); setAlias(""); setError(false);
    const entry = catalogue.find(item => item.set_id === id);
    if (!ownerId || !entry) return;
    setLoading(true);
    try {
      const selected = await recipeApi(api).personal(task, ownerId, id, entry.commit_sha);
      if (request === serial.current) setDocument(selected);
    } catch { if (request === serial.current) setError(true); }
    finally { if (request === serial.current) setLoading(false); }
  };
  const pin = async () => {
    const text = document?.prompt_set.blocks?.[blockId];
    const source = document?.source;
    if (!text || !source?.repository || !source.path || !source.scope || !/^[0-9a-f]{40}$/.test(source.commit_sha)) return;
    const request = ++serial.current;
    setLoading(true); setError(false);
    try {
      const bytes = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
      const sha256 = Array.from(new Uint8Array(bytes), byte => byte.toString(16).padStart(2, "0")).join("");
      if (request !== serial.current) return;
      const latest = currentRecipe.current;
      if (latest.blocks?.[alias] || latest.block_sources?.[alias]) return;
      onChange({ ...latest, block_sources: { ...latest.block_sources, [alias]: { block_id: blockId, sha256,
        source: { repository: source.repository, path: source.path, commit_sha: source.commit_sha,
          scope: source.scope, owner_id: source.owner_id } } } });
    } catch { if (request === serial.current) setError(true); }
    finally { if (request === serial.current) setLoading(false); }
  };
  const used = (name: string) => recipe.stages.some(stage =>
    [...stage.messages, ...(stage.feedback ?? []), ...(stage.finish ?? [])].some(message =>
      recipeTemplateUsesMarker(message.template, `{block.${name}}`)));
  return <details className="threads-model-detail">
    <summary>{t("threads.recipeSharedBlocks")}</summary>
    <label className={FORM_LABEL_CLASS} htmlFor="threads-shared-block-recipe">{t("threads.recipeSavedBrowse")}</label>
    <select id="threads-shared-block-recipe" className={FORM_CONTROL_CLASS} value={sourceId} disabled={busy || loading}
      onChange={event => void chooseRecipe(event.target.value)}>
      <option value="">{t("threads.recipeSavedBrowse")}</option>
      {catalogue.map(item => <option key={item.set_id} value={item.set_id}>{item.set_id} · {item.commit_sha.slice(0, 8)}</option>)}
    </select>
    {document && <>
      <label className={FORM_LABEL_CLASS} htmlFor="threads-shared-block-id">{t("threads.recipeTextComponents")}</label>
      <select id="threads-shared-block-id" className={FORM_CONTROL_CLASS} value={blockId} disabled={busy || loading}
        onChange={event => { setBlockId(event.target.value); setAlias(event.target.value); }}>
        <option value="">{t("threads.recipeTextComponents")}</option>
        {Object.keys(document.prompt_set.blocks ?? {}).map(name => <option key={name} value={name}>{name}</option>)}
      </select>
      <label className={FORM_LABEL_CLASS} htmlFor="threads-shared-block-alias">{t("threads.recipeComponentName")}</label>
      <input id="threads-shared-block-alias" className={FORM_CONTROL_CLASS} value={alias} disabled={busy || loading}
        onChange={event => setAlias(event.target.value)} />
      {blockId && <details><summary>{t("threads.recipeSharedPreview")}</summary>
        <pre>{document.prompt_set.blocks?.[blockId]}</pre></details>}
      <AppButton size="xs" disabled={busy || loading || !blockId || !/^[a-z][a-z0-9_]{0,39}$/.test(alias) ||
        Boolean(recipe.blocks?.[alias] || recipe.block_sources?.[alias])}
        onClick={() => void pin()}>{t("threads.recipePinSharedBlock")}</AppButton>
    </>}
    {error && <p role="alert">{t("threads.recipeSharedUnavailable")}</p>}
    {Object.entries(recipe.block_sources ?? {}).map(([name, reference]) => <div key={name} className="threads-hint">
      {name} · {reference.block_id} · {reference.source.commit_sha.slice(0, 8)}
      <details><summary>{t("threads.workflowExactReference")}</summary><code>{JSON.stringify(reference)}</code></details>
      <AppButton size="xs" disabled={busy || used(name)} onClick={() => {
        const references = { ...recipe.block_sources }; delete references[name];
        onChange({ ...recipe, block_sources: Object.keys(references).length ? references : undefined });
      }}>{t("threads.recipeRemoveComponent")}</AppButton>
    </div>)}
  </details>;
}
