import { useTranslation } from "react-i18next";
import type { ModuleUpdate, Review } from "../../../api/content/reviewDecoders";
import { shortReference } from "../../../shared/references/shortReferences";
import { upstreamLink } from "../../sources";
import { nextStep, openMergeDecisions } from "../state/reviewPageState";
import ChangeDependents from "./ChangeDependents";

/**
 * The review's first lines (3 Dec, IM-DATA-MODEL; Johannes, 11:08: "first: What to do here now"): for an upstream import,
 * where it comes from, each module's release before and after, as its file names it, and what depends on the modules;
 * then one sentence on what to do now, from the decisions merge admission leaves (`openMergeDecisions`). A decided review
 * says nothing here.
 */
export default function ReviewFirstLines({ review }: { review: Review }) {
  const { t } = useTranslation();
  if (review.changeSet.state !== "open") return null;
  const decisions = openMergeDecisions(review);
  const sources = [...new Map(review.moduleUpdates.map((update) => [transition(update), update])).values()];
  return (
    <section className="space-y-1 text-sm" aria-label={t("reviews.firstLines.label")}>
      {sources.map((source) => (
        <p key={transition(source)} className="[overflow-wrap:anywhere]">
          <Source update={source} />
        </p>
      ))}
      {review.moduleUpdates.length === 0 ? null : (
        <ul className="space-y-0.5">
          {review.moduleUpdates.map((update) => (
            <li key={update.module} className="[overflow-wrap:anywhere]">
              <span className="font-medium">{update.name}</span>: {release(update.oldRelease, update.oldCommit, t("reviews.firstLines.none"))} →{" "}
              {release(update.newRelease, update.newCommit, "")}
            </li>
          ))}
        </ul>
      )}
      {review.moduleUpdates.length === 0 ? null : <ChangeDependents review={review} />}
      <p className="font-semibold">{t(`reviews.firstLines.next.${nextStep(decisions)}`, { count: decisions.approvals })}</p>
    </section>
  );
}

/** The upstream repository and branch, and the commit before and after. */
function Source({ update }: { update: ModuleUpdate }) {
  const { t } = useTranslation();
  const link = upstreamLink(update.repository);
  const repository = link === null ? update.repository : <a className="app-link underline" href={link.href} target="_blank" rel="noreferrer">{link.label}</a>;
  const commits = `${update.oldCommit === null ? t("reviews.firstLines.none") : shortReference("gitObject", update.oldCommit)} → ${shortReference("gitObject", update.newCommit)}`;
  return (
    <>
      {t("reviews.firstLines.from")} {repository}
      {update.ref === null ? null : <span> · {t("reviews.firstLines.ref", { ref: refs(update) })}</span>}
      <span className="app-text-muted"> · {t("reviews.firstLines.commits", { commits })}</span>
    </>
  );
}

/** Modules share a source line only where their whole pin moves alike: repository, branch and commits. */
function transition(update: ModuleUpdate): string {
  return [update.repository, update.oldRef, update.ref, update.oldCommit, update.newCommit].join(" ");
}

/** The branch it follows, and the one it followed before where the import switches it. */
function refs(update: ModuleUpdate): string {
  return update.oldRef === null || update.oldRef === update.ref ? (update.ref ?? "") : `${update.oldRef} → ${update.ref ?? ""}`;
}

/** A module's release as its file names it, else its commit. */
function release(name: string | null, commit: string | null, none: string): string {
  if (name !== null) return name;
  return commit === null ? none : shortReference("gitObject", commit);
}
