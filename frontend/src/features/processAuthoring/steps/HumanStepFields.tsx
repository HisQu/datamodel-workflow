import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { HumanStepDefinition } from "../../../api/content/authoring/stepDecoders";
import type { ValueKind } from "../../../api/content/authoring/selectorDecoders";
import AppButton from "../../../ui/buttons/AppButton";
import { FORM_COMPACT_CONTROL_CLASS, FORM_HELP_TEXT_CLASS, FORM_OPTION_ROW_CLASS, FORM_SELECT_CLASS } from "../../../ui/styles/formStyles";
import type { AuthoringOptions } from "../draft/authoringOptions";
import FieldProblems from "../draft/FieldProblems";
import type { DefinitionCheck } from "../draft/useDefinitionCheck";
import MarkdownField from "../shared/MarkdownField";
import FormSection from "./FormSection";
import { KEY_NAME_PATTERN, withHumanInput } from "./stepDefinitions";
import { NESTED_OPTIONS_CLASS, WIDE_CONTROL_ROW_CLASS } from "../shared/authoringStyles";

interface HumanStepFieldsProps {
  step: HumanStepDefinition;
  options: AuthoringOptions;
  check: DefinitionCheck;
  onChange: (step: HumanStepDefinition) => void;
}

/** A human step (AU-4): instructions, the inputs shown to the participant, and the answer asked for. */
export default function HumanStepFields({ step, options, check, onChange }: HumanStepFieldsProps) {
  const { t } = useTranslation();
  const catalogue = options.catalogue.status === "loaded" ? options.catalogue.value : null;
  const valueKinds: readonly ValueKind[] = catalogue?.valueKinds ?? [...new Set(Object.values(step.inputs).flatMap((slot) => slot.accepts))];
  const [newInput, setNewInput] = useState("");
  const inputNames = Object.keys(step.inputs);
  const response = step.response;

  return (
    <>
      <FormSection title={t("authoring.step.human.instructions")} hint={t("authoring.step.human.instructionsHint")}>
        <MarkdownField label={t("authoring.step.human.instructions")} value={step.instructions} rows={6} onChange={(instructions) => { onChange({ ...step, instructions }); }} />
        <FieldProblems check={check} path="instructions" />
      </FormSection>
      <FormSection title={t("authoring.step.human.inputs")} hint={t("authoring.step.human.inputsHint")}>
        <ul className="space-y-2">
          {Object.entries(step.inputs).map(([name, slot]) => (
            <li key={name} className={WIDE_CONTROL_ROW_CLASS}>
              <span className="font-mono text-sm font-semibold">{name}</span>
              {valueKinds.map((kind) => (
                <label key={kind} className={FORM_OPTION_ROW_CLASS}>
                  <input
                    type="checkbox"
                    checked={slot.accepts.includes(kind)}
                    onChange={(event) => {
                      const accepts = event.target.checked ? [...slot.accepts, kind] : slot.accepts.filter((accepted) => accepted !== kind);
                      if (accepts.length > 0) {
                        onChange(withHumanInput(step, name, { ...slot, accepts }));
                      }
                    }}
                  />
                  <span className="font-mono">{kind}</span>
                </label>
              ))}
              <label className={FORM_OPTION_ROW_CLASS}>
                <input type="checkbox" checked={slot.required} onChange={(event) => { onChange(withHumanInput(step, name, { ...slot, required: event.target.checked })); }} />
                {t("authoring.source.required")}
              </label>
              <AppButton variant="ghost" size="xs" aria-label={t("authoring.step.human.removeInputNamed", { name })} onClick={() => { onChange(withHumanInput(step, name, null)); }}>
                {t("authoring.step.human.removeInput")}
              </AppButton>
            </li>
          ))}
        </ul>
        <form
          className="flex items-center gap-2"
          onSubmit={(event) => {
            event.preventDefault();
            if (KEY_NAME_PATTERN.test(newInput) && !(newInput in step.inputs)) {
              onChange(withHumanInput(step, newInput, { accepts: [valueKinds[0] ?? "text"], required: true }));
              setNewInput("");
            }
          }}
        >
          <input
            className={`${FORM_COMPACT_CONTROL_CLASS} w-48 font-mono`}
            aria-label={t("authoring.step.human.newInput")}
            placeholder={t("authoring.step.human.newInput")}
            value={newInput}
            onChange={(event) => { setNewInput(event.target.value); }}
          />
          <AppButton type="submit" variant="secondary" size="xs" disabled={!KEY_NAME_PATTERN.test(newInput) || newInput in step.inputs}>
            {t("authoring.step.human.addInput")}
          </AppButton>
        </form>
        <p className={FORM_HELP_TEXT_CLASS}>{t("authoring.step.keyNameHint")}</p>
        <FieldProblems check={check} path="inputs" />
      </FormSection>
      <FormSection title={t("authoring.step.human.response")} hint={t("authoring.step.human.responseHint")}>
        <div className="flex flex-wrap gap-4" role="radiogroup" aria-label={t("authoring.step.human.response")}>
          <label className={FORM_OPTION_ROW_CLASS}>
            <input type="radio" checked={response.kind === "text"} onChange={() => { onChange({ ...step, response: { kind: "text" } }); }} />
            {t("authoring.step.human.responses.text")}
          </label>
          <label className={FORM_OPTION_ROW_CLASS}>
            <input type="radio" checked={response.kind === "choice"} onChange={() => { onChange({ ...step, response: { kind: "choice", options: [{ key: "yes", label: t("authoring.step.human.yes") }, { key: "no", label: t("authoring.step.human.no") }] } }); }} />
            {t("authoring.step.human.responses.choice")}
          </label>
          <label className={FORM_OPTION_ROW_CLASS}>
            <input
              type="radio"
              checked={response.kind === "review_output"}
              disabled={inputNames.length === 0}
              onChange={() => {
                const first = inputNames[0];
                if (first !== undefined) {
                  onChange({ ...step, response: { kind: "review_output", input: first, comment: "optional" } });
                }
              }}
            />
            {t("authoring.step.human.responses.review_output")}
          </label>
        </div>
        {response.kind === "choice" ? (
          <ul className="space-y-1 border-l-2 pl-3">
            {response.options.map((option, index) => (
              <li key={index} className="flex items-center gap-2 text-xs">
                <input
                  className={`${FORM_COMPACT_CONTROL_CLASS} w-32 font-mono`}
                  aria-label={t("authoring.step.human.optionKey")}
                  value={option.key}
                  onChange={(event) => { onChange({ ...step, response: { ...response, options: response.options.map((other, position) => (position === index ? { ...other, key: event.target.value } : other)) } }); }}
                />
                <input
                  className={`${FORM_COMPACT_CONTROL_CLASS} w-64`}
                  aria-label={t("authoring.step.human.optionLabel")}
                  value={option.label}
                  onChange={(event) => { onChange({ ...step, response: { ...response, options: response.options.map((other, position) => (position === index ? { ...other, label: event.target.value } : other)) } }); }}
                />
                <AppButton variant="ghost" size="xs" disabled={response.options.length <= 1} onClick={() => { onChange({ ...step, response: { ...response, options: response.options.filter((_other, position) => position !== index) } }); }}>
                  {t("authoring.step.human.removeOption")}
                </AppButton>
              </li>
            ))}
            <li>
              <AppButton variant="ghost" size="xs" onClick={() => { onChange({ ...step, response: { ...response, options: [...response.options, { key: `option_${String(response.options.length + 1)}`, label: t("authoring.step.human.newOption") }] } }); }}>
                {t("authoring.step.human.addOption")}
              </AppButton>
            </li>
          </ul>
        ) : null}
        {response.kind === "review_output" ? (
          <div className={NESTED_OPTIONS_CLASS}>
            <label className="flex items-center gap-2">
              {t("authoring.step.human.reviewedInput")}
              <select className={`${FORM_SELECT_CLASS} w-auto`} value={response.input} onChange={(event) => { onChange({ ...step, response: { ...response, input: event.target.value } }); }}>
                {inputNames.map((name) => <option key={name} value={name}>{name}</option>)}
              </select>
            </label>
            {(["optional", "required"] as const).map((rule) => (
              <label key={rule} className={FORM_OPTION_ROW_CLASS}>
                <input type="radio" checked={response.comment === rule} onChange={() => { onChange({ ...step, response: { ...response, comment: rule } }); }} />
                {t(`authoring.step.human.comment.${rule}`)}
              </label>
            ))}
          </div>
        ) : null}
        <FieldProblems check={check} path="response" />
      </FormSection>
    </>
  );
}
