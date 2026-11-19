import type { TFunction } from "i18next";
import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import type { ToolEnvironment } from "../../../api/content/itemsApi";
import type { ToolParameter, ToolScript } from "../../../api/content/authoring/processContentDecoders";
import { formatDate } from "../../../shared/formatting/dateTimes";
import { formatDuration } from "../../../shared/formatting/durations";
import Chip from "../../../ui/feedback/Chip";
import { kindsText } from "../../workflows";

/**
 * What a tool declares, in words a historian reads (P-F): what it takes and gives, the
 * settings a step may give it, the limits of a run and, for Python, the packages its code
 * pins. Everything here is read from the tool's header and script block; nothing is stored apart.
 */
export default function ToolDeclaration({ tool, environment }: { tool: ToolScript; environment: ToolEnvironment | null }) {
  const { t, i18n } = useTranslation();
  const megabytes = (value: number) => new Intl.NumberFormat(i18n.language, { style: "unit", unit: "megabyte", unitDisplay: "short" }).format(value);
  const parameters = Object.entries(tool.parameters);
  return (
    <>
      <Part title={t("authoring.toolPage.takes")}>
        {Object.entries(tool.inputs).map(([name, input]) => (
          <Line key={name} name={name} kind={kindsText(input.accepts, t)} description={input.description ?? null}>
            <Chip tone={input.required ? "info" : "neutral"}>{input.required ? t("authoring.toolPage.required") : t("authoring.toolPage.optional")}</Chip>
          </Line>
        ))}
        {parameters.map(([name, parameter]) => (
          <Line key={name} name={name} kind={parameterText(parameter, t)} description={parameter.description ?? null}>
            <Chip>{t("authoring.toolPage.setting")}</Chip>
          </Line>
        ))}
      </Part>
      <Part title={t("authoring.toolPage.gives")}>
        {Object.entries(tool.outputs).map(([name, output]) => <Line key={name} name={name} kind={kindsText([output.kind], t)} description={output.description} />)}
      </Part>
      <Part title={t("authoring.toolPage.limits")}>
        <li>{t("authoring.toolPage.timeLimit", { duration: formatDuration(tool.limits.timeout_seconds * 1000, i18n.language) })}</li>
        <li>{t("authoring.toolPage.memoryLimit", { size: megabytes(tool.limits.memory_megabytes) })}</li>
        <li>{t("authoring.toolPage.outputLimit", { size: megabytes(tool.limits.output_megabytes) })}</li>
      </Part>
      {environment === null ? null : (
        <Part title={t("authoring.toolPage.packages")}>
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
        </Part>
      )}
    </>
  );
}

function Part({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="app-card space-y-2 p-3">
      <h3 className="app-title text-base font-semibold">{title}</h3>
      <ul className="space-y-1.5 text-sm">{children}</ul>
    </section>
  );
}

function Line({ name, kind, description, children }: { name: string; kind: string; description: string | null; children?: ReactNode }) {
  return (
    <li>
      <span className="flex flex-wrap items-center gap-2">
        <span className="font-mono">{name}</span>
        <span className="app-text-muted text-xs">{kind}</span>
        {children}
      </span>
      {description === null ? null : <span className="block text-xs">{description}</span>}
    </li>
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
