import { useTranslation } from "react-i18next";
import type { ToolParameter } from "../../../api/content/authoring/processContentDecoders";
import { settingValueText } from "../../items";
import Field from "../../../ui/forms/Field";
import { FORM_COMPACT_CONTROL_CLASS, FORM_SELECT_CLASS } from "../../../ui/styles/formStyles";
import { parameterProblem } from "./stepDefinitions";
import TextArea from "../../../ui/forms/TextArea";

/** One control per declared parameter; empty means the tool's default applies. */
export default function ParameterControl({
  name,
  parameter,
  value,
  onChange,
}: {
  name: string;
  parameter: ToolParameter;
  value: unknown;
  onChange: (value: unknown) => void;
}) {
  const { t } = useTranslation();
  const problem = value === undefined ? null : parameterProblem(parameter, value);
  const defaultText =
    parameter.default === null || parameter.default === undefined
      ? t("authoring.step.parameter.noDefault")
      : settingValueText(parameter.default, t);
  const range =
    parameter.type === "integer" || parameter.type === "number"
      ? `${String(parameter.minimum ?? "")}–${String(parameter.maximum ?? "")}`
      : "";
  return (
    <Field
      layout="inline"
      label={
        <>
          <span className="font-mono">{name}</span>{" "}
          <span className="app-text-muted text-xs">
            {parameter.type} {range} · {t("authoring.step.parameter.default", { value: defaultText })}
          </span>
        </>
      }
      hint={parameter.description ?? undefined}
      errors={
        problem === null ? undefined : (
          <span className="app-error-text text-xs">{t(`authoring.step.parameter.problems.${problem}`)}</span>
        )
      }
    >
      {(control) =>
        parameter.type === "boolean" ? (
          <select
            {...control}
            className={`${FORM_SELECT_CLASS} w-auto`}
            value={typeof value === "boolean" ? String(value) : ""}
            onChange={(event) => {
              onChange(event.target.value === "" ? undefined : event.target.value === "true");
            }}
          >
            <option value="">{t("authoring.step.parameter.useDefault")}</option>
            <option value="true">{settingValueText(true, t)}</option>
            <option value="false">{settingValueText(false, t)}</option>
          </select>
        ) : parameter.type === "enum" ? (
          <select
            {...control}
            className={`${FORM_SELECT_CLASS} w-auto`}
            value={typeof value === "string" ? value : ""}
            onChange={(event) => {
              onChange(event.target.value === "" ? undefined : event.target.value);
            }}
          >
            <option value="">{t("authoring.step.parameter.useDefault")}</option>
            {parameter.values.map((option) => (
              <option key={option} value={option}>
                {option}
              </option>
            ))}
          </select>
        ) : parameter.type === "string" ? (
          <TextArea
            {...control}
            className={FORM_COMPACT_CONTROL_CLASS}
            rows={1}
            singleLine
            aria-invalid={problem !== null}
            placeholder={t("authoring.step.parameter.useDefault")}
            value={typeof value === "string" ? value : ""}
            onChange={(event) => {
              onChange(event.target.value === "" ? undefined : event.target.value);
            }}
          />
        ) : (
          <input
            {...control}
            className={`${FORM_COMPACT_CONTROL_CLASS} w-32`}
            type="number"
            aria-invalid={problem !== null}
            placeholder={t("authoring.step.parameter.useDefault")}
            value={typeof value === "number" || typeof value === "string" ? String(value) : ""}
            onChange={(event) => {
              onChange(event.target.value === "" ? undefined : Number(event.target.value));
            }}
          />
        )
      }
    </Field>
  );
}
