import { useTranslation } from "react-i18next";

import { itemKindText } from "../../../api/content/processTermWords";
import type { Review } from "../../../api/content/reviewDecoders";
import { appPaths } from "../../../shared/routing/appPaths";
import { WorkspaceLink } from "../../../shell/workspace";
import Chip from "../../../ui/feedback/Chip";
import { UpstreamChangeLine } from "../page/ReviewFirstLines";

/**
 * What a merged change made, each with the one obvious next step through the links that already exist (14 Dec, a new
 * user's walk: after the merge the page offered nothing to do with the schema just made): a Workflow opens its own page,
 * where a Run starts; any other item opens its page. A removed item made nothing to open. An item it made differ from its
 * upstream file says so here, once it is DMW's own wording (F7); the review said it only where it can't be published.
 */
export default function MergedNow({ review }: { review: Review }) {
  const { t } = useTranslation();
  const made = review.items.filter((item) => item.change !== "removed" && item.newReference !== null);
  if (review.changeSet.state !== "merged" || (made.length === 0 && review.upstreamChanges.length === 0)) return null;
  return (
    <div className="space-y-1 text-sm">
      {made.length === 0 ? null : <p>{t("reviews.lead.mergedNow")}</p>}
      <ul className="space-y-1">
        {made.map((item) => {
          const reference = item.newReference ?? "";
          const workflow = item.kind === "workflow";
          return (
            <li key={item.itemId} className="flex flex-wrap items-center gap-2">
              <Chip>{itemKindText(item.kind, t)}</Chip>
              <span className="font-medium [overflow-wrap:anywhere]">{item.name}</span>
              <WorkspaceLink
                route={workflow ? appPaths.workflow(reference) : appPaths.item(reference)}
                className="app-link underline"
              >
                {workflow ? t("reviews.lead.openToRun") : t("reviews.lead.open")}
              </WorkspaceLink>
            </li>
          );
        })}
        {review.upstreamChanges.map((change) => (
          <li key={change.module} className="[overflow-wrap:anywhere]">
            <UpstreamChangeLine change={change} />
          </li>
        ))}
      </ul>
    </div>
  );
}
