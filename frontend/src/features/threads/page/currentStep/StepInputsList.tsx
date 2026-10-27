import { useTranslation } from "react-i18next";
import Chip from "../../../../ui/feedback/Chip";
import { FORM_COMPACT_CONTROL_CLASS } from "../../../../ui/styles/formStyles";
import { useThreadContext } from "../threadPageContext";
import type { InputSource, StepInput } from "./stepInputs";

/** A run's own value for a scalar step setting (ADR-0032 D4: "Changed for this run"). */
export type RunValues = Readonly<Record<string, string | number | boolean>>;

interface StepInputsListProps {
  inputs: readonly StepInput[];
  /** Values changed for this run; `null` where the step's settings can't be changed here. */
  runValues: RunValues | null;
  onRunValuesChange: (values: RunValues) => void;
}

/**
 * The current step's inputs (F33, R-5): each with its label, kinds, whether it is required,
 * and where its value comes from. A scalar step setting can be changed for this run; the
 * change shows as such and resets. Input values on step runs are ADR-0032's, built
 * provisionally, awaiting acceptance.
 */
export default function StepInputsList({ inputs, runValues, onRunValuesChange }: StepInputsListProps) {
  const { t } = useTranslation();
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
