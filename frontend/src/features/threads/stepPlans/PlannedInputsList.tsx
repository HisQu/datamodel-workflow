import { useTranslation } from "react-i18next";
import { ITEM_KINDS } from "../../../api/content/reviewDecoders";
import type { PlannedInput } from "../../../api/content/stepPlans";
import ResultPicker from "../../knowledgeData/results/ResultPicker";
import { LibraryPicker } from "../../search";
import InputCard from "../../workflows/inputCards/InputCard";
import { pickViewsOf } from "../../workflows/presentation/resolvePresentation";
import { plannedCardFacts } from "../../workflows/inputCards/inputCardFacts";
import { useItemFacts } from "../../workflows/inputCards/itemFacts";
import { itemTypeText } from "../../workflows/inputCards/typeWords";
import type { ItemAtVersion } from "../prepare";
import Chip from "../../../ui/feedback/Chip";
import type { ChipTone } from "../../../ui/styles/chipStyles";
import { valueText } from "../status/valueText";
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
  /**
   * The project whose library an editable `item` input picks from (F38), and whose items the
   * cards show by class, version and origin (F61); none where items are not picked, as at a start.
   */
  pickItemsIn?: string;
  /** The project whose undecided results an editable recorded-result input picks from (A8). */
  pickResultsIn?: string;
  /** Opens the edit Thread on an item picked here (F51); none where nothing is edited. */
  onEditItem?: ((item: ItemAtVersion) => void) | null;
}

/**
 * A step's inputs as cards generated from module B's plan (ADR-0032 D4, D7; Johannes, 27 Oct,
 * point 8; F56): each with its label, whether it is required, its kinds, its value prefilled
 * where it has one, and in plain words where that value comes from, such as "Filled by ‹step›
 * when it runs". An input a value can fill, and that no step or the Thread fills, is an
 * editable field; a change shows as such and resets. Where items are picked, an `item` input
 * takes one chosen with the library picker (F38), of the kinds module B says may fill it; module B
 * plans the reference as given, and the run reads the item it names and checks its classes.
 * A recorded result is picked among those the person may decide, never typed (A8).
 * Required ones first (R-5).
 */
export default function PlannedInputsList<Input extends PlannedInput>({ inputs, stepName, values, onChange, keyOf = (input) => input.name, prompt = null, pickItemsIn, pickResultsIn, onEditItem = null }: PlannedInputsListProps<Input>) {
  const { t } = useTranslation();
  // An input an earlier step's output fills shows what that step made (`made`), never its default (Sol c1, C1-01).
  const prefilledOf = (input: Input) => (input.made !== null ? null : (input.value ?? (input.source === "wired_pending" ? null : input.default)));
  // The item an item input holds, given here or prefilled: a value holds only its reference.
  const itemReferenceOf = (input: Input): string | null => {
    const held = values?.[keyOf(input)] ?? prefilledOf(input);
    return input.takesItem && typeof held === "string" ? held : null;
  };
  const items = useItemFacts(pickItemsIn, inputs.flatMap((input) => itemReferenceOf(input) ?? []));
  if (inputs.length === 0 && prompt === null) return null;
  const ordered = [...inputs.filter((input) => input.required), ...inputs.filter((input) => !input.required)];
  return (
    <ul className="grid gap-2 sm:grid-cols-2">
      {prompt === null ? null : (
        <InputCard title={t("threads.plan.prompt.label")} facts={{ type: itemTypeText({ kind: "prompt", many: false }, t), version: null, origin: null, edit: null }} onEdit={null} className="sm:col-span-2">
          <p className={`${VALUE_PREVIEW_CLASS} max-h-48`}>{prompt}</p>
          <p className="app-text-muted text-xs">{t("threads.plan.prompt.source")}</p>
        </InputCard>
      )}
      {ordered.map((input) => {
        const key = keyOf(input);
        const given = values?.[key];
        const editable = values !== null && input.takesValue && !FILLED_ELSEWHERE.has(input.source);
        // Where items are picked, an item input takes the picker; one that also takes another type keeps its field.
        const pickIn = editable && input.takesItem ? pickItemsIn : undefined;
        const pickResultIn = editable && pickViewsOf(input.accepts, input.lineages).has("result") ? pickResultsIn : undefined;
        // An input its kind's own picker edits states its need there; the list adds no second one.
        const ownEditor = pickIn !== undefined || pickResultIn !== undefined;
        const note = given === undefined ? sourceNote(input, t, stepName) : null;
        const prefilled = prefilledOf(input);
        const reference = itemReferenceOf(input);
        const item = reference === null ? null : (items.get(reference) ?? null);
        return (
          <InputCard
            key={key}
            title={input.label}
            facts={plannedCardFacts(input, item, t)}
            need={input.required ? t("threads.current.inputs.required") : t("threads.current.inputs.optional")}
            description={input.description}
            onEdit={onEditItem}
          >
            {pickIn !== undefined ? (
              <LibraryPicker
                projectId={pickIn}
                // The kinds module B says may fill it; a project subtype is checked on the version when the step runs.
                kinds={input.itemKinds.length === 0 ? ITEM_KINDS : input.itemKinds}
                // The item it holds, picked here or prefilled, by name.
                buttonLabel={reference === null ? t("threads.current.inputs.choose") : (item?.name ?? reference)}
                buttonAccessibleName={t("threads.current.inputs.chooseFor", { name: input.label })}
                searchLabel={t("threads.current.inputs.chooseSearch")}
                onPick={(picked) => {
                  onChange({ ...values, [key]: picked.reference });
                }}
              />
            ) : null}
            {pickResultIn !== undefined ? (
              <ResultPicker projectId={pickResultIn} label={input.label} value={given ?? prefilled} required={input.required} onPick={(picked) => { onChange({ ...values, [key]: picked }); }} />
            ) : editable && !(pickIn !== undefined && input.accepts.length === 1) ? (
              <ValueEditor label={input.label} accepts={input.accepts} lineages={input.lineages} value={given ?? prefilled} onChange={(value) => { onChange({ ...values, [key]: value }); }} />
            ) : editable ? null : input.made !== null ? (
              // An earlier step's output, read-only, as module C sums it up (WD-4): never an editor's value.
              <p className={VALUE_PREVIEW_CLASS}>{valueText(input.made, t)}</p>
            ) : prefilled === null ? null : typeof prefilled === "boolean" ? (
              <ValueEditor label={input.label} accepts={input.accepts} lineages={input.lineages} value={prefilled} disabled={true} onChange={() => undefined} />
            ) : (
              <p className={VALUE_PREVIEW_CLASS}>{item === null ? shownValue(prefilled) : item.name}</p>
            )}
            <div className="flex flex-wrap items-center gap-2 text-xs">
              {given === undefined ? (
                ownEditor && input.source === "missing" ? null : <SourceLabel input={input} stepName={stepName} />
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
          </InputCard>
        );
      })}
    </ul>
  );
}

/** Sources a run's value would override silently: an earlier step's output, the one a step will give, one an earlier Workflow made (F126), or the Thread's. */
const FILLED_ELSEWHERE: ReadonlySet<PlannedInput["source"]> = new Set(["wired_output", "wired_pending", "carried_output", "context"]);

function SourceLabel({ input, stepName }: { input: PlannedInput; stepName: StepNameOf }) {
  const { t } = useTranslation();
  const text = sourceText(input, t, stepName);
  const tone = SOURCE_TONE[input.source];
  return tone === undefined ? <span className="app-text-muted">{text}</span> : <Chip tone={tone} size="compact">{text}</Chip>;
}
