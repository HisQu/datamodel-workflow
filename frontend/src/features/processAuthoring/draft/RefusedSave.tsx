import { useTranslation } from "react-i18next";
import ErrorNotice from "../../../errors/ErrorNotice";
import type { UiError } from "../../../errors/uiError";
import { appPaths } from "../../../shared/routing/appPaths";
import { useWorkspace } from "../../../shell/workspace";
import AppButton from "../../../ui/buttons/AppButton";

/**
 * A save the server refused. Where it refused because the open change set (`into`) holds another version of the item
 * than the draft was started from (content.md D-17), it says so and leads to that version, its editor saving into the
 * same change set.
 */
export default function RefusedSave({ error, into }: { readonly error: UiError; readonly into: string | null }) {
  const { t } = useTranslation();
  const workspace = useWorkspace();
  const held =
    error.kind === "problem" && error.problem.code === "content_version_conflict"
      ? error.problem.details["current_version"]
      : null;
  if (typeof held !== "string" || into === null) return <ErrorNotice error={error} />;
  return (
    <ErrorNotice
      error={error}
      title={t("authoring.changeSet.held.title")}
      message={t("authoring.changeSet.held.message")}
      actions={
        // Beside the draft, which stays to copy from: in its place, the draft guard would ask to drop it first.
        <AppButton
          variant="primary"
          size="sm"
          onClick={() => {
            workspace.open(appPaths.itemEdit(held, into), { placement: "newTab" });
          }}
        >
          {t("authoring.changeSet.held.open")}
        </AppButton>
      }
    />
  );
}
