import { useTranslation } from "react-i18next";
import type { PlannedInput } from "../../../api/content/stepPlans";
import Chip from "../../../ui/feedback/Chip";
import type { ChipTone } from "../../../ui/styles/chipStyles";
import { sourceNote, sourceText, type StepNameOf } from "./planText";
import ValueEditor from "./ValueEditor";

/** Values a person gave here, by the key each is sent under. */
export type GivenValues = Readonly<Record<string, unknown>>;

const SOURCE_TONE: Partial<Record<PlannedInput["source"], ChipTone>> = { missing: "warning", wired_pending: "info" };

interface PlannedInputsListProps<Input extends PlannedInput> {
  inputs: readonly Input[];
  stepName: StepNameOf;
  /** Values given here; `null` where none can be given. */
  values: GivenValues | null;
  onChange: (values: GivenValues) => void;
  /** The key a value for the input is sent under: its name for a step run, a name or a destination at a start. */
  keyOf?: (input: Input) => string;
}

/**
 * A step's inputs as module B planned them (ADR-0032 D4, D7; Johannes, 27 Oct, point 8): each
 * with its label, whether it is required, its kinds and where its value comes from, such as
 * "Filled by ‹step› when it runs". An input a value can fill, and that no step or the Thread
 * fills, can be given one here; the change shows as such and resets. Required ones first (R-5).
 */
export default function PlannedInputsList<Input extends PlannedInput>({ inputs, stepName, values, onChange, keyOf = (input) => input.name }: PlannedInputsListProps<Input>) {
  const { t } = useTranslation();
  if (inputs.length === 0) return null;
  const ordered = [...inputs.filter((input) => input.required), ...inputs.filter((input) => !input.required)];
  return (
    <dl className="grid grid-cols-[minmax(0,1fr)_minmax(0,2fr)] gap-x-3 gap-y-1.5 text-sm">
      {ordered.map((input) => {
        const key = keyOf(input);
        const given = values?.[key];
        const editable = values !== null && input.takesValue && !FILLED_ELSEWHERE.has(input.source);
        const note = given === undefined ? sourceNote(input, t, stepName) : null;
        return (
          <div key={key} className="contents">
            <dt className="min-w-0 break-words" title={input.description || undefined}>
              {input.label}
              <span className="app-text-muted text-xs">
                {" · "}
                {input.required ? t("threads.current.inputs.required") : t("threads.current.inputs.optional")}
                {input.kinds.length === 0 ? null : ` · ${input.kinds.join(t("threads.current.inputs.or"))}`}
              </span>
            </dt>
            <dd className="min-w-0 space-y-0.5">
              <div className="flex flex-wrap items-center gap-2">
                {editable ? (
                  <ValueEditor label={input.label} kinds={input.kinds} value={given ?? input.value ?? input.default} onChange={(value) => { onChange({ ...values, [key]: value }); }} />
                ) : null}
                {given === undefined ? (
                  <SourceLabel input={input} stepName={stepName} />
                ) : (
                  <>
                    <Chip tone="info" size="compact">{t("threads.current.inputs.changed")}</Chip>
                    <button
                      type="button"
                      className="app-link text-xs"
                      onClick={() => {
                        const { [key]: _reset, ...rest } = values ?? {};
                        onChange(rest);
                      }}
                    >
                      {t("threads.current.inputs.reset")}
                    </button>
                  </>
                )}
              </div>
              {note === null ? null : <p className="app-text-muted text-xs">{note}</p>}
            </dd>
          </div>
        );
      })}
    </dl>
  );
}

/** Sources a run's value would override silently: an earlier step's output, the one a step will give, or the Thread's. */
const FILLED_ELSEWHERE: ReadonlySet<PlannedInput["source"]> = new Set(["wired_output", "wired_pending", "context"]);

function SourceLabel({ input, stepName }: { input: PlannedInput; stepName: StepNameOf }) {
  const { t } = useTranslation();
  const text = sourceText(input, t, stepName);
  const tone = SOURCE_TONE[input.source];
  return tone === undefined ? <span className="app-text-muted text-xs">{text}</span> : <Chip tone={tone} size="compact">{text}</Chip>;
}
