import React, { useCallback, useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { ApiClient } from "../../api/client";
import { addAnnotationStage, copyRecipe, PersonalRecipeChoice, recipeApi, recipeContent, RecipeDocument, RecipePreview, RecipeSet, RecipeTask, removeAnnotationStage } from "../../threads/recipes";
import AppButton from "../ui/AppButton";
import ExpandableSection from "../ui/ExpandableSection";
import { FORM_CONTROL_CLASS, FORM_LABEL_CLASS } from "../ui/formStyles";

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
  const [preview, setPreview] = useState<{ content: string; result: RecipePreview } | null>(null);
  const [choice, setChoice] = useState<PersonalRecipeChoice | null>(null);
  const [phase, setPhase] = useState<Phase>("idle");
  const [error, setError] = useState<string | null>(null);
  const generation = useRef(0);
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
    setPhase("idle"); setOpen(false);
    onChoiceChange(null);
    onPendingChange(false);
    return () => { generation.current += 1; };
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

  const update = (next: RecipeSet) => { invalidate(); setDraft(next); };
  const editStage = (stageIndex: number, transform: (stage: RecipeSet["stages"][number]) => RecipeSet["stages"][number]) => {
    if (!draft) return;
    update({ ...draft, stages: draft.stages.map((stage, index) => index === stageIndex ? transform(stage) : stage) });
  };
  const useDefault = () => { invalidate(); setDraft(null); setLoaded(null); onPendingChange(false); };
  const customize = () => {
    if (!defaultDocument) return;
    update(copyRecipe(defaultDocument.prompt_set));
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
      const next = { owner_id: ownerId, set_id: draft.id, commit_sha: result.source.commit_sha };
      setChoice(next); onChoiceChange(next);
      onPendingChange(false);
    } catch (cause) { if (serial === generation.current) { setError(errorText(cause)); onPendingChange(!choice); } }
    finally { if (serial === generation.current) setPhase("idle"); }
  };
  const addModelStage = () => {
    if (!draft) return;
    const models = draft.stages.filter(stage => stage.parser === "model");
    if (!models.length || models.length >= 3) return;
    const source = models[models.length - 1];
    const existingIds = new Set(draft.stages.map(stage => stage.id));
    let number = 2;
    while (existingIds.has(`model_${number}`)) number += 1;
    const id = `model_${number}`;
    update({ ...draft, stages: [...draft.stages, { ...source, id,
      depends_on: [...(source.depends_on ?? [])], messages: source.messages.map(message => ({ ...message })) }] });
  };
  const addAnnotation = async () => {
    if (!draft || task !== "datamodel") return;
    const serial = ++generation.current;
    setPhase("loading"); setError(null); onPendingChange(true);
    try {
      const installed = await apiMethods.default("annotation");
      if (serial !== generation.current) return;
      update(addAnnotationStage(draft, installed.prompt_set));
    } catch (cause) {
      if (serial === generation.current) {
        const reason = cause instanceof Error && cause.message.startsWith("recipeComposition") ?
          t(`threads.${cause.message}`) : errorText(cause);
        setError(reason); onPendingChange(Boolean(draft && !choice));
      }
    } finally { if (serial === generation.current) setPhase("idle"); }
  };
  const removeAnnotation = () => {
    if (!draft) return;
    try { update(removeAnnotationStage(draft)); }
    catch (cause) { setError(t(`threads.${cause instanceof Error ? cause.message : "recipeCompositionUnsupported"}`)); }
  };
  const canEdit = Boolean(draft) && !busy && phase !== "loading" && phase !== "saving";
  const validPreview = Boolean(preview && draft && preview.content === recipeContent(draft));
  const visible = draft ?? defaultDocument?.prompt_set;

  return <div className="threads-recipe-control">
    <ExpandableSection title={t("threads.recipeTitle")} expanded={open} onToggle={() => setOpen(value => !value)}
      headerActions={<span className="threads-hint">{saving ? t("threads.recipeSaving") : loading ? t("threads.recipeLoading") :
        draft && !choice ? t("threads.recipeUnsavedShort") : choice ? `${choice.set_id} · ${choice.commit_sha.slice(0, 8)}` : t("threads.recipeInstalledShort")}</span>}>
      {loading && <p role="status">{t("threads.recipeLoading")}</p>}
      {error && <p role="alert" className="threads-error">{error}</p>}
      {!defaultDocument && defaultAttempted && !loading &&
        <AppButton size="sm" onClick={() => { setError(null); setDefaultAttempted(false); }} disabled={busy || working}>
          {t("threads.recipeRetryLoad")}</AppButton>}
      {draft && !choice && <p role="status" className="threads-notice">{t("threads.recipeUnsaved")}</p>}
      <div className="threads-actions">
        <AppButton size="sm" variant={!draft ? "primary" : "secondary"} onClick={useDefault} disabled={busy || saving}>{t("threads.recipeInstalled")}</AppButton>
        <AppButton size="sm" onClick={customize} disabled={!defaultDocument || busy || working}>{t("threads.recipeCustomize")}</AppButton>
      </div>
      {defaultDocument?.can_write && <div className="threads-actions">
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
        {visible.stages.map((stage, stageIndex) => <details key={`${stage.id}:${stageIndex}`} className="threads-model-detail">
          <summary>{stageIndex + 1}. {stage.id}{stage.id === stage.parser ? "" : ` (${stage.parser})`}</summary>
          {draft && stageIndex > 0 && <fieldset className="threads-source-selection"><legend>{t("threads.recipeInputs")}</legend>
            {draft.stages.slice(0, stageIndex).map(previous => <label key={previous.id}>
              <input type="checkbox" checked={(stage.depends_on ?? []).includes(previous.id)} disabled={!canEdit}
                onChange={event => editStage(stageIndex, current => ({ ...current,
                  depends_on: event.target.checked ? [...(current.depends_on ?? []), previous.id] :
                    (current.depends_on ?? []).filter(id => id !== previous.id) }))} /> {previous.id}
            </label>)}
          </fieldset>}
          {stage.messages.map((message, messageIndex) => <div key={messageIndex} className="threads-recipe-message">
            <label className={FORM_LABEL_CLASS} htmlFor={`threads-recipe-${stageIndex}-${messageIndex}`}>
              {t("threads.recipePromptSection", { role: message.role })}</label>
            <textarea id={`threads-recipe-${stageIndex}-${messageIndex}`} className={FORM_CONTROL_CLASS} rows={5}
              value={message.template} readOnly={!draft} disabled={Boolean(draft) && !canEdit}
              onChange={event => editStage(stageIndex, current => ({ ...current, messages: current.messages.map((part, index) =>
                index === messageIndex ? { ...part, template: event.target.value } : part) }))} />
          </div>)}
          {draft && stage.parser === "model" && draft.stages.filter(item => item.parser === "model").length > 1 &&
            <AppButton size="xs" disabled={!canEdit} onClick={() => update({ ...draft, stages: draft.stages.filter((_, index) => index !== stageIndex) })}>
              {t("threads.recipeRemoveStage")}</AppButton>}
        </details>)}
        {draft && task === "datamodel" && (draft.stages[0]?.parser === "annotation" ?
          <AppButton size="sm" onClick={removeAnnotation} disabled={!canEdit}>{t("threads.recipeRemoveAnnotationStage")}</AppButton> :
          <AppButton size="sm" onClick={() => void addAnnotation()} disabled={!canEdit}>{t("threads.recipeAddAnnotationStage")}</AppButton>)}
        {draft && task === "datamodel" && <AppButton size="sm" onClick={addModelStage} disabled={!canEdit || draft.stages.filter(stage => stage.parser === "model").length >= 3}>
          {t("threads.recipeAddModelStage")}</AppButton>}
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
