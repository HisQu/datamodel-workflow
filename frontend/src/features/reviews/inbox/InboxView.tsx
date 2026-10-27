import KnowledgeDataSection from "./KnowledgeDataSection";
import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import type { Inbox, InboxEntry, InboxSection } from "../../../api/content/reviewCollaborationApi";
import { reviewAddress } from "./reviewAddress";
import { formatTimeAgo } from "../../../shared/formatting/relativeTimes";
import { classNames } from "../../../ui/styles/classNames";
import { readableChangeSetTitle } from "../../changeSets/changeSetTitle";
import { useMemberNames, type MemberNames } from "../../threads/data/useMemberNames";
import ReviewStateBadge from "../list/ReviewStateBadge";
import Chip from "../../../ui/feedback/Chip";
import type { ChipTone } from "../../../ui/styles/chipStyles";

const SECTION_ORDER: readonly InboxSection[] = ["waitingForMe", "sentBackToMe", "myOpenProposals", "recentlyMerged"];

/**
 * The review inbox (curation-ui.md CU-10, Q-124), on the Threads page, which is the inbox
 * (ADR-0031 D4): curators inspect and merge; people propose. So it has what waits for my decision (I curate a touched item, or someone asked
 * me), what was sent back to me with comments, my open proposals and what they wait for,
 * and what was merged recently. Each row says why it is here.
 */
export default function InboxView({ projectId, inbox }: { projectId: string; inbox: Inbox }) {
  const { t } = useTranslation();
  const people = useMemberNames(projectId);
  return (
    <div className="space-y-4">
      {SECTION_ORDER.map((section) => (
        <section key={section} className="app-card app-divide-y overflow-hidden" aria-labelledby={`inbox-${section}`}>
          <header className="flex flex-wrap items-baseline gap-x-2 px-3 py-2">
            <h3 id={`inbox-${section}`} className="app-title text-sm font-semibold">
              {t(`reviews.collaboration.inbox.sections.${section}.title`)}
              {" "}
              <span className="app-text-muted ml-1 font-normal">{inbox[section].length + (section === "waitingForMe" ? inbox.knowledgeData.waitingForMe.length : section === "myOpenProposals" ? inbox.knowledgeData.myProposals.length : 0)}</span>
            </h3>
            <p className="app-text-muted text-xs">{t(`reviews.collaboration.inbox.sections.${section}.why`)}</p>
          </header>
          {inbox[section].length === 0 && (section !== "waitingForMe" || inbox.knowledgeData.waitingForMe.length === 0) && (section !== "myOpenProposals" || inbox.knowledgeData.myProposals.length === 0) ? (
            <p className="app-text-muted px-3 py-3 text-sm">{t(`reviews.collaboration.inbox.sections.${section}.empty`)}</p>
          ) : (
            <ul className="app-divide-y">
              {inbox[section].map((entry) => (
                <InboxRow key={entry.review.changeSet.changeSetId} section={section} entry={entry} people={people} />
              ))}
            </ul>
          )}
          {section === "waitingForMe" || section === "myOpenProposals" ? <KnowledgeDataSection projectId={projectId} entries={section === "waitingForMe" ? inbox.knowledgeData.waitingForMe : inbox.knowledgeData.myProposals} /> : null}
        </section>
      ))}
    </div>
  );
}

/** The waiting-for-you section alone, compact, for the Threads sidebar. */
export function WaitingForMe({ projectId, entries, empty }: { projectId: string; entries: readonly InboxEntry[]; empty: ReactNode }) {
  const people = useMemberNames(projectId);
  if (entries.length === 0) {
    return <p className="app-text-muted px-4 py-3 text-sm">{empty}</p>;
  }
  return (
    <ul className="space-y-1 px-2 py-2">
      {entries.map((entry) => (
        <InboxRow key={entry.review.changeSet.changeSetId} section="waitingForMe" entry={entry} people={people} compact={true} />
      ))}
    </ul>
  );
}

function InboxRow({ section, entry, people, compact = false }: { section: InboxSection; entry: InboxEntry; people: MemberNames; compact?: boolean }) {
  const { t, i18n } = useTranslation();
  const changeSet = entry.review.changeSet;
  const ago = (at: string) => formatTimeAgo(at, i18n.resolvedLanguage);
  const merged = changeSet.history.findLast((event) => event.event === "merge");
  const meta = [
    ...(compact ? [] : [people.nameOf(changeSet.openedBy)]),
    section === "recentlyMerged" && merged !== undefined ? t("reviews.collaboration.inbox.mergedAgo", { ago: ago(merged.at) }) : ago(changeSet.openedAt),
    t("reviews.index.items", { count: entry.review.touchedCount }),
  ];
  return (
    <li>
      <Link to={reviewAddress(entry.review)} className={classNames("app-inbox-row block space-y-1", compact ? "app-card p-2" : "px-3 py-2.5")}>
        <span className="flex items-start gap-2">
          <span className="app-title min-w-0 flex-1 text-sm font-semibold">{readableChangeSetTitle(changeSet.title)}</span>
          {compact ? null : <ReviewStateBadge state={changeSet.state} />}
        </span>
        <span className="app-text-muted block text-xs first-letter:uppercase">{meta.join(", ")}</span>
        <Reasons section={section} entry={entry} people={people} compact={compact} />
      </Link>
    </li>
  );
}

/** Why the change set is in this section, in words, worst first. */
function Reasons({ section, entry, people, compact }: { section: InboxSection; entry: InboxEntry; people: MemberNames; compact: boolean }) {
  const { t } = useTranslation();
  const review = entry.review;
  const conflicts = review.conflictCounts?.conflict ?? 0;
  const chips: { readonly text: string; readonly tone: ChipTone }[] = [];
  if (section === "waitingForMe" && entry.toApprove) {
    chips.push({ text: t("reviews.collaboration.inbox.toApprove"), tone: "info" });
  }
  if (conflicts > 0) {
    chips.push({ text: t("reviews.index.conflicts", { count: conflicts }), tone: "danger" });
  }
  if (review.checkStatus === "fail" || review.checkStatus === "cannot_run") {
    chips.push({ text: t(`reviews.collaboration.inbox.checks.${review.checkStatus}`), tone: "warning" });
  }
  if (section === "myOpenProposals") {
    chips.push(
      review.uncoveredCount > 0
        ? { text: t("reviews.collaboration.inbox.waitingApprovals", { count: review.uncoveredCount }), tone: "neutral" }
        : { text: t("reviews.collaboration.inbox.approved"), tone: "success" },
    );
  }
  if (entry.openCandidateCount > 0) {
    chips.push({ text: t("reviews.collaboration.inbox.duplicates", { count: entry.openCandidateCount }), tone: "warning" });
  }
  return (
    <>
      {chips.length > 0 ? (
        <span className="flex flex-wrap gap-1">
          {chips.map((chip) => (
            <Chip key={chip.text} tone={chip.tone}>
              {chip.text}
            </Chip>
          ))}
        </span>
      ) : null}
      {entry.sentBack !== null ? (
        <span className="app-inbox-note block text-xs">
          <span className="font-semibold">{t("reviews.collaboration.inbox.sentBackBy", { name: people.nameOf(entry.sentBack.actor) })}</span> {entry.sentBack.reason}
        </span>
      ) : null}
      {compact
        ? null
        : entry.requests.map((request) => (
            <span key={request.requestId} className="app-inbox-note block text-xs">
              <span className="font-semibold">
                {section === "waitingForMe"
                  ? t("reviews.collaboration.inbox.askedYou", { name: people.nameOf(request.askedBy) })
                  : t("reviews.collaboration.inbox.youAsked", { name: people.nameOf(request.asked) })}
              </span>{" "}
              {request.note}
            </span>
          ))}
      {compact && entry.requests.length > 0 ? (
        <span className="app-text-muted block text-xs">{t("reviews.collaboration.inbox.askedBy", { names: entry.requests.map((request) => people.nameOf(request.askedBy)).join(", ") })}</span>
      ) : null}
    </>
  );
}
