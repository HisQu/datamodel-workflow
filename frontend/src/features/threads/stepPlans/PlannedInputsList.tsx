import { useState } from "react";
import { useTranslation } from "react-i18next";
import { ITEM_KINDS } from "../../../api/content/reviewDecoders";
import type { PlannedInput } from "../../../api/content/stepPlans";
import { LibraryPicker } from "../../search";
import { typesText } from "../../workflows/graph/nodeText";
import Chip from "../../../ui/feedback/Chip";
import type { ChipTone } from "../../../ui/styles/chipStyles";
import { shownValue, sourceNote, sourceText, type StepNameOf } from "./planText";
import ValueEditor from "./ValueEditor";

/** Values a person gave here, by the key each is sent under. */
export type GivenValues = Readonly<Record<string, unknown>>;

const SOURCE_TONE: Partial<Record<PlannedInput["source"], ChipTone>> = { missing: "warning", wired_pending: "info" };

/** A prefilled value shown, not edited, at most this high before it scrolls. */
export const VALUE_PREVIEW_CLASS = "app-surface-muted app-text max-h-32 overflow-auto whitespace-pre-wrap rounded p-1.5 text-xs";

interface PlannedInputsListProps<Input extends PlannedInput> {
  inputs: readonly Input[];
  stepName: StepNameOf;
  /** Values given here; `null` where none can be given. */
  values: GivenValues | null;
  onChange: (values: GivenValues) => void;
  /** The key a value for the input is sent under: its name for a step run, a name or a destination at a start. */
  keyOf?: (input: Input) => string;
  /** An agent step's prewritten prompt: shown as the first card (F56). */
  prompt?: string | null;
  /** The project whose library an editable `item` input picks from (F38); none where items are not picked, as at a start. */
  pickItemsIn?: string;
}

/**
 * A step's inputs as cards generated from module B's plan (ADR-0032 D4, D7; Johannes, 27 Oct,
 * point 8; F56): each with its label, whether it is required, its kinds, its value prefilled
 * where it has one, and in plain words where that value comes from, such as "Filled by ‹step›
 * when it runs". An input a value can fill, and that no step or the Thread fills, is an
 * editable field; a change shows as such and resets. Where items are picked, an `item` input
 * takes one chosen with the library picker (F38), of any kind, as a slot names its value kind,
 * not the item's; module B plans the reference as given, and the run reads the item it names.
 * Required ones first (R-5).
 */
export default function PlannedInputsList<Input extends PlannedInput>({ inputs, stepName, values, onChange, keyOf = (input) => input.name, prompt = null, pickItemsIn }: PlannedInputsListProps<Input>) {
  const { t } = useTranslation();
  // The names of the items picked here, by reference: a given value holds only the reference.
  const [pickedNames, setPickedNames] = useState<Readonly<Record<string, string>>>({});
  if (inputs.length === 0 && prompt === null) return null;
  const ordered = [...inputs.filter((input) => input.required), ...inputs.filter((input) => !input.required)];
  return (
    <ul className="grid gap-2 sm:grid-cols-2">
      {prompt === null ? null : (
        <li className="app-card min-w-0 space-y-1.5 p-2 text-sm sm:col-span-2">
          <span className="font-medium">{t("threads.plan.prompt.label")}</span>
          <p className={`${VALUE_PREVIEW_CLASS} max-h-48`}>{prompt}</p>
          <p className="app-text-muted text-xs">{t("threads.plan.prompt.source")}</p>
        </li>
      )}
      {ordered.map((input) => {
        const key = keyOf(input);
        const given = values?.[key];
        const editable = values !== null && input.takesValue && !FILLED_ELSEWHERE.has(input.source);
        // Where items are picked, an item input takes the picker; one that also takes another type keeps its field.
        const pickIn = editable && input.takesItem ? pickItemsIn : undefined;
        const note = given === undefined ? sourceNote(input, t, stepName) : null;
        const prefilled = input.value ?? (input.source === "wired_pending" ? null : input.default);
        return (
          <li key={key} className="app-card min-w-0 space-y-1.5 p-2 text-sm">
            <div className="flex flex-wrap items-baseline gap-x-1.5" title={input.description || undefined}>
              <span className="font-medium">{input.label}</span>
              <span className="app-text-muted text-xs">
                {input.required ? t("threads.current.inputs.required") : t("threads.current.inputs.optional")}
                {input.accepts.length === 0 ? null : ` · ${typesText(input.accepts, t)}`}
              </span>
            </div>
            {pickIn !== undefined ? (
              <LibraryPicker
                projectId={pickIn}
                kinds={ITEM_KINDS}
                buttonLabel={typeof given === "string" ? (pickedNames[given] ?? given) : t("threads.current.inputs.choose")}
                buttonAccessibleName={t("threads.current.inputs.chooseFor", { name: input.label })}
                searchLabel={t("threads.current.inputs.chooseSearch")}
                onPick={(item) => {
                  setPickedNames({ ...pickedNames, [item.reference]: item.name });
                  onChange({ ...values, [key]: item.reference });
                }}
              />
            ) : null}
            {editable && !(pickIn !== undefined && input.accepts.length === 1) ? (
              <ValueEditor label={input.label} accepts={input.accepts} value={given ?? prefilled} onChange={(value) => { onChange({ ...values, [key]: value }); }} />
            ) : editable ? null : prefilled === null ? null : typeof prefilled === "boolean" ? (
              <ValueEditor label={input.label} accepts={input.accepts} value={prefilled} disabled={true} onChange={() => undefined} />
            ) : (
              <p className={VALUE_PREVIEW_CLASS}>{shownValue(prefilled)}</p>
            )}
            <div className="flex flex-wrap items-center gap-2 text-xs">
              {given === undefined ? (
                <SourceLabel input={input} stepName={stepName} />
              ) : (
                <>
                  <Chip tone="info" size="compact">{t("threads.current.inputs.changed")}</Chip>
                  <button
                    type="button"
                    className="app-link"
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
          </li>
        );
      })}
    </ul>
  );
}

/** Sources a run's value would override silently: an earlier step's output, the one a step will give, or the Thread's. */
const FILLED_ELSEWHERE: ReadonlySet<PlannedInput["source"]> = new Set(["wired_output", "wired_pending", "context"]);

function SourceLabel({ input, stepName }: { input: PlannedInput; stepName: StepNameOf }) {
  const { t } = useTranslation();
  const text = sourceText(input, t, stepName);
  const tone = SOURCE_TONE[input.source];
  return tone === undefined ? <span className="app-text-muted">{text}</span> : <Chip tone={tone} size="compact">{text}</Chip>;
}
