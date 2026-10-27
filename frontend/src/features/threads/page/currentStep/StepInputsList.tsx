import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { ItemKind } from "../../../../api/content/reviewDecoders";
import { LibraryPicker } from "../../../search";
import Chip from "../../../../ui/feedback/Chip";
import { FORM_COMPACT_CONTROL_CLASS } from "../../../../ui/styles/formStyles";
import { useThreadContext } from "../threadPageContext";
import type { InputSource, StepInput } from "./stepInputs";

/** A run's own value for a scalar step setting or an item input (ADR-0032 D4: "Changed for this run"). */
export type RunValues = Readonly<Record<string, string | number | boolean>>;

interface StepInputsListProps {
  inputs: readonly StepInput[];
  /** Values changed for this run; `null` where the step's settings can't be changed here. */
  runValues: RunValues | null;
  onRunValuesChange: (values: RunValues) => void;
}

/**
 * The current step's inputs (F33, R-5): each with its label, kinds, whether it is required,
 * and where its value comes from. A scalar step setting can be changed for this run, and an
 * item input nothing fills takes an item chosen with the library picker (F38); the change
 * shows as such and resets. Input values on step runs are ADR-0032's, built provisionally,
 * awaiting acceptance.
 */
export default function StepInputsList({ inputs, runValues, onRunValuesChange }: StepInputsListProps) {
  const { t } = useTranslation();
  const { overview } = useThreadContext();
  // The names of the items chosen here, by reference: a run value holds only the reference.
  const [chosenNames, setChosenNames] = useState<Readonly<Record<string, string>>>({});
  if (inputs.length === 0) {
    return null;
  }
  // Required inputs first (R-5).
  const ordered = [...inputs.filter((input) => input.required), ...inputs.filter((input) => !input.required)];
  return (
    <dl className="grid grid-cols-[minmax(0,1fr)_minmax(0,2fr)] gap-x-3 gap-y-1.5 text-sm">
      {ordered.map((input) => {
        const changed = runValues?.[input.name];
        return (
          <div key={input.name} className="contents">
            <dt className="min-w-0 break-words">
              {input.name}
              <span className="app-text-muted text-xs">
                {" · "}
                {input.required ? t("threads.current.inputs.required") : t("threads.current.inputs.optional")}
                {input.kinds.length === 0 ? null : ` · ${input.kinds.join(t("threads.current.inputs.or"))}`}
              </span>
            </dt>
            <dd className="flex min-w-0 flex-wrap items-center gap-2">
              {input.source.kind === "stepSetting" && runValues !== null && isScalar(input.source.value) ? (
                <ScalarValue
                  name={input.name}
                  value={changed ?? input.source.value}
                  onChange={(value) => { onRunValuesChange({ ...runValues, [input.name]: value }); }}
                />
              ) : null}
              {runValues !== null && takesItem(input) ? (
                <LibraryPicker
                  projectId={overview.projectId}
                  kinds={ANY_KIND}
                  buttonLabel={typeof changed === "string" ? (chosenNames[changed] ?? changed) : t("threads.current.inputs.choose")}
                  buttonAccessibleName={t("threads.current.inputs.chooseFor", { name: input.name })}
                  searchLabel={t("threads.current.inputs.chooseSearch")}
                  onPick={(item) => {
                    setChosenNames({ ...chosenNames, [item.reference]: item.name });
                    onRunValuesChange({ ...runValues, [input.name]: item.reference });
                  }}
                />
              ) : null}
              {changed === undefined ? (
                <SourceLabel source={input.source} />
              ) : (
                <>
                  <Chip tone="info" size="compact">{t("threads.current.inputs.changed")}</Chip>
                  <button
                    type="button"
                    className="app-link text-xs"
                    onClick={() => {
                      const { [input.name]: _reset, ...rest } = runValues ?? {};
                      onRunValuesChange(rest);
                    }}
                  >
                    {t("threads.current.inputs.reset")}
                  </button>
                </>
              )}
            </dd>
          </div>
        );
      })}
    </dl>
  );
}

function SourceLabel({ source }: { source: InputSource }) {
  const { t } = useTranslation();
  const { stepName } = useThreadContext();
  switch (source.kind) {
    case "result":
      return <span>{t("threads.current.sources.result", { step: stepName(source.fromStep), part: source.part })}</span>;
    case "noResult":
      return <Chip tone="warning" size="compact">{t("threads.current.sources.noResult", { step: stepName(source.fromStep) })}</Chip>;
    case "document":
      return <span>{t("threads.current.sources.document")}</span>;
    case "project":
      return <span>{t("threads.current.sources.project")}</span>;
    case "stepSetting":
      return <span className="app-text-muted text-xs">{t("threads.current.sources.stepSetting")}</span>;
    case "missing":
      return <Chip tone="warning" size="compact">{t("threads.current.sources.missing")}</Chip>;
    case "notSet":
      return <span className="app-text-muted">{t("threads.current.sources.notSet")}</span>;
  }
}

/** The library picker serves every item kind: a slot names its value kind, not the item's. */
const ANY_KIND: readonly ItemKind[] = [];

/** An input that takes one library item and that nothing else fills (ADR-0032 D1 `item`). */
function takesItem(input: StepInput): boolean {
  return input.kinds.includes("item") && (input.source.kind === "missing" || input.source.kind === "notSet");
}

function isScalar(value: unknown): value is string | number | boolean {
  return typeof value === "string" || typeof value === "number" || typeof value === "boolean";
}

function ScalarValue({ name, value, onChange }: { name: string; value: string | number | boolean; onChange: (value: string | number | boolean) => void }) {
  if (typeof value === "boolean") {
    return <input type="checkbox" aria-label={name} checked={value} onChange={(event) => { onChange(event.target.checked); }} />;
  }
  return (
    <input
      aria-label={name}
      className={`${FORM_COMPACT_CONTROL_CLASS} w-40`}
      type={typeof value === "number" ? "number" : "text"}
      value={value}
      onChange={(event) => { onChange(typeof value === "number" ? Number(event.target.value) : event.target.value); }}
    />
  );
}
