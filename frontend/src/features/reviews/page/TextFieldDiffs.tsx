import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { getItemVersion, type ItemVersion } from "../../../api/content/itemsApi";
import type { ItemChange } from "../../../api/content/reviewDecoders";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useLoad } from "../../../shared/loading/useLoad";
import { lineDiff } from "../../../shared/text/lineDiff";
import LoadingIndicator from "../../../ui/feedback/LoadingIndicator";
import TextDiff from "../../../ui/content/TextDiff";
import { definitionFieldText } from "../diff/textFields";

/**
 * The changed text fields of a prompt, skill or artifact as line diffs between the previous
 * and the proposed version. An added item diffs against nothing, a removed one to nothing.
 */
export default function TextFieldDiffs({ item, fields }: { item: ItemChange; fields: readonly string[] }) {
  const { t } = useTranslation();
  const load = useCallback(
    (signal: AbortSignal) => Promise.all([readVersion(item.oldReference, signal), readVersion(item.newReference, signal)]),
    [item.oldReference, item.newReference],
  );
  const { state, reload } = useLoad(load);
  if (state.status === "loading") {
    return <LoadingIndicator label={t("reviews.item.loadingText")} />;
  }
  if (state.status === "failed") {
    return <ErrorNotice error={state.error} onRetry={reload} compact={true} />;
  }
  const [oldVersion, newVersion] = state.value;
  return (
    <div className="space-y-2">
      {fields.map((field) => {
        const label = t(`reviews.item.textFields.${field}`);
        return (
          <div key={field}>
            <h4 className="app-subsection-title text-sm">{label}</h4>
            <TextDiff
              label={label}
              lines={lineDiff(definitionFieldText(oldVersion?.definition ?? null, field), definitionFieldText(newVersion?.definition ?? null, field))}
            />
          </div>
        );
      })}
    </div>
  );
}

function readVersion(reference: string | null, signal: AbortSignal): Promise<ItemVersion | null> {
  return reference === null ? Promise.resolve(null) : getItemVersion(reference, signal);
}
