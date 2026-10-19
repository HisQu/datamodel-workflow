import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import type { Review } from "../../../api/content/reviewDecoders";
import { appPaths, entryNumberOfFragment } from "../../../app/appPaths";
import { formatTimeAgo } from "../../../shared/formatting/relativeTimes";
import { useMemberNames } from "../../threads/data/useMemberNames";
import ReviewStateBadge from "../list/ReviewStateBadge";

/** Title, state, who proposed it when, and the Thread entries it was saved from. */
export default function ReviewHeader({ review }: { review: Review }) {
  const { t, i18n } = useTranslation();
  const people = useMemberNames(review.changeSet.projectId);
  const changeSet = review.changeSet;
  return (
    <header className="space-y-1">
      <p className="text-xs">
        <Link to={appPaths.reviews()} className="app-link underline">
          {t("reviews.page.back")}
        </Link>
      </p>
      <div className="flex flex-wrap items-center gap-2">
        <h2 className="app-title flex-1 text-xl font-bold">{changeSet.title}</h2>
        <ReviewStateBadge state={changeSet.state} />
      </div>
      <p className="app-text-muted text-sm">
        {t("reviews.page.proposed", {
          name: people.nameOf(changeSet.openedBy),
          time: formatTimeAgo(changeSet.openedAt, i18n.resolvedLanguage),
        })}{" "}
        · <span className="font-mono text-xs">{review.head.slice(0, 10)}</span>
      </p>
      {changeSet.originThreadEntries.length > 0 ? (
        <p className="app-text-muted text-sm">
          {t("reviews.page.savedFrom")}{" "}
          {changeSet.originThreadEntries.map((reference) => {
            const [threadId = "", fragment = ""] = reference.split("#");
            return (
              <Link key={reference} to={appPaths.thread(threadId, entryNumberOfFragment(fragment))} className="app-link mr-2 underline">
                {t("reviews.page.threadEntry", { number: fragment })}
              </Link>
            );
          })}
        </p>
      ) : null}
    </header>
  );
}
