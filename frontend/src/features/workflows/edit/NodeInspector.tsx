import { useId } from "react";
import { useTranslation } from "react-i18next";
import { kindsText } from "../inputCards/typeWords";
import { Link } from "react-router";
import type { WorkflowContent } from "../../../api/content/authoring/processContentDecoders";
import type { ProcessCatalogue } from "../../../api/content/processDefinitions";
import { appPaths } from "../../../shared/routing/appPaths";
import AppButton from "../../../ui/buttons/AppButton";
import { FORM_SELECT_CLASS } from "../../../ui/styles/formStyles";
import ItemReferenceName from "../../items/ItemReferenceName";
import { isStepUse, referenceOf, type WorkflowDraftAction } from "../model/workflowDraft";
import { bindableSources, type PortCatalogue } from "../model/workflowPorts";
import OptionLabel from "../../../ui/forms/OptionLabel";
import FieldGroup from "../../../ui/forms/FieldGroup";
import Field from "../../../ui/forms/Field";

interface NodeInspectorProps {
  draft: WorkflowContent;
  stepKey: string;
  catalogue: ProcessCatalogue;
  ports: PortCatalogue;
  /** Problems the server or the editor found on this step. */
  problems: readonly string[];
  dispatch: (action: WorkflowDraftAction) => void;
  onEditStep: (reference: string) => void;
  onAskAgent: (reference: string, name: string, kind: "step" | "workflow") => void;
}

const SOURCE_SEPARATOR = ".";

/**
 * The selected step's settings (AU-6 node menu), and the keyboard path for everything the
 * graph does by dragging: role, start, each input's binding, order, edit, ask, remove.
 */
export default function NodeInspector({ draft, stepKey, catalogue, ports, problems, dispatch, onEditStep, onAskAgent }: NodeInspectorProps) {
  const { t } = useTranslation();
  const headingId = useId();
  const index = draft.steps.findIndex((step) => step.key === stepKey);
  const step = draft.steps[index];
  if (step === undefined) {
    return null;
  }
  const reference = referenceOf(step);
  const name = (isStepUse(step) ? catalogue.steps.get(reference)?.name : catalogue.workflows.get(reference)?.name) ?? step.key;
  const inputs = Object.entries(ports.get(reference)?.inputs ?? {});
  const sameRole = draft.steps.filter((candidate) => candidate.role === step.role);
  const position = sameRole.findIndex((candidate) => candidate.key === stepKey);
  const previous = sameRole[position - 1];
  const next = sameRole[position + 1];
  const afterNext = sameRole[position + 2];

  return (
    <section className="app-card space-y-3 p-3" aria-labelledby={headingId}>
      <header className="space-y-0.5">
        <h3 id={headingId} className="app-title text-sm font-semibold">{name}</h3>
        <p className="text-xs">
          {t(isStepUse(step) ? "workflows.edit.stepVersion" : "workflows.edit.workflowVersion")} <ItemReferenceName reference={reference} />
        </p>
        <p className="app-text-muted font-mono text-xs">{t("workflows.edit.key", { key: step.key })}</p>
      </header>
      <Field layout="inline" label={t("workflows.edit.role")}>
        {(control) => (
          <select {...control} className={`${FORM_SELECT_CLASS} w-auto`} value={step.role} onChange={(event) => { dispatch({ type: "setRole", key: stepKey, role: event.target.value === "input" ? "input" : "main" }); }}>
            <option value="main">{t("workflows.edit.roles.main")}</option>
            <option value="input">{t("workflows.edit.roles.input")}</option>
          </select>
        )}
      </Field>
      {isStepUse(step) ? (
        <div className="flex flex-wrap gap-3 text-sm" role="radiogroup" aria-label={t("workflows.edit.start")}>
          <span className="app-label">{t("workflows.edit.start")}</span>
          {(["automatic", "on_request"] as const).map((start) => (
            <OptionLabel key={start}>
              <input type="radio" checked={step.start === start} onChange={() => { dispatch({ type: "setStart", key: stepKey, start }); }} />
              {t(`workflows.edit.starts.${start}`)}
            </OptionLabel>
          ))}
        </div>
      ) : null}
      {isStepUse(step) && inputs.length > 0 ? (
        <FieldGroup legend={t("workflows.edit.inputs")} className="space-y-2">
          {inputs.map(([slot, input]) => {
            const bound = step.input_bindings[slot];
            const offered = bindableSources(draft, ports, stepKey, slot);
            const value = bound === undefined ? "" : `${bound.from_step}${SOURCE_SEPARATOR}${bound.part}`;
            const valid = bound === undefined || offered.some((source) => source.from_step === bound.from_step && source.part === bound.part);
            return (
              <Field
                key={slot}
                label={
                  <>
                    <span className="font-mono font-semibold">{slot}</span> · {kindsText(input.accepts, t)} · {t(input.required ? "workflows.node.port.needs.required" : "workflows.node.port.needs.optional")}
                  </>
                }
                hint={offered.length === 0 && bound === undefined ? t("workflows.edit.noSources") : undefined}
                className="text-xs"
              >
                {(control) => (
                  <select
                    {...control}
                    className={FORM_SELECT_CLASS}
                    aria-invalid={!valid}
                    value={value}
                    onChange={(event) => {
                      const [fromStep = "", part = ""] = event.target.value.split(SOURCE_SEPARATOR);
                      dispatch(event.target.value === "" ? { type: "unbind", key: stepKey, slot } : { type: "bind", key: stepKey, slot, from: { from_step: fromStep, part } });
                    }}
                  >
                    <option value="">{t("workflows.edit.unbound")}</option>
                    {valid ? null : <option value={value}>{t("workflows.edit.invalidBinding", { source: value })}</option>}
                    {offered.map((source) => (
                      <option key={`${source.from_step}.${source.part}`} value={`${source.from_step}${SOURCE_SEPARATOR}${source.part}`}>
                        {source.from_step} · {source.part}
                      </option>
                    ))}
                  </select>
                )}
              </Field>
            );
          })}
        </FieldGroup>
      ) : null}
      {problems.length > 0 ? (
        <ul className="app-error-text space-y-0.5 text-xs">
          {problems.map((problem) => <li key={problem}>{problem}</li>)}
        </ul>
      ) : null}
      <div className="flex flex-wrap gap-1">
        <AppButton variant="ghost" size="xs" disabled={previous === undefined} onClick={() => { dispatch({ type: "move", key: stepKey, before: previous?.key ?? null }); }}>
          {t("workflows.edit.moveEarlier")}
        </AppButton>
        <AppButton variant="ghost" size="xs" disabled={next === undefined} onClick={() => { dispatch({ type: "move", key: stepKey, before: afterNext?.key ?? null }); }}>
          {t("workflows.edit.moveLater")}
        </AppButton>
      </div>
      <div className="flex flex-wrap gap-2">
        {isStepUse(step) ? (
          <AppButton variant="secondary" size="xs" onClick={() => { onEditStep(reference); }}>{t("workflows.edit.editStep")}</AppButton>
        ) : (
          <Link to={appPaths.workflow(reference)} className="app-link text-xs underline">{t("workflows.edit.openSubWorkflow")}</Link>
        )}
        <AppButton variant="secondary" size="xs" onClick={() => { onAskAgent(reference, name, isStepUse(step) ? "step" : "workflow"); }}>{t("authoring.ask.button")}</AppButton>
        <AppButton variant="danger" size="xs" onClick={() => { dispatch({ type: "remove", key: stepKey }); }}>{t("workflows.edit.remove")}</AppButton>
      </div>
    </section>
  );
}
