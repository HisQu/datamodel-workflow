import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { readAuthoredItem } from "../../../api/content/authoring/processAuthoringApi";
import type { AgentStepDefinition } from "../../../api/content/authoring/stepDecoders";
import { reportUiError, toUiError } from "../../../errors/uiError";
import { useLoad } from "../../../shared/loading/useLoad";
import { newItemId } from "../../../shared/references/itemIds";
import { FORM_COMPACT_CONTROL_CLASS, FORM_HELP_TEXT_CLASS, FORM_SELECT_CLASS } from "../../../ui/styles/formStyles";
import { itemsOfKind, type AuthoringOptions } from "../draft/authoringOptions";
import FieldProblems from "../draft/FieldProblems";
import type { DefinitionCheck } from "../draft/useDefinitionCheck";
import AgentStepBehaviour from "./AgentStepBehaviour";
import Section from "../../../ui/forms/Section";
import { promptDraftOf, type PromptDraft } from "./promptDraft";
import SourceEditor from "./SourceEditor";
import { placeholderNames, withPlaceholderSource, withPlaceholdersOf } from "./stepDefinitions";
import OptionLabel from "../../../ui/forms/OptionLabel";
import Field from "../../../ui/forms/Field";
import SourceView from "../../../ui/content/source/SourceView";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import EmptyState from "../../../ui/feedback/EmptyState";

interface AgentStepFieldsProps {
  step: AgentStepDefinition;
  prompt: PromptDraft;
  options: AuthoringOptions;
  check: DefinitionCheck;
  onChange: (step: AgentStepDefinition, prompt: PromptDraft) => void;
}

/**
 * An agent step (AU-4): a prompt whose placeholders are each wired to one source, and what
 * the agent may use and must deliver.
 */
export default function AgentStepFields({ step, prompt, options, check, onChange }: AgentStepFieldsProps) {
  const { t } = useTranslation();
  // An existing prompt's placeholders were read when it was chosen; a new one's follow its text.
  const names = prompt.kind === "new" ? placeholderNames(prompt.text) : Object.keys(step.placeholders);
  return (
    <>
      <PromptFields step={step} prompt={prompt} options={options} check={check} onChange={onChange} />
      <Section title={t("authoring.step.agent.placeholders")} hint={t("authoring.step.agent.placeholdersHint")}>
        {names.length === 0 ? <EmptyState size="small">{t("authoring.step.agent.noPlaceholders")}</EmptyState> : null}
        <ul className="space-y-3">
          {names.map((name) => (
            <li key={name} className="space-y-1">
              <p className="font-mono text-sm font-semibold">{`{${name}}`}</p>
              <SourceEditor
                label={`{${name}}`}
                slotName={name}
                source={step.placeholders[name] ?? null}
                slot={(() => {
                  const source = step.placeholders[name];
                  return source?.source === "input" ? (step.inputs[source.input] ?? null) : null;
                })()}
                options={options}
                accepts={null}
                optional={false}
                onChange={(source, slot) => {
                  if (source !== null) {
                    onChange(withPlaceholderSource(step, name, source, slot), prompt);
                  }
                }}
              />
              <FieldProblems check={check} path={`placeholders.${name}`} />
            </li>
          ))}
        </ul>
      </Section>
      <AgentStepBehaviour step={step} names={names} options={options} check={check} onChange={(next) => { onChange(next, prompt); }} />
    </>
  );
}

function PromptFields({ step, prompt, options, check, onChange }: AgentStepFieldsProps) {
  const { t } = useTranslation();
  const prompts = itemsOfKind(options, "prompt");
  const reference = prompt.kind === "existing" ? prompt.reference : "";
  const load = useCallback((signal: AbortSignal) => (reference === "" ? Promise.resolve(null) : readAuthoredItem(reference, signal)), [reference]);
  const { state } = useLoad(load);
  const storedPrompt = state.status === "loaded" && state.value?.content?.kind === "prompt" ? state.value.content.definition : null;
  const shownText = prompt.kind === "new" ? prompt.text : storedPrompt?.text ?? null;

  // Choosing a prompt reads its text, and its placeholders become the step's rows.
  const choosePrompt = (chosen: string) => {
    readAuthoredItem(chosen).then(
      (item) => {
        const text = item.content?.kind === "prompt" ? item.content.definition.text : "";
        onChange(withPlaceholdersOf({ ...step, prompt: chosen }, text), promptDraftOf(chosen));
      },
      (caught: unknown) => {
        reportUiError(toUiError(caught));
        onChange({ ...step, prompt: chosen }, promptDraftOf(chosen));
      },
    );
  };

  return (
    <Section title={t("authoring.step.agent.prompt")} hint={t("authoring.step.agent.promptHint")}>
      <div className="flex flex-wrap gap-4" role="radiogroup" aria-label={t("authoring.step.agent.prompt")}>
        <OptionLabel>
          <input
            type="radio"
            checked={prompt.kind === "existing"}
            disabled={prompts.length === 0}
            onChange={() => {
              const first = prompts[0];
              if (first !== undefined) {
                choosePrompt(first.reference);
              }
            }}
          />
          {t("authoring.step.agent.existingPrompt")}
        </OptionLabel>
        <OptionLabel>
          <input
            type="radio"
            checked={prompt.kind === "new"}
            onChange={() => {
              const text = shownText ?? "";
              onChange(withPlaceholdersOf({ ...step, prompt: "" }, text), { kind: "new", itemId: newItemId(), name: step.name, description: storedPrompt?.description ?? "", text });
            }}
          />
          {t("authoring.step.agent.newPrompt")}
        </OptionLabel>
      </div>
      {prompt.kind === "existing" ? (
        <>
          <select
            className={FORM_SELECT_CLASS}
            aria-label={t("authoring.step.agent.existingPrompt")}
            value={prompt.reference}
            onChange={(event) => {
              choosePrompt(event.target.value);
            }}
          >
            {prompts.some((candidate) => candidate.reference === prompt.reference) ? null : <option value={prompt.reference}>{prompt.reference}</option>}
            {prompts.map((candidate) => <option key={candidate.reference} value={candidate.reference}>{candidate.name}</option>)}
          </select>
          <LoadStatus state={state} loadingLabel={t("authoring.step.agent.loadingPrompt")} compact />
          {shownText === null ? null : <SourceView label={t("authoring.step.agent.promptText")} language="markdown" value={shownText} />}
          <FieldProblems check={check} path="prompt" />
        </>
      ) : (
        <>
          <Field label={t("authoring.step.agent.promptName")}>
            {(control) => (
              <input {...control} className={FORM_COMPACT_CONTROL_CLASS} value={prompt.name} maxLength={200} onChange={(event) => { onChange(step, { ...prompt, name: event.target.value }); }} />
            )}
          </Field>
          <Field label={t("authoring.step.agent.promptDescription")}>
            {(control) => (
              <input {...control} className={FORM_COMPACT_CONTROL_CLASS} value={prompt.description} onChange={(event) => { onChange(step, { ...prompt, description: event.target.value }); }} />
            )}
          </Field>
          <Field label={t("authoring.step.agent.promptText")}>
            {(control) => (
              <textarea
                {...control}
                className={`${FORM_COMPACT_CONTROL_CLASS} font-mono text-xs`}
                rows={10}
                value={prompt.text}
                onChange={(event) => {
                  onChange(withPlaceholdersOf(step, event.target.value), { ...prompt, text: event.target.value });
                }}
              />
            )}
          </Field>
          <p className={FORM_HELP_TEXT_CLASS}>{t("authoring.step.agent.newPromptHint")}</p>
        </>
      )}
    </Section>
  );
}
