import type { TFunction } from "i18next";
import { useTranslation } from "react-i18next";
import type { ToolEnvironment } from "../../../api/content/itemsApi";
import type { ToolParameter, ToolScript } from "../../../api/content/authoring/processContentDecoders";
import { formatDate } from "../../../shared/formatting/dateTimes";
import { formatDuration } from "../../../shared/formatting/durations";
import Section from "../../../ui/forms/Section";
import { CardMetaLine, InputCard, kindsText } from "../../workflows";

/**
 * What a tool declares, in words a historian reads (P-F): what it takes and gives, the
 * settings a step may give it, the limits of a run and, for Python, the packages its code
 * pins. Inputs, settings and outputs are the input cards a step's inputs use; here their
 * descriptions stay visible, since explaining the tool is the page's job.
 */
export default function ToolDeclaration({ tool, environment }: { tool: ToolScript; environment: ToolEnvironment | null }) {
  const { t, i18n } = useTranslation();
  const megabytes = (value: number) => new Intl.NumberFormat(i18n.language, { style: "unit", unit: "megabyte", unitDisplay: "short" }).format(value);
  const card = (name: string, type: string, need: string | null, description: string | null | undefined) => (
    <InputCard key={name} title={name} facts={{ type, version: null, origin: null, edit: null }} need={need} onEdit={null}>
      {description === null || description === undefined ? null : <CardMetaLine text={description} />}
    </InputCard>
  );
  return (
    <>
      <Section title={t("authoring.toolPage.takes")}>
        <ul className="grid gap-2 sm:grid-cols-2">
          {Object.entries(tool.inputs).map(([name, input]) => card(name, kindsText(input.accepts, t), t(input.required ? "threads.current.inputs.required" : "threads.current.inputs.optional"), input.description))}
          {Object.entries(tool.parameters).map(([name, parameter]) => card(name, parameterText(parameter, t), null, parameter.description))}
        </ul>
      </Section>
      <Section title={t("authoring.toolPage.gives")}>
        <ul className="grid gap-2 sm:grid-cols-2">{Object.entries(tool.outputs).map(([name, output]) => card(name, kindsText([output.kind], t), null, output.description))}</ul>
      </Section>
      <Section title={t("authoring.toolPage.limits")}>
        <ul className="space-y-1.5 text-sm">
          <li>{t("authoring.toolPage.timeLimit", { duration: formatDuration(tool.limits.timeout_seconds * 1000, i18n.language) })}</li>
          <li>{t("authoring.toolPage.memoryLimit", { size: megabytes(tool.limits.memory_megabytes) })}</li>
          <li>{t("authoring.toolPage.outputLimit", { size: megabytes(tool.limits.output_megabytes) })}</li>
        </ul>
      </Section>
      {environment === null ? null : (
        <Section title={t("authoring.toolPage.packages")}>
          <ul className="space-y-1.5 text-sm">
            <li>{t("authoring.toolPage.python", { version: environment.requires_python.replace(/^==/, "") })}</li>
            {environment.dependencies.map((dependency) => {
              const [name = dependency, version = ""] = dependency.split("==");
              return (
                <li key={dependency} className="flex flex-wrap items-baseline gap-2">
                  <span className="font-mono">{name}</span>
                  <span className="app-text-muted text-xs">{version}</span>
                </li>
              );
            })}
            <li className="app-text-muted text-xs">{t("authoring.toolPage.packagesAsOf", { date: formatDate(environment.exclude_newer, i18n.language) })}</li>
          </ul>
        </Section>
      )}
    </>
  );
}

/** A setting's type in words, with its range or choices and its default. */
function parameterText(parameter: ToolParameter, t: TFunction): string {
  const type = parameter.type === "enum" ? t("authoring.toolPage.settingTypes.enum", { choices: parameter.values.join(", ") }) : t(`authoring.toolPage.settingTypes.${parameter.type}`);
  const range = parameter.type === "integer" || parameter.type === "number" ? rangeText(parameter.minimum ?? null, parameter.maximum ?? null, t) : null;
  const pattern = parameter.type === "string" && parameter.pattern !== undefined && parameter.pattern !== null ? t("authoring.toolPage.settingPattern", { pattern: parameter.pattern }) : null;
  const fallback = parameter.default === null || parameter.default === undefined ? null : t("authoring.toolPage.settingDefault", { value: defaultText(parameter.default, t) });
  return [type, range, pattern, fallback].filter((part) => part !== null).join(", ");
}

/** A default as the page's language says it: yes or no for a boolean, the value as written otherwise. */
function defaultText(value: string | number | boolean, t: TFunction): string {
  return typeof value === "boolean" ? t(value ? "authoring.toolPage.settingYes" : "authoring.toolPage.settingNo") : String(value);
}

function rangeText(minimum: number | null, maximum: number | null, t: TFunction): string | null {
  if (minimum === null && maximum === null) return null;
  if (maximum === null) return t("authoring.toolPage.atLeast", { minimum });
  if (minimum === null) return t("authoring.toolPage.atMost", { maximum });
  return t("authoring.toolPage.between", { minimum, maximum });
}
