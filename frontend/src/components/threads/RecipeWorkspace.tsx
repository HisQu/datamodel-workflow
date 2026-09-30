import React, { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { ApiClient } from "../../api/client";
import { copyRecipe, insertRecipeStage, PersonalRecipeChoice, recipeApi, recipeContent, recipeExplicitExampleMax, RecipeDocument, RecipePreview, RecipeSet, RecipeSource, RecipeStage, RecipeStageType, RecipeStarter, RecipeStarterOmission, RecipeTask } from "../../threads/recipes";
import { getThreadRecipeSelection, SavedThreadRecipe, setThreadRecipeSelection, ThreadRecipeScope } from "../../threads/workspaceMemory";
import AppButton from "../ui/AppButton";
import { FORM_CONTROL_CLASS, FORM_LABEL_CLASS } from "../ui/formStyles";
import WorkflowOverview from "./WorkflowOverview";
import RecipeStagesEditor from "./RecipeStagesEditor";
import RecipeMessagesEditor from "./RecipeMessagesEditor";
import RecipeSharedBlocksEditor from "./RecipeSharedBlocksEditor";

export interface RecipeWorkspaceProps {
  active?: boolean;
  renderSection?: (section: { status: React.ReactNode; children: React.ReactNode }) => React.ReactNode;
  api: ApiClient; task: RecipeTask; ownerId: string | null; busy: boolean;
  threadId?: string; projectId?: string; branch?: string;
  onChoiceChange?: (choice: PersonalRecipeChoice | null) => void;
  onActiveRecipeChange?: (recipe: RecipeSet | null) => void;
  onPendingChange?: (pending: boolean) => void;
  onExampleCountChange?: (count: number | null) => void;
}

const setIdPattern = /^[a-z][a-z0-9_-]{0,79}$/;
const errorText = (cause: unknown) => cause instanceof Error ? cause.message : String(cause);
type Phase = "idle" | "loading" | "validating" | "saving";

function exactPersonalSource(source: Partial<RecipeSource> | null, ownerId: string): source is RecipeSource {
  return Boolean(source?.scope === "personal" && source.owner_id === ownerId &&
    typeof source.repository === "string" && source.repository &&
    typeof source.path === "string" && source.path &&
    typeof source.commit_sha === "string" && /^[0-9a-f]{40}$/.test(source.commit_sha));
}

function savedIdentity(scope: ThreadRecipeScope, setId: string, source: RecipeSource): SavedThreadRecipe {
  return { task: scope.task, owner_id: scope.ownerId, set_id: setId, repository: source.repository,
    branch: scope.branch, commit_sha: source.commit_sha, path: source.path };
}

export default function RecipeWorkspace({ api, task, ownerId, threadId, projectId = "", branch, busy, active = true,
  renderSection, onChoiceChange, onActiveRecipeChange, onPendingChange, onExampleCountChange }: RecipeWorkspaceProps) {
  const { t } = useTranslation();
  const [defaultAttempted, setDefaultAttempted] = useState(false);
  const [defaultDocument, setDefaultDocument] = useState<RecipeDocument | null>(null);
  const [draft, setDraft] = useState<RecipeSet | null>(null);
  const [selectedStageId, setSelectedStageId] = useState("");
  const [editorEpoch, setEditorEpoch] = useState(0);
  const [loaded, setLoaded] = useState<{ id: string; blob: string | null } | null>(null);
  const [lookupId, setLookupId] = useState("");
  const [savedRecipes, setSavedRecipes] = useState<Array<{ set_id: string; commit_sha: string }>>([]);
  const [catalogCursor, setCatalogCursor] = useState<string | null>(null);
  const [catalogLoading, setCatalogLoading] = useState(false);
  const [catalogError, setCatalogError] = useState<string | null>(null);
  const [stageTypes, setStageTypes] = useState<RecipeStageType[]>([]);
  const [stageTypesError, setStageTypesError] = useState<string | null>(null);
  const [starters, setStarters] = useState<RecipeStarter[]>([]);
  const [starterOmissions, setStarterOmissions] = useState<RecipeStarterOmission[]>([]);
  const [starterId, setStarterId] = useState("");
  const [starterError, setStarterError] = useState<string | null>(null);
  const [preview, setPreview] = useState<{ content: string; result: RecipePreview } | null>(null);
  const [choice, setChoice] = useState<PersonalRecipeChoice | null>(null);
  const [selectedSource, setSelectedSource] = useState<RecipeSource | null>(null);
  const [phase, setPhase] = useState<Phase>("idle");
  const [error, setError] = useState<string | null>(null);
  const generation = useRef(0);
  const restoreSerial = useRef(0);
  const catalogSerial = useRef(0);
  const apiMethods = recipeApi(api);
  const working = phase !== "idle";
  const loading = phase === "loading";
  const saving = phase === "saving";
  const translate = useRef(t);
  translate.current = t;
  const scope = useMemo<ThreadRecipeScope | null>(() => ownerId && threadId && branch ?
    { ownerId, projectId, branch, threadId, task } : null,
  [ownerId, projectId, branch, threadId, task]);
  useEffect(() => {
    onActiveRecipeChange?.(choice ? draft : draft ? null : defaultDocument?.prompt_set ?? null);
  }, [choice, draft, defaultDocument, onActiveRecipeChange]);

  const clearStoredChoice = () => { if (scope) setThreadRecipeSelection(scope, null); };
  const selectPersonal = useCallback((setId: string, source: Partial<RecipeSource> | null,
    promptSet: RecipeSet): boolean => {
    if (!ownerId || !source?.commit_sha) return false;
    if (scope) {
      if (!exactPersonalSource(source, ownerId)) return false;
      setThreadRecipeSelection(scope, savedIdentity(scope, setId, source));
    }
    const next = { owner_id: ownerId, set_id: setId, commit_sha: source.commit_sha };
    setChoice(next); setSelectedSource(exactPersonalSource(source, ownerId) ? source : null);
    onExampleCountChange?.(recipeExplicitExampleMax(promptSet));
    onChoiceChange?.(next); onPendingChange?.(false);
    return true;
  }, [ownerId, scope, onChoiceChange, onPendingChange, onExampleCountChange]);

  const invalidate = useCallback(() => {
    generation.current += 1;
    restoreSerial.current += 1;
    if (scope) setThreadRecipeSelection(scope, null);
    setPreview(null);
    setChoice(null);
    setSelectedSource(null);
    onExampleCountChange?.(null);
    onChoiceChange?.(null);
    onPendingChange?.(true);
    setError(null);
    setPhase("idle");
  }, [onChoiceChange, onPendingChange, onExampleCountChange, scope]);

  useLayoutEffect(() => {
    generation.current += 1;
    const restore = ++restoreSerial.current;
    setDefaultDocument(null); setDraft(null); setLoaded(null); setSelectedStageId("");
    setLookupId(""); setPreview(null); setChoice(null); setSelectedSource(null);
    onExampleCountChange?.(null);
    setError(null); setDefaultAttempted(false);
    setSavedRecipes([]); setCatalogCursor(null); setCatalogLoading(false); setCatalogError(null); catalogSerial.current += 1;
    setStageTypes([]); setStageTypesError(null);
    setStarters([]); setStarterOmissions([]); setStarterId(""); setStarterError(null);
    setPhase("idle");
    onChoiceChange?.(null);
    let saved: SavedThreadRecipe | null = null;
    let invalid = false;
    try { saved = scope ? getThreadRecipeSelection(scope) : null; }
    catch { invalid = true; }
    if (saved) setPhase("loading");
    if (invalid) setError(translate.current("threads.recipeSelectionInvalid"));
    onPendingChange?.(Boolean(saved) || invalid);
    if (saved && ownerId) {
      const selected = saved;
      void recipeApi(api).personal(task, ownerId, selected.set_id, selected.commit_sha).then(found => {
        if (restore !== restoreSerial.current) return;
        if (!exactPersonalSource(found.source, ownerId) ||
            found.source.repository !== selected.repository || found.source.path !== selected.path ||
            found.source.commit_sha !== selected.commit_sha || found.prompt_set.id !== selected.set_id) {
          throw new Error("recipeSelectionChanged");
        }
        setEditorEpoch(value => value + 1);
        setDraft(found.prompt_set); setLoaded({ id: selected.set_id, blob: found.blob_sha ?? null });
        setLookupId(selected.set_id);
        selectPersonal(selected.set_id, found.source, found.prompt_set);
        setPhase("idle");
      }).catch(cause => {
        if (restore !== restoreSerial.current) return;
        setPhase("idle");
        setError(translate.current(cause instanceof Error && cause.message === "recipeSelectionChanged" ?
          "threads.recipeSelectionChanged" : "threads.recipeSelectionUnavailable"));
        onPendingChange?.(true);
      });
    }
    return () => { generation.current += 1; restoreSerial.current += 1; catalogSerial.current += 1; };
  }, [task, ownerId, scope, api, onChoiceChange, onPendingChange, onExampleCountChange, selectPersonal]);

  useEffect(() => {
    if ((!active && !onActiveRecipeChange) || defaultAttempted) return;
    const serial = ++generation.current;
    setDefaultAttempted(true);
    setPhase("loading");
    void recipeApi(api).default(task).then(result => {
      if (serial === generation.current) setDefaultDocument(result);
    }).catch(cause => { if (serial === generation.current) setError(errorText(cause)); })
      .finally(() => { if (serial === generation.current) setPhase("idle"); });
  }, [active, task, api, defaultAttempted, onActiveRecipeChange]);

  useEffect(() => {
    if (!active || task !== "datamodel") return;
    let current = true;
    void recipeApi(api).stageTypes("datamodel").then(result => {
      if (!Array.isArray(result.items)) throw new Error("recipeStageTypesUnavailable");
      if (current) { setStageTypes(result.items); setStageTypesError(null); }
    }).catch(cause => { if (current) setStageTypesError(errorText(cause)); });
    return () => { current = false; };
  }, [active, task, api]);

  useEffect(() => {
    if (!active || task !== "datamodel") return;
    let current = true;
    void recipeApi(api).starters(task).then(result => {
      if (!Array.isArray(result.items)) throw new Error("recipeStartersUnavailable");
      if (current) { setStarters(result.items); setStarterOmissions(result.omitted ?? []); setStarterError(null); }
    }).catch(cause => { if (current) setStarterError(errorText(cause)); });
    return () => { current = false; };
  }, [active, task, api]);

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
    if (!active || !ownerId || !defaultDocument?.can_write) return;
    loadCatalog();
    return () => { catalogSerial.current += 1; };
  }, [ownerId, active, defaultDocument?.can_write, loadCatalog]);

  const update = (next: RecipeSet) => { invalidate(); setDraft(next); };
  const editStage = (stageIndex: number, transform: (stage: RecipeSet["stages"][number]) => RecipeSet["stages"][number]) => {
    if (!draft) return;
    update({ ...draft, stages: draft.stages.map((stage, index) => index === stageIndex ? transform(stage) : stage) });
  };
  const useDefault = () => { invalidate(); setDraft(null); setLoaded(null);
    onExampleCountChange?.(defaultDocument ? recipeExplicitExampleMax(defaultDocument.prompt_set) : null);
    onPendingChange?.(false); };
  const customize = () => {
    const source = choice && draft ? draft : defaultDocument?.prompt_set;
    if (!source) return;
    try {
      const copied = copyRecipe(source);
      setEditorEpoch(value => value + 1);
      update(copied);
    } catch (cause) {
      setError(t(`threads.${cause instanceof Error ? cause.message : "recipeCompositionUnsupported"}`));
      return;
    }
    setLoaded(null);
  };
  const useStarter = () => {
    const starter = starters.find(item => item.id === starterId);
    if (!starter) return;
    invalidate(); setEditorEpoch(value => value + 1);
    setDraft(copyRecipe(starter.prompt_set)); setLoaded(null);
  };
  const loadPersonal = async () => {
    if (!ownerId || !setIdPattern.test(lookupId)) { setError(t("threads.recipeInvalidId")); return; }
    restoreSerial.current += 1;
    clearStoredChoice();
    const serial = ++generation.current;
    setPhase("loading"); setError(null);
    setChoice(null); setSelectedSource(null); onChoiceChange?.(null);
    onPendingChange?.(true);
    try {
      const found = await apiMethods.personal(task, ownerId, lookupId);
      if (serial !== generation.current) return;
      if (!found.source) throw new Error(t("threads.recipeMissingRevision"));
      setEditorEpoch(value => value + 1);
      setDraft(found.prompt_set); setLoaded({ id: found.prompt_set.id, blob: found.blob_sha ?? null });
      setPreview(null);
      if (!selectPersonal(found.prompt_set.id, found.source, found.prompt_set)) throw new Error("recipeMissingRevision");
    } catch (cause) { if (serial === generation.current) { setError(errorText(cause)); onPendingChange?.(true); } }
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
    onPendingChange?.(true);
    try {
      const result = await apiMethods.save(task, draft.id, content, loaded?.id === draft.id ? loaded.blob : null);
      if (serial !== generation.current) return;
      setLoaded({ id: draft.id, blob: result.blob_sha });
      setSavedRecipes(previous => [...previous.filter(item => item.set_id !== draft.id),
        { set_id: draft.id, commit_sha: result.source.commit_sha }].sort((a, b) => a.set_id.localeCompare(b.set_id)));
      if (!selectPersonal(draft.id, result.source, draft)) throw new Error("recipeMissingRevision");
    } catch (cause) { if (serial === generation.current) { setError(errorText(cause)); onPendingChange?.(!choice); } }
    finally { if (serial === generation.current) setPhase("idle"); }
  };
  const addStage = async (type: RecipeStage["parser"]) => {
    if (!draft || draft.schema_version !== 2) return;
    const definition = stageTypes.find(item => item.type === type);
    if (!definition) return;
    const serial = ++generation.current;
    setPhase("loading"); setError(null); onPendingChange?.(true);
    try {
      const cached = draft.stages.find(stage => stage.parser === type);
      const catalogued = (definition.execution_mode === "deterministic" || definition.starter_messages?.length) ?
        { id: type, parser: type, validator: type, inputs: {}, tools: [], messages: definition.starter_messages ?? [],
          feedback: definition.starter_feedback, finish: definition.starter_finish } : undefined;
      const source = cached ?? (type === "annotation" ?
        (await apiMethods.default("annotation")).prompt_set.stages[0] : catalogued ??
        starters.flatMap(starter => starter.prompt_set.stages).find(stage => stage.parser === type));
      if (serial !== generation.current) return;
      if (!source) throw new Error("recipeCompositionUnsupported");
      update(insertRecipeStage(draft, source, definition, stageTypes));
    } catch (cause) {
      if (serial === generation.current) setError(cause instanceof Error && cause.message === "recipeCompositionUnsupported" ?
        t("threads.recipeCompositionUnsupported") : errorText(cause));
    } finally { if (serial === generation.current) setPhase("idle"); }
  };
  const canEdit = Boolean(draft) && (task !== "datamodel" || draft?.schema_version === 2) &&
    !busy && phase !== "loading" && phase !== "saving";
  const validPreview = Boolean(preview && draft && preview.content === recipeContent(draft));
  const visible = draft ?? defaultDocument?.prompt_set;
  const effectiveSelectedStageId = visible?.stages.some(stage => stage.id === selectedStageId) ?
    selectedStageId : visible?.stages[0]?.id ?? "";

  const status = <span className="threads-hint">{saving ? t("threads.recipeSaving") : loading ? t("threads.recipeLoading") :
        draft && !choice ? t("threads.recipeUnsavedShort") : choice ? `${choice.set_id} · ${choice.commit_sha.slice(0, 8)}` : t("threads.recipeInstalledShort")}</span>;
  const section = renderSection ?? (({ status, children }) => <section className="app-card p-4">
    <div className="threads-section-heading"><h2>{t("threads.recipeTitle")}</h2>{status}</div>{children}
  </section>);

  return <div className="threads-recipe-control">
    {error && <p role="alert" className="threads-error">{error}</p>}
    {section({ status, children: <>
      {loading && <p role="status">{t("threads.recipeLoading")}</p>}
      {stageTypesError && <p role="alert" className="threads-error">{stageTypesError === "recipeStageTypesUnavailable" ?
        t("threads.recipeStageTypesUnavailable") : stageTypesError}</p>}
      {starterError && <p role="alert" className="threads-error">{starterError === "recipeStartersUnavailable" ?
        t("threads.recipeStartersUnavailable") : starterError}</p>}
      {!defaultDocument && defaultAttempted && !loading &&
        <AppButton size="sm" onClick={() => { setError(null); setDefaultAttempted(false); }} disabled={busy || working}>
          {t("threads.recipeRetryLoad")}</AppButton>}
      {draft && !choice && <p role="status" className="threads-notice">{t("threads.recipeUnsaved")}</p>}
      {starters.length > 0 && <div className="threads-actions">
        <select className={FORM_CONTROL_CLASS} aria-label={t("threads.recipeStarterBrowse")} value={starterId}
          disabled={busy || working} onChange={event => setStarterId(event.target.value)}>
          <option value="">{t("threads.recipeStarterBrowse")}</option>
          {starters.map(item => <option key={item.id} value={item.id}>{item.display_name}</option>)}
        </select>
        <AppButton size="sm" disabled={busy || working || !starterId} onClick={useStarter}>
          {t("threads.recipeUseStarter")}</AppButton>
        {starters.filter(item => item.id === starterId).map(item => <span key={item.id} className="threads-hint">
          {item.description} · {item.modified_status === "verified" && item.last_changed_at ?
            t("threads.recipeModified", { date: new Date(item.last_changed_at).toLocaleDateString() }) :
            t("threads.recipeModifiedUnknown")}</span>)}
      </div>}
      {starterOmissions.map(item => <p key={item.id} className="threads-hint">
        {t("threads.recipeStarterOmitted", { name: item.id === "rg_ner_opa_v2" ? "NER & OPA" : item.id,
          reason: t(`threads.${item.reason === "annotation_source_unconfigured" ? "recipeAnnotationUnconfigured" :
            item.reason === "annotation_source_unavailable" ? "recipeAnnotationUnavailable" : "recipeStarterUnknownReason"}`) })}
      </p>)}
      <div className="threads-actions">
        <AppButton size="sm" variant={!draft ? "primary" : "secondary"} onClick={useDefault} disabled={busy || saving}>{t("threads.recipeInstalled")}</AppButton>
        <AppButton size="sm" onClick={customize} disabled={!(defaultDocument || (choice && draft)) || (Boolean(draft) && !choice) || busy || working ||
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
        {draft && <><label className={FORM_LABEL_CLASS} htmlFor="threads-recipe-id">{t("threads.recipeId")}</label>
          <input id="threads-recipe-id" className={FORM_CONTROL_CLASS} value={draft.id} disabled={!canEdit}
            onChange={event => update({ ...draft, id: event.target.value })} />
          {!setIdPattern.test(draft.id) && <p role="alert" className="threads-error">{t("threads.recipeInvalidId")}</p>}</>}
        {task === "annotation" && <WorkflowOverview recipe={visible}
          selectedId={effectiveSelectedStageId} onSelect={setSelectedStageId} />}
        {task === "datamodel" && visible.schema_version === 2 && stageTypes.length ?
          <RecipeStagesEditor key={editorEpoch} recipe={visible} types={stageTypes} busy={!canEdit} onChange={update}
            onAdd={type => void addStage(type)} /> : visible.stages.map((stage, stageIndex) => <details key={`${stage.id}:${stageIndex}`} className="threads-model-detail"
          open={task === "annotation" && effectiveSelectedStageId === stage.id ? true : undefined}>
          <summary>{stageIndex + 1}. {stage.id}{stage.id === stage.parser ? "" : ` (${stage.parser})`}</summary>
          <RecipeMessagesEditor messages={stage.messages} busy={!draft || !canEdit}
            onChange={messages => editStage(stageIndex, current => ({ ...current, messages }))} />
          {stage.parser !== "verify_abox" && (["feedback", "finish"] as const).map(kind => <details key={kind}>
            <summary>{t(`threads.recipeFollowup.${kind}`)}</summary>
            {!stage[kind]?.length && defaultDocument?.prompt_set.stages.find(item => item.parser === stage.parser)?.[kind]?.length &&
              <AppButton size="xs" disabled={!draft || !canEdit} onClick={() => {
                const installed = defaultDocument.prompt_set.stages.find(item => item.parser === stage.parser)?.[kind];
                editStage(stageIndex, current => ({ ...current, [kind]: installed?.map(message => ({ ...message })) }));
              }}>{t("threads.recipeUseInstalledFollowup")}</AppButton>}
            <RecipeMessagesEditor messages={stage[kind] ?? []} followup={kind} busy={!draft || !canEdit}
              onChange={messages => editStage(stageIndex, current => ({ ...current, [kind]: messages }))} />
          </details>)}
        </details>)}
      </div>}
      {draft && <><div className="threads-actions">
        {draft.schema_version === 2 && <RecipeSharedBlocksEditor api={api} task={task} ownerId={ownerId}
          recipe={draft} catalogue={savedRecipes} busy={!canEdit} onChange={update} />}
        <AppButton size="sm" onClick={() => void validate()} disabled={!canEdit || !setIdPattern.test(draft.id)}>{t("threads.recipeValidate")}</AppButton>
        <AppButton size="sm" variant="primary" onClick={() => void save()} disabled={!canEdit || !validPreview || !ownerId || defaultDocument?.can_write === false}>
          {t("threads.recipeSave")}</AppButton>
      </div>
        {defaultDocument?.can_write === false && <p className="threads-hint">{t("threads.recipeWriteUnavailable")}</p>}
        {preview && validPreview && <div className="threads-notice" role="status">
          <strong>{t("threads.recipeValid")}</strong>
          <details><summary>{t("threads.recipeExactPreview")}</summary>
            <code className="break-all">{preview.result.prompt_sha256}</code></details>
        </div>}
      </>}
      {choice && <p className="threads-notice" role="status">{t("threads.recipeSelected", { id: choice.set_id, revision: choice.commit_sha.slice(0, 8) })}</p>}
      {selectedSource && <details><summary>{t("threads.recipeExactGitVersion")}</summary>
        <code className="break-all">{selectedSource.repository} / {selectedSource.path} @ {selectedSource.commit_sha}</code>
      </details>}
    </> })}
  </div>;
}
