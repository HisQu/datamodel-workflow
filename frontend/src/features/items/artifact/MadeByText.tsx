import { WorkspaceLink } from "../../../shell/workspace";
import { useTranslation } from "react-i18next";
import type { ItemMadeBy } from "../../../api/content/authoring/processAuthoringApi";
import { appPaths } from "../../../shared/routing/appPaths";
import { parseThreadEntryRef } from "../../../shared/references/threadReferences";
import ItemReferenceName from "../ItemReferenceName";

/** The change set, then the Workflow and the Run that made the version, where recorded; without a Run, a person. */
export default function MadeByText({ madeBy }: { madeBy: ItemMadeBy | null }) {
  const { t } = useTranslation();
  if (madeBy === null) {
    return <p className="app-text-muted text-sm">{t("authoring.artifactPage.noMerge")}</p>;
  }
  return (
    <p className="flex flex-wrap items-center gap-x-2 gap-y-1 text-sm">
      <WorkspaceLink route={appPaths.review(madeBy.changeSetId)} className="app-link underline">
        {t("authoring.artifactPage.changeSet")}
      </WorkspaceLink>
      {madeBy.workflow === null ? (
        madeBy.thread === null ? (
          <span className="app-text-muted">{t("authoring.artifactPage.byPerson")}</span>
        ) : null
      ) : (
        <span>
          {t("authoring.artifactPage.byWorkflow")}{" "}
          <WorkspaceLink route={appPaths.workflow(madeBy.workflow)} className="app-link underline">
            <ItemReferenceName reference={madeBy.workflow} link={false} />
          </WorkspaceLink>
        </span>
      )}
      {madeBy.originEntries.map((origin) => {
        const entry = parseThreadEntryRef(origin);
        return entry === null ? null : (
          <WorkspaceLink
            key={origin}
            route={appPaths.thread(entry.threadId, entry.number)}
            className="app-link underline"
          >
            {t("authoring.artifactPage.threadEntry", { entry: entry.number })}
          </WorkspaceLink>
        );
      })}
      {madeBy.originEntries.length === 0 && madeBy.thread !== null ? (
        <WorkspaceLink route={appPaths.thread(madeBy.thread)} className="app-link underline">
          {t("authoring.artifactPage.thread")}
        </WorkspaceLink>
      ) : null}
    </p>
  );
}
