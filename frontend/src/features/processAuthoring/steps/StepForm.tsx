import { useCallback, useImperativeHandle, useMemo, useState, type Ref } from "react";
import { useTranslation } from "react-i18next";
import { itemReferenceAt } from "../../../api/content/changeSetsApi";
import type { StepDefinition } from "../../../api/content/authoring/stepDecoders";
import { newItemId } from "../../../shared/references/itemIds";
import AppButton from "../../../ui/buttons/AppButton";
import { classNames } from "../../../ui/styles/classNames";
import { FORM_COMPACT_CONTROL_CLASS, FORM_HELP_TEXT_CLASS } from "../../../ui/styles/formStyles";
import AskTheAgentDialog from "../agent/AskTheAgentDialog";
import type { CommitBuilder } from "../../changeSets/changeSetChoice";
import AddToChangeSet from "../draft/AddToChangeSet";
import type { AuthoringOptions } from "../draft/authoringOptions";
import DefinitionPanel from "../draft/DefinitionPanel";
import FieldProblems from "../draft/FieldProblems";
import { itemEditAt, referenceInChangeSet, type ItemTarget } from "../draft/itemEdits";
import { definitionPath, useDefinitionCheck, type DefinitionCheck } from "../draft/useDefinitionCheck";
import { useUnsavedDraft } from "../draft/useUnsavedDraft";
import SimilarItemsPanel from "../similar/SimilarItemsPanel";
import AgentStepFields from "./AgentStepFields";
import Section from "../../../ui/forms/Section";
import HumanStepFields from "./HumanStepFields";
import { newPromptEdit, NO_PROMPT, promptDraftOf, type PromptDraft } from "./promptDraft";
import { newStepDefinition, STEP_FORM_KINDS, stepContentOf, withKind } from "./stepDefinitions";
import ToolStepFields from "./ToolStepFields";
import Field from "../../../ui/forms/Field";

/** The step a form starts from: a stored version, or nothing for a new step. */
export interface StepBase {
  readonly reference: string;
  readonly itemId: string;
  readonly definition: StepDefinition;
}

interface StepFormProps {
  projectId: string;
  options: AuthoringOptions;
  base: StepBase | null;
  /** Called with the change set and the step's version in it once it is added. */
  onAdded?: (changeSetId: string, stepReference: string | null) => void | Promise<void>;
  /** Lets the enclosing drawer route its close action through this draft guard. */
  closeRef?: Ref<{ requestClose: (close: () => void) => void }>;
}

/**
 * One form for agent, human and tool steps (AU-4, mockup `new-step.html`): a local draft,
 * checked by the server as it changes, previewed as the stored file, and added to a change
 * set for review. Nothing is saved before that.
 */
export default function StepForm({ projectId, options, base, onAdded, closeRef }: StepFormProps) {
  const { t } = useTranslation();
  const [step, setStep] = useState<StepDefinition>(() => base?.definition ?? newStepDefinition("tool"));
  const [prompt, setPrompt] = useState<PromptDraft>(() => (base?.definition.kind === "agent" ? promptDraftOf(base.definition.prompt) : NO_PROMPT));
  const [target] = useState<ItemTarget>(() => ({ itemId: base?.itemId ?? newItemId(), base: base?.reference ?? null }));
  const [asking, setAsking] = useState(false);
  const content = useMemo(() => stepContentOf(step), [step]);
  const { connectSaver, markSaved, requestClose } = useUnsavedDraft({ step, prompt }, closeRef === undefined ? 0 : 1);
  useImperativeHandle(closeRef, () => ({ requestClose }));
  const serverCheck = useDefinitionCheck(projectId, content, base === null ? null : target.itemId);
  // A new prompt is written in the same change set: the server cannot see it yet.
  const check: DefinitionCheck = serverCheck.status === "checked" && prompt.kind === "new" ? { ...serverCheck, problems: serverCheck.problems.filter((problem) => definitionPath(problem) !== "prompt") } : serverCheck;

  const blockedBy = step.name.trim() === "" ? t("authoring.step.blocked.name") : step.kind === "tool" && step.tool === "" ? t("authoring.step.blocked.tool") : step.kind === "agent" && prompt.kind === "existing" && prompt.reference === "" ? t("authoring.step.blocked.prompt") : null;

  const commits = useCallback((): readonly CommitBuilder[] => {
    const promptEdit = newPromptEdit(prompt, step.name);
    if (promptEdit === null || promptEdit.operation !== "create" || prompt.kind !== "new" || step.kind !== "agent") {
      return [async (head) => [await itemEditAt(projectId, head, target, stepContentOf(step))]];
    }
    // The prompt first, then the step that pins the version the prompt's commit wrote.
    return [
      async (head) => [await itemEditAt(projectId, head, { itemId: prompt.itemId, base: null }, promptEdit.content)],
      async (head) => {
        const promptReference = head === null ? null : await itemReferenceAt(projectId, head, prompt.itemId);
        return [await itemEditAt(projectId, head, target, stepContentOf({ ...step, prompt: promptReference ?? "" }))];
      },
    ];
  }, [projectId, prompt, step, target]);

  const changeAgentStep = (next: StepDefinition, nextPrompt: PromptDraft) => {
    setStep(next);
    setPrompt(nextPrompt);
  };

  const added = async (changeSetId: string) => {
    markSaved();
    if (onAdded !== undefined) {
      await referenceInChangeSet(projectId, changeSetId, target.itemId).then(
        (reference) => onAdded(changeSetId, reference),
        () => onAdded(changeSetId, null),
      );
    }
  };

  return (
    <div className="grid gap-4 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
      <div className="space-y-4">
        <div className="flex flex-wrap items-center gap-2">
          <div className="flex gap-1" role="tablist" aria-label={t("authoring.step.kind")}>
            {STEP_FORM_KINDS.map((kind) => (
              <button
                key={kind}
                type="button"
                role="tab"
                aria-selected={step.kind === kind}
                disabled={base !== null && step.kind !== kind}
                className={classNames("app-page-switcher-button rounded px-3 py-1 text-sm", step.kind === kind ? "app-nav-item-active" : "")}
                onClick={() => {
                  setStep(withKind(step, kind));
                }}
              >
                {t(`authoring.step.kinds.${kind}`)}
              </button>
            ))}
          </div>
          <span className="app-text-muted flex-1 text-xs">{t(`authoring.step.kindHints.${step.kind}`)}</span>
          <AppButton variant="ghost" size="sm" onClick={() => { setAsking(true); }}>
            {t("authoring.step.withAgent")}
          </AppButton>
        </div>
        <Section title={t("authoring.step.about")}>
          <Field label={t("authoring.step.name")}>
            {(control) => (
              <input {...control} className={FORM_COMPACT_CONTROL_CLASS} value={step.name} maxLength={200} onChange={(event) => { setStep({ ...step, name: event.target.value }); }} />
            )}
          </Field>
          <FieldProblems check={check} path="name" />
          <Field label={t("authoring.step.description")}>
            {(control) => (
              <textarea {...control} className={FORM_COMPACT_CONTROL_CLASS} rows={2} value={step.description} onChange={(event) => { setStep({ ...step, description: event.target.value }); }} />
            )}
          </Field>
        </Section>
        {step.kind === "tool" ? <ToolStepFields step={step} options={options} check={check} onChange={setStep} /> : null}
        {step.kind === "agent" ? (
          <AgentStepFields
            step={step}
            prompt={prompt}
            options={options}
            check={check}
            onChange={changeAgentStep}
          />
        ) : null}
        {step.kind === "human" ? <HumanStepFields step={step} options={options} check={check} onChange={setStep} /> : null}
      </div>
      <div className="space-y-4">
        {/* The stored file holds the step's own fields; the item content wraps them. */}
        <SimilarItemsPanel projectId={projectId} kind="step" name={step.name} description={step.description} excludeItemId={base?.itemId} />
        <DefinitionPanel content={step} base={base?.definition ?? null} check={check} />
        <AddToChangeSet
          ref={connectSaver}
          projectId={projectId}
          defaultTitle={t(base === null ? "authoring.step.addTitle" : "authoring.step.editTitle", { name: step.name.trim() || t("authoring.step.unnamed") })}
          commits={commits}
          blockedBy={blockedBy}
          onAdded={added}
          notice={<p className={FORM_HELP_TEXT_CLASS}>{t(base === null ? "authoring.step.placeNotice" : "authoring.step.versionNotice")}</p>}
        />
      </div>
      {asking ? <AskTheAgentDialog projectId={projectId} subject={{ kind: "draft", itemKind: "step", name: step.name, draft: content }} onClose={() => { setAsking(false); }} /> : null}
    </div>
  );
}
