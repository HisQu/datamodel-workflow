import { StarIcon as StarredIcon } from "@heroicons/react/20/solid";
import { StarIcon } from "@heroicons/react/24/outline";
import { useTranslation } from "react-i18next";
import { itemIdOf } from "../../../api/content/processDefinitions";
import IconButton from "../../../ui/buttons/IconButton";
import { changePreferences, useUserPreferences } from "../../profile";

/**
 * A Workflow's star (F97, #251): pressed, it keeps the Workflow among the person's favourites,
 * in their own settings, by item, so every version shares it. The same star in every list
 * and on the Workflow's page. It waits until the settings are read; presses while one saves
 * go to the server in their order (the settings store sends one change at a time).
 */
export default function WorkflowStar({ reference, name }: { reference: string; name: string }) {
  const { t } = useTranslation();
  const { preferences, status } = useUserPreferences();
  const item = itemIdOf(reference);
  const favourite = preferences.favouriteWorkflows.has(item);
  return (
    <IconButton
      className="p-0.5"
      label={t(favourite ? "workflows.list.unstar" : "workflows.list.star", { workflow: name })}
      aria-pressed={favourite}
      disabled={status !== "loaded"}
      onClick={(event) => {
        event.preventDefault();
        void changePreferences({ favouriteWorkflow: { workflow: item, favourite: !favourite } });
      }}
    >
      {favourite ? (
        <StarredIcon className="h-4 w-4 text-amber-500" aria-hidden="true" />
      ) : (
        <StarIcon className="h-4 w-4" aria-hidden="true" />
      )}
    </IconButton>
  );
}
