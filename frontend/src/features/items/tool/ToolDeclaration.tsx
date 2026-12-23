import type { TFunction } from "i18next";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { ToolEnvironment, ToolTexts } from "../../../api/content/itemsApi";
import type { ToolParameter, ToolScript } from "../../../api/content/authoring/processContentDecoders";
import { formatDate } from "../../../shared/formatting/dateTimes";
import { formatDuration } from "../../../shared/formatting/durations";
import Section from "../../../ui/forms/Section";
import DefinitionListItem from "../../../ui/layout/DefinitionListItem";
import ExpandableSection from "../../../ui/layout/ExpandableSection";
import { settingValueText } from "./settingWords";
import { CardMetaLine, InputCard, kindsText } from "../../workflows";

/**
 * What a tool declares, in words a historian reads (P-F): what it takes and gives, the
 * settings a step may give it, the limits of a run and, for Python, the packages its code
 * pins, behind a closed fold, since few need them (IM-RULES P-C). Inputs, settings and outputs are the input cards a step's inputs use, each under its
 * label and with its description in the person's language where the tool gives them (the
 * item body's `toolTexts`); here the descriptions stay visible, since explaining the tool is
 * the page's job.
 */
export default function ToolDeclaration({
  tool,
  texts,
  environment,
}: {
  tool: ToolScript;
  texts: ToolTexts | null;
  environment: ToolEnvironment | null;
}) {
  const { t, i18n } = useTranslation();
  const [packagesShown, setPackagesShown] = useState(false);
  const megabytes = (value: number) =>
    new Intl.NumberFormat(i18n.language, { style: "unit", unit: "megabyte", unitDisplay: "short" }).format(value);
  const card = (part: keyof ToolTexts, name: string, type: string, need: string | null) => {
    const text = texts?.[part][name];
    const description = text?.description ?? null;
    return (
      <InputCard
        key={name}
        title={text?.label ?? name}
        facts={{ type, version: null, origin: null, edit: null }}
        need={need}
        onEdit={null}
      >
        {description === null ? null : <CardMetaLine text={description} />}
      </InputCard>
    );
  };
  return (
    <>
      <Section title={t("authoring.toolPage.takes")}>
        <ul className="grid gap-2 sm:grid-cols-2">
          {Object.entries(tool.inputs).map(([name, input]) =>
            card(
              "inputs",
              name,
              kindsText(input.accepts, t),
              t(input.required ? "threads.current.inputs.required" : "threads.current.inputs.optional"),
            ),
          )}
          {Object.entries(tool.parameters).map(([name, parameter]) =>
            card("settings", name, parameterText(parameter, t), null),
          )}
        </ul>
      </Section>
      <Section title={t("authoring.toolPage.gives")}>
        <ul className="grid gap-2 sm:grid-cols-2">
          {Object.entries(tool.outputs).map(([name, output]) =>
            card("outputs", name, kindsText([output.kind], t), null),
          )}
        </ul>
      </Section>
      <Section title={t("authoring.toolPage.limits")}>
        <ul className="space-y-1.5 text-sm">
          <li>
            {t("authoring.toolPage.timeLimit", {
              duration: formatDuration(tool.limits.timeout_seconds * 1000, i18n.language),
            })}
          </li>
          <li>{t("authoring.toolPage.memoryLimit", { size: megabytes(tool.limits.memory_megabytes) })}</li>
          <li>{t("authoring.toolPage.outputLimit", { size: megabytes(tool.limits.output_megabytes) })}</li>
        </ul>
      </Section>
      {environment === null ? null : (
        <ExpandableSection
          title={t("authoring.toolPage.packages", { count: environment.dependencies.length })}
          expanded={packagesShown}
          onToggle={() => {
            setPackagesShown((shown) => !shown);
          }}
          bodyClassName="space-y-3"
        >
          <p className="text-sm">
            {t("authoring.toolPage.python", { version: environment.requires_python.replace(/^==/, "") })}
          </p>
          <dl className="space-y-1 text-sm">
            {environment.dependencies.map((dependency) => {
              const [name = dependency, version = ""] = dependency.split("==");
              return (
                <DefinitionListItem key={dependency} term={name}>
                  {version}
                </DefinitionListItem>
              );
            })}
          </dl>
          <p className="app-text-muted text-xs">
            {t("authoring.toolPage.packagesAsOf", { date: formatDate(environment.exclude_newer, i18n.language) })}
          </p>
        </ExpandableSection>
      )}
    </>
  );
}

/** A setting's type in words, with its range or choices and its default. */
function parameterText(parameter: ToolParameter, t: TFunction): string {
  const type =
    parameter.type === "enum"
      ? t("authoring.toolPage.settingTypes.enum", { choices: parameter.values.join(", ") })
      : t(`authoring.toolPage.settingTypes.${parameter.type}`);
  const range =
    parameter.type === "integer" || parameter.type === "number"
      ? rangeText(parameter.minimum ?? null, parameter.maximum ?? null, t)
      : null;
  const pattern =
    parameter.type === "string" && parameter.pattern !== undefined && parameter.pattern !== null
      ? t("authoring.toolPage.settingPattern", { pattern: parameter.pattern })
      : null;
  const fallback =
    parameter.default === null || parameter.default === undefined
      ? null
      : t("authoring.toolPage.settingDefault", { value: settingValueText(parameter.default, t) });
  return [type, range, pattern, fallback].filter((part) => part !== null).join(", ");
}

function rangeText(minimum: number | null, maximum: number | null, t: TFunction): string | null {
  if (minimum === null && maximum === null) return null;
  if (maximum === null) return t("authoring.toolPage.atLeast", { minimum });
  if (minimum === null) return t("authoring.toolPage.atMost", { maximum });
  return t("authoring.toolPage.between", { minimum, maximum });
}
