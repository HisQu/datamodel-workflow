import React, { useCallback, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { ApiClient } from "../../api/client";
import { copyRecipe, PersonalRecipeChoice, recipeApi, recipeContent, RecipeDocument, RecipePreview, RecipeSet, RecipeStage, RecipeStageType, RecipeTask, upgradeModellingRecipe } from "../../threads/recipes";
import AppButton from "../ui/AppButton";
import ExpandableSection from "../ui/ExpandableSection";
import { FORM_CONTROL_CLASS, FORM_LABEL_CLASS } from "../ui/formStyles";
import RecipeStagesEditor from "./RecipeStagesEditor";

interface Props {
  api: ApiClient; task: RecipeTask; ownerId: string | null; busy: boolean;
  onChoiceChange: (choice: PersonalRecipeChoice | null) => void;
  onPendingChange: (pending: boolean) => void;
}

const setIdPattern = /^[a-z][a-z0-9_-]{0,79}$/;
const errorText = (cause: unknown) => cause instanceof Error ? cause.message : String(cause);
type Phase = "idle" | "loading" | "validating" | "saving";

export default function RecipeControl({ api, task, ownerId, busy, onChoiceChange, onPendingChange }: Props) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const [defaultAttempted, setDefaultAttempted] = useState(false);
  const [defaultDocument, setDefaultDocument] = useState<RecipeDocument | null>(null);
  const [draft, setDraft] = useState<RecipeSet | null>(null);
  const [loaded, setLoaded] = useState<{ id: string; blob: string | null } | null>(null);
  const [lookupId, setLookupId] = useState("");
  const [savedRecipes, setSavedRecipes] = useState<Array<{ set_id: string; commit_sha: string }>>([]);
  const [catalogCursor, setCatalogCursor] = useState<string | null>(null);
  const [catalogLoading, setCatalogLoading] = useState(false);
  const [catalogError, setCatalogError] = useState<string | null>(null);
  const [stageTypes, setStageTypes] = useState<RecipeStageType[]>([]);
  const [stageTypesError, setStageTypesError] = useState<string | null>(null);
  const [preview, setPreview] = useState<{ content: string; result: RecipePreview } | null>(null);
  const [choice, setChoice] = useState<PersonalRecipeChoice | null>(null);
  const [phase, setPhase] = useState<Phase>("idle");
  const [error, setError] = useState<string | null>(null);
  const generation = useRef(0);
  const catalogSerial = useRef(0);
  const apiMethods = recipeApi(api);
  const working = phase !== "idle";
  const loading = phase === "loading";
  const saving = phase === "saving";

  const invalidate = useCallback(() => {
    generation.current += 1;
    setPreview(null);
    setChoice(null);
    onChoiceChange(null);
    onPendingChange(true);
    setError(null);
    setPhase("idle");
  }, [onChoiceChange, onPendingChange]);

  useEffect(() => {
    generation.current += 1;
    setDefaultDocument(null); setDraft(null); setLoaded(null);
    setLookupId(""); setPreview(null); setChoice(null); setError(null); setDefaultAttempted(false);
    setSavedRecipes([]); setCatalogCursor(null); setCatalogLoading(false); setCatalogError(null); catalogSerial.current += 1;
    setStageTypes([]); setStageTypesError(null);
    setPhase("idle"); setOpen(false);
    onChoiceChange(null);
    onPendingChange(false);
    return () => { generation.current += 1; catalogSerial.current += 1; };
  }, [task, ownerId, onChoiceChange, onPendingChange]);

  useEffect(() => {
    if (!open || defaultAttempted) return;
    const serial = ++generation.current;
    setDefaultAttempted(true);
    setPhase("loading");
    void recipeApi(api).default(task).then(result => {
      if (serial === generation.current) setDefaultDocument(result);
    }).catch(cause => { if (serial === generation.current) setError(errorText(cause)); })
      .finally(() => { if (serial === generation.current) setPhase("idle"); });
  }, [open, task, api, defaultAttempted]);

  useEffect(() => {
    if (!open || task !== "datamodel") return;
    let current = true;
    void recipeApi(api).stageTypes(task).then(result => {
      if (!Array.isArray(result.items)) throw new Error(t("threads.recipeStageTypesUnavailable"));
      if (current) { setStageTypes(result.items); setStageTypesError(null); }
    }).catch(cause => { if (current) setStageTypesError(errorText(cause)); });
    return () => { current = false; };
  }, [open, task, api, t]);

  const loadCatalog = useCallback((cursor?: string) => {
    const serial = ++catalogSerial.current;
    setCatalogLoading(true); setCatalogError(null);
    void recipeApi(api).catalog(task, cursor).then(page => {
      if (serial !== catalogSerial.current) return;
      const received = Array.isArray(page.items) ? page.items.map(item => ({ set_id: item.set_id,
        commit_sha: item.source.commit_sha })) : [];
      setSavedRecipes(previous => {
        const combined = cursor ? [...previous, ...received] : received;
        return Array.from(new Map(combined.map(item => [item.set_id, item])).values());
      });
      setCatalogCursor(page.next_cursor ?? null);
    }).catch(cause => { if (serial === catalogSerial.current) setCatalogError(errorText(cause)); })
      .finally(() => { if (serial === catalogSerial.current) setCatalogLoading(false); });
  }, [api, task]);
  useEffect(() => {
    if (!open || !ownerId || !defaultDocument?.can_write) return;
    loadCatalog();
    return () => { catalogSerial.current += 1; };
  }, [ownerId, open, defaultDocument?.can_write, loadCatalog]);

  const update = (next: RecipeSet) => { invalidate(); setDraft(next); };
  const editStage = (stageIndex: number, transform: (stage: RecipeSet["stages"][number]) => RecipeSet["stages"][number]) => {
    if (!draft) return;
    update({ ...draft, stages: draft.stages.map((stage, index) => index === stageIndex ? transform(stage) : stage) });
  };
  const useDefault = () => { invalidate(); setDraft(null); setLoaded(null); onPendingChange(false); };
  const customize = () => {
    const source = choice && draft ? draft : defaultDocument?.prompt_set;
    if (!source) return;
    try {
      const copied = copyRecipe(source);
      update(task === "datamodel" ? upgradeModellingRecipe(copied) : copied);
    } catch (cause) {
      setError(t(`threads.${cause instanceof Error ? cause.message : "recipeCompositionUnsupported"}`));
      return;
    }
    setLoaded(null);
  };
  const loadPersonal = async () => {
    if (!ownerId || !setIdPattern.test(lookupId)) { setError(t("threads.recipeInvalidId")); return; }
    const serial = ++generation.current;
    setPhase("loading"); setError(null);
    onPendingChange(true);
    try {
      const found = await apiMethods.personal(task, ownerId, lookupId);
      if (serial !== generation.current) return;
      if (!found.source) throw new Error(t("threads.recipeMissingRevision"));
      setDraft(found.prompt_set); setLoaded({ id: found.prompt_set.id, blob: found.blob_sha ?? null });
      setPreview(null);
      const next = { owner_id: ownerId, set_id: found.prompt_set.id, commit_sha: found.source.commit_sha };
      setChoice(next); onChoiceChange(next);
      onPendingChange(false);
    } catch (cause) { if (serial === generation.current) { setError(errorText(cause)); onPendingChange(Boolean(draft && !choice)); } }
    finally { if (serial === generation.current) setPhase("idle"); }
  };
  const validate = async () => {
    if (!draft) return;
    const content = recipeContent(draft);
    const serial = ++generation.current;
    setPhase("validating"); setError(null); setPreview(null);
    try {
      const result = await apiMethods.preview(task, content);
      if (serial === generation.current) setPreview({ content, result });
    } catch (cause) { if (serial === generation.current) setError(errorText(cause)); }
    finally { if (serial === generation.current) setPhase("idle"); }
  };
  const save = async () => {
    if (!draft || !ownerId || !setIdPattern.test(draft.id)) { setError(t("threads.recipeInvalidId")); return; }
    const content = recipeContent(draft);
    if (preview?.content !== content) { setError(t("threads.recipePreviewFirst")); return; }
    const serial = ++generation.current;
    setPhase("saving"); setError(null);
    onPendingChange(true);
    try {
      const result = await apiMethods.save(task, draft.id, content, loaded?.id === draft.id ? loaded.blob : null);
      if (serial !== generation.current) return;
      setLoaded({ id: draft.id, blob: result.blob_sha });
      setSavedRecipes(previous => [...previous.filter(item => item.set_id !== draft.id),
        { set_id: draft.id, commit_sha: result.source.commit_sha }].sort((a, b) => a.set_id.localeCompare(b.set_id)));
      const next = { owner_id: ownerId, set_id: draft.id, commit_sha: result.source.commit_sha };
      setChoice(next); onChoiceChange(next);
      onPendingChange(false);
    } catch (cause) { if (serial === generation.current) { setError(errorText(cause)); onPendingChange(!choice); } }
    finally { if (serial === generation.current) setPhase("idle"); }
  };
  const addStage = async (type: RecipeStage["parser"]) => {
    if (!draft || draft.schema_version !== 2) return;
    const definition = stageTypes.find(item => item.type === type);
    if (!definition) return;
    const serial = ++generation.current;
    setPhase("loading"); setError(null); onPendingChange(true);
    try {
      const installed = type === "annotation" && !draft.stages.some(stage => stage.parser === type) ?
        (await apiMethods.default("annotation")).prompt_set.stages[0] : undefined;
      if (serial !== generation.current) return;
      const source = draft.stages.find(stage => stage.parser === type) ?? installed;
      if (!source) throw new Error("recipeCompositionUnsupported");
      const existing = new Set(draft.stages.map(stage => stage.id));
      let number = 2;
      while (existing.has(`${type}_${number}`)) number += 1;
      const firstPlan = draft.stages.findIndex(stage => stage.parser === "plan");
      const insertion = type === "model" ? draft.stages.length : type === "annotation" && firstPlan >= 0 ?
        firstPlan : draft.stages.length - 1;
      const prior = draft.stages.slice(0, insertion);
      const inputs: Record<string, string> = {};
      for (const port of definition.inputs) {
        const producer = [...prior].reverse().find(stage => stageTypes.find(item => item.type === stage.parser)?.output === port.accepts);
        if (producer && (port.required || source.messages.some(message => message.template.includes(`{input.${port.name}}`))))
          inputs[port.name] = producer.id;
      }
      const messages = source.messages.map(message => ({ ...message,
        template: message.template.replace(/\{input\.([a-z_]+)\}/g, (marker, port: string) => inputs[port] ? marker : ""),
      }));
      for (const port of definition.inputs) if (inputs[port.name] && !messages.some(message =>
        message.template.includes(`{input.${port.name}}`)))
        messages.push({ role: "user", template: `{input.${port.name}}` });
      const stage: RecipeStage = { id: `${type}_${number}`, parser: type, validator: type,
        inputs, tools: [], messages };
      update({ ...draft, stages: [...prior, stage, ...draft.stages.slice(insertion)] });
    } catch (cause) {
      if (serial === generation.current) setError(errorText(cause));
    } finally { if (serial === generation.current) setPhase("idle"); }
  };
  const canEdit = Boolean(draft) && (task !== "datamodel" || draft?.schema_version === 2) &&
    !busy && phase !== "loading" && phase !== "saving";
  const validPreview = Boolean(preview && draft && preview.content === recipeContent(draft));
  const visible = draft ?? defaultDocument?.prompt_set;

  return <div className="threads-recipe-control">
    <ExpandableSection title={t("threads.recipeTitle")} expanded={open} onToggle={() => setOpen(value => !value)}
      headerActions={<span className="threads-hint">{saving ? t("threads.recipeSaving") : loading ? t("threads.recipeLoading") :
        draft && !choice ? t("threads.recipeUnsavedShort") : choice ? `${choice.set_id} · ${choice.commit_sha.slice(0, 8)}` : t("threads.recipeInstalledShort")}</span>}>
      {loading && <p role="status">{t("threads.recipeLoading")}</p>}
      {error && <p role="alert" className="threads-error">{error}</p>}
      {stageTypesError && <p role="alert" className="threads-error">{stageTypesError}</p>}
      {!defaultDocument && defaultAttempted && !loading &&
        <AppButton size="sm" onClick={() => { setError(null); setDefaultAttempted(false); }} disabled={busy || working}>
          {t("threads.recipeRetryLoad")}</AppButton>}
      {draft && !choice && <p role="status" className="threads-notice">{t("threads.recipeUnsaved")}</p>}
      <div className="threads-actions">
        <AppButton size="sm" variant={!draft ? "primary" : "secondary"} onClick={useDefault} disabled={busy || saving}>{t("threads.recipeInstalled")}</AppButton>
        <AppButton size="sm" onClick={customize} disabled={!(defaultDocument || (choice && draft)) || busy || working ||
          (task === "datamodel" && !stageTypes.length)}>{t("threads.recipeCustomize")}</AppButton>
      </div>
      {defaultDocument?.can_write && <div className="threads-actions">
        {catalogError && <p role="alert" className="threads-error">{catalogError}
          <AppButton size="xs" onClick={() => loadCatalog()}>{t("threads.retry")}</AppButton></p>}
        {savedRecipes.length > 0 && <select aria-label={t("threads.recipeSavedBrowse")} className={FORM_CONTROL_CLASS}
          value={savedRecipes.some(item => item.set_id === lookupId) ? lookupId : ""}
          onChange={event => setLookupId(event.target.value)} disabled={busy || working}>
          <option value="">{t("threads.recipeSavedBrowse")}</option>
          {savedRecipes.map(item => <option key={item.set_id} value={item.set_id}>
            {item.set_id} · {item.commit_sha.slice(0, 8)}</option>)}
        </select>}
        {catalogCursor && <AppButton size="sm" disabled={busy || catalogLoading}
          onClick={() => loadCatalog(catalogCursor)}>{t("threads.loadMore")}</AppButton>}
        <label className={FORM_LABEL_CLASS} htmlFor="threads-recipe-lookup">{t("threads.recipeSavedId")}</label>
        <input id="threads-recipe-lookup" className={FORM_CONTROL_CLASS} value={lookupId} onChange={event => setLookupId(event.target.value)}
          disabled={busy || working} />
        <AppButton size="sm" onClick={() => void loadPersonal()} disabled={busy || working || loading || !ownerId || !lookupId}>{t("threads.recipeLoad")}</AppButton>
      </div>}
      {visible && <div className="threads-recipe-stages">
        {task === "datamodel" && visible.schema_version === 1 && draft && <p className="threads-hint">{t("threads.recipeUpgradeToEdit")}</p>}
        {draft && <><label className={FORM_LABEL_CLASS} htmlFor="threads-recipe-id">{t("threads.recipeId")}</label>
          <input id="threads-recipe-id" className={FORM_CONTROL_CLASS} value={draft.id} disabled={!canEdit}
            onChange={event => update({ ...draft, id: event.target.value })} />
          {!setIdPattern.test(draft.id) && <p role="alert" className="threads-error">{t("threads.recipeInvalidId")}</p>}</>}
        {visible.schema_version === 2 && draft && stageTypes.length ?
          <RecipeStagesEditor recipe={draft} types={stageTypes} busy={!canEdit} onChange={update}
            onAdd={type => void addStage(type)} /> : visible.stages.map((stage, stageIndex) => <details key={`${stage.id}:${stageIndex}`} className="threads-model-detail">
          <summary>{stageIndex + 1}. {stage.id}{stage.id === stage.parser ? "" : ` (${stage.parser})`}</summary>
          {stage.messages.map((message, messageIndex) => <div key={messageIndex} className="threads-recipe-message">
            <label className={FORM_LABEL_CLASS} htmlFor={`threads-recipe-${stageIndex}-${messageIndex}`}>
              {t("threads.recipePromptSection", { role: message.role })}</label>
            <textarea id={`threads-recipe-${stageIndex}-${messageIndex}`} className={FORM_CONTROL_CLASS} rows={5}
              value={message.template} readOnly={!draft} disabled={Boolean(draft) && !canEdit}
              onChange={event => editStage(stageIndex, current => ({ ...current, messages: current.messages.map((part, index) =>
                index === messageIndex ? { ...part, template: event.target.value } : part) }))} />
          </div>)}
        </details>)}
      </div>}
      {draft && <><div className="threads-actions">
        <AppButton size="sm" onClick={() => void validate()} disabled={!canEdit || !setIdPattern.test(draft.id)}>{t("threads.recipeValidate")}</AppButton>
        <AppButton size="sm" variant="primary" onClick={() => void save()} disabled={!canEdit || !validPreview || !ownerId || defaultDocument?.can_write === false}>
          {t("threads.recipeSave")}</AppButton>
      </div>
        {defaultDocument?.can_write === false && <p className="threads-hint">{t("threads.recipeWriteUnavailable")}</p>}
        {preview && validPreview && <div className="threads-notice" role="status">
          <strong>{t("threads.recipeValid")}</strong>
        </div>}
      </>}
      {choice && <p className="threads-notice" role="status">{t("threads.recipeSelected", { id: choice.set_id, revision: choice.commit_sha.slice(0, 8) })}</p>}
    </ExpandableSection>
  </div>;
}
