import { useTranslation } from "react-i18next";
import type { ModuleUpdate, Review, UpstreamChange } from "../../../api/content/reviewDecoders";
import { shortReference } from "../../../shared/references/shortReferences";
import { upstreamLink } from "../../sources";
import ChangeDependents from "./ChangeDependents";
import OlderPins from "./OlderPins";

/**
 * The review's first lines for an upstream import (3 Dec, IM-DATA-MODEL): where it comes from, each module's release
 * before and after, as its file names it, a licence its files now declare otherwise, and what depends on the modules.
 * For any change, the items it changes away from their upstream file that DMW may then not publish; one it may publish
 * is said on the merged card (`MergedNow`, F7: no line that asks nothing of the reviewer). What to
 * do now is the decision bar's sentence (Johannes, 11:08: "first: What to do here now"). A decided review, or a change
 * of neither kind, says nothing here but the items that still run an older version of what it changes (`OlderPins`).
 */
export default function ReviewFirstLines({ review, onChanged }: { review: Review; onChanged: () => void }) {
  const { t } = useTranslation();
  const unpublishable = review.upstreamChanges.filter((change) => !change.shareable);
  if (review.changeSet.state !== "open") return null;
  const olderPins = <OlderPins key={review.head} review={review} onChanged={onChanged} />;
  if (review.moduleUpdates.length === 0 && unpublishable.length === 0) return olderPins;
  const sources = [...new Map(review.moduleUpdates.map((update) => [transition(update), update])).values()];
  return (
    <section className="space-y-1 text-sm" aria-label={t("reviews.firstLines.label")}>
      {sources.map((source) => (
        <p key={transition(source)} className="[overflow-wrap:anywhere]">
          <Source update={source} />
        </p>
      ))}
      {review.moduleUpdates.length === 0 ? null : <ModuleReleases updates={review.moduleUpdates} />}
      {unpublishable.length === 0 ? null : (
        <ul className="space-y-0.5">
          {unpublishable.map((change) => (
            <li key={change.module} className="[overflow-wrap:anywhere]">
              <UpstreamChangeLine change={change} />
            </li>
          ))}
        </ul>
      )}
      {review.moduleUpdates.length === 0 ? null : <ChangeDependents review={review} />}
      {olderPins}
    </section>
  );
}

/** Each module an import moves, with its release before and after as its file names it, and a licence its files now declare otherwise; the review's first lines and an import's dry run (#289) list them alike. */
export function ModuleReleases({ updates }: { updates: readonly ModuleUpdate[] }) {
  const { t } = useTranslation();
  return (
    <ul className="space-y-0.5">
      {updates.map((update) => (
        <li key={update.module} className="[overflow-wrap:anywhere]">
          <span className="font-medium">{update.name}</span>:{" "}
          {release(update.oldRelease, update.oldCommit, t("reviews.firstLines.none"))} →{" "}
          {release(update.newRelease, update.newCommit, "")}
          {update.licence === null || update.licence === update.oldLicence ? null : (
            <span>
              {" "}
              ·{" "}
              {t("reviews.firstLines.licence", {
                licences: update.oldLicence === null ? update.licence : `${update.oldLicence} → ${update.licence}`,
              })}
            </span>
          )}
        </li>
      ))}
    </ul>
  );
}

/** An item the change makes differ from its upstream file, and what that means for publishing it. */
export function UpstreamChangeLine({ change }: { change: UpstreamChange }) {
  const { t } = useTranslation();
  const name = <span className="font-medium">{change.name}</span>;
  const differs =
    change.licence === null
      ? t("reviews.firstLines.upstreamChanged")
      : t("reviews.firstLines.upstreamChangedUnder", { licence: change.licence });
  const permission = change.permission;
  const recorded =
    permission === null
      ? null
      : t("reviews.firstLines.permission", {
          grantedBy: permission.grantedBy,
          date: permission.grantedOn,
          scope: permission.scope,
        });
  if (!change.shareable)
    return (
      <>
        {name} {differs} {t("reviews.firstLines.notPublished")} {recorded}
      </>
    );
  if (permission === null)
    return (
      <>
        {name} {differs}
      </>
    );
  return (
    <>
      {name} {differs} {permission.allowsPublishingChanges ? t("reviews.firstLines.permitted") : null} {recorded}
    </>
  );
}

/** The upstream repository and branch, and the commit before and after. */
function Source({ update }: { update: ModuleUpdate }) {
  const { t } = useTranslation();
  const link = upstreamLink(update.repository);
  const repository =
    link === null ? (
      update.repository
    ) : (
      <a className="app-link underline" href={link.href} target="_blank" rel="noreferrer">
        {link.label}
      </a>
    );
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
  return update.oldRef === null || update.oldRef === update.ref
    ? (update.ref ?? "")
    : `${update.oldRef} → ${update.ref ?? ""}`;
}

/** A module's release as its file names it, else its commit. */
function release(name: string | null, commit: string | null, none: string): string {
  if (name !== null) return name;
  return commit === null ? none : shortReference("gitObject", commit);
}
