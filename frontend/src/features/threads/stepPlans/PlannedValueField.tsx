import { useTranslation } from "react-i18next";
import { ITEM_KINDS } from "../../../api/content/reviewDecoders";
import type { PlannedInput } from "../../../api/content/stepPlans";
import ResultPicker from "../../knowledgeData/results/ResultPicker";
import { LibraryPicker } from "../../search";
import { pickViewsOf } from "../../../api/content/typePresentations";
import AnnotationSetPicker from "./AnnotationSetPicker";
import ValueEditor from "./ValueEditor";
import type { PickedIn } from "./valuePicking";

interface PlannedValueFieldProps {
  input: PlannedInput;
  /** The value given or prefilled; `null` or `undefined` for none. */
  value: unknown;
  onChange: (value: unknown) => void;
  pickedIn: PickedIn;
  /** The name of the item an item input holds, where it holds one. */
  itemName: string | null;
}

/**
 * The field that gives one step input a value, by its kind (ADR-0032 D7, D8): an item picked
 * in the library (F38), a recorded result picked among those the person may decide (A8), a
 * reviewed annotation set picked among those on the Run's documents (#230), or else the value typed. A step run, a Run's start and the Workflow editor's defaults (WD-1+3
 * S4-G1) give values with it; module B checks the value against the input's types.
 */
export default function PlannedValueField({ input, value, onChange, pickedIn, itemName }: PlannedValueFieldProps) {
  const { t } = useTranslation();
  const pickIn = input.takesItem ? pickedIn.items : undefined;
  const pickResultIn = pickViewsOf(input.accepts, input.presentations).has("result") ? pickedIn.results : undefined;
  const pickSetFor = input.takesAnnotationSet ? pickedIn.annotationSets : undefined;
  const reference = input.takesItem && typeof value === "string" ? value : null;
  // Beside the library picker, a field only for the types it doesn't pick: an item is never typed (#230).
  const typed =
    pickIn === undefined
      ? input.accepts
      : input.accepts.filter((type) => !pickViewsOf([type], input.presentations).has("library"));
  return (
    <>
      {pickIn === undefined ? null : (
        <LibraryPicker
          projectId={pickIn}
          // The kinds module B says may fill it; a project subtype is checked on the version when the step runs.
          kinds={input.itemKinds.length === 0 ? ITEM_KINDS : input.itemKinds}
          // The item it holds, picked here or prefilled, by name.
          buttonLabel={reference === null ? t("threads.current.inputs.choose") : (itemName ?? reference)}
          buttonAccessibleName={t("threads.current.inputs.chooseFor", { name: input.label })}
          searchLabel={t("threads.current.inputs.chooseSearch")}
          onPick={(picked) => {
            onChange(picked.reference);
          }}
        />
      )}
      {pickResultIn !== undefined ? (
        <ResultPicker
          projectId={pickResultIn}
          label={input.label}
          value={value}
          required={input.required}
          onPick={onChange}
        />
      ) : pickSetFor !== undefined ? (
        <AnnotationSetPicker
          source={pickSetFor}
          label={input.label}
          value={value}
          required={input.required}
          onPick={onChange}
        />
      ) : typed.length === 0 ? null : (
        // An item input that also takes another type keeps a field for that type beside the picker.
        <ValueEditor
          label={input.label}
          accepts={typed}
          presentations={input.presentations}
          domain={input.domain}
          value={value}
          onChange={onChange}
        />
      )}
    </>
  );
}
