import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { CONFLICT_LEVELS, type ConflictFinding, type Review } from "../../../api/content/reviewDecoders";
import { rerunConflictCheck } from "../../../api/content/reviewsApi";
import { appPaths } from "../../../app/appPaths";
import ErrorNotice from "../../../errors/ErrorNotice";
import { chosenProjectPermits, useProjects } from "../../../projects/projectContext";
import { useSubmission } from "../../../shared/state/useSubmission";
import AppButton from "../../../ui/buttons/AppButton";
import { shortName } from "../diff/plainTriples";
import ConflictLevelBadge from "./ConflictLevelBadge";

/**
 * What the change conflicts with (FR-VERSION-5, requirements §6.10), grouped by level,
 * examples first: each finding names the connected item, the term it uses and how that term
 * changed, with links to the item.
 */
export default function ConflictsPanel({
  review,
  onFocusItem,
  onChanged,
}: {
  review: Review;
  onFocusItem: (itemId: string) => void;
  onChanged: () => void;
}) {
  const { t } = useTranslation();
  const projects = useProjects();
  const rerun = useSubmission();
  const check = review.conflictCheck;
  const changedIds = new Set(review.items.map((item) => item.itemId));
  return (
    <section className="app-card space-y-3 p-3" aria-labelledby="review-conflicts">
      <div className="flex flex-wrap items-center gap-2">
        <h3 id="review-conflicts" className="app-title flex-1 text-base font-semibold">{t("reviews.conflicts.title")}</h3>
        {check !== null ? <span className="app-text-muted text-xs">{t("reviews.conflicts.rules", { version: check.rulesVersion })}</span> : null}
        {chosenProjectPermits(projects, "propose_change") ? (
          <AppButton
            size="xs"
            variant="ghost"
            disabled={rerun.state.status === "submitting"}
            onClick={() => {
              rerun.submit(async () => {
                await rerunConflictCheck(review.changeSet.changeSetId);
                onChanged();
              });
            }}
          >
            {t("reviews.conflicts.rerun")}
          </AppButton>
        ) : null}
      </div>
      {rerun.state.status === "failed" ? <ErrorNotice error={rerun.state.error} compact={true} /> : null}
      {check === null ? <p className="app-text-muted text-sm">{t("reviews.conflicts.notRun")}</p> : null}
      {check !== null && check.findings.length === 0 ? <p className="app-text-muted text-sm">{t("reviews.conflicts.none")}</p> : null}
      {check !== null
        ? CONFLICT_LEVELS.map((level) => {
            const findings = check.findings.filter((finding) => finding.level === level);
            return findings.length === 0 ? null : (
              <div key={level} className="space-y-1">
                <h4 className="flex items-center gap-2 text-sm font-semibold">
                  <ConflictLevelBadge level={level} />
                  {t(`reviews.levels.${level}Explained`, { count: check.counts[level] })}
                </h4>
                <ul className="space-y-1">
                  {findings.map((finding, index) => (
                    <FindingRow
                      key={`${finding.item?.itemId ?? "none"}-${finding.term ?? finding.checkId ?? ""}-${String(index)}`}
                      finding={finding}
                      labels={check.termLabels}
                      inChangeSet={finding.item !== null && changedIds.has(finding.item.itemId)}
                      onFocusItem={onFocusItem}
                    />
                  ))}
                </ul>
              </div>
            );
          })
        : null}
    </section>
  );
}

function FindingRow({
  finding,
  labels,
  inChangeSet,
  onFocusItem,
}: {
  finding: ConflictFinding;
  labels: Readonly<Record<string, string>>;
  inChangeSet: boolean;
  onFocusItem: (itemId: string) => void;
}) {
  const { t } = useTranslation();
  const termName = finding.term !== null ? termDisplay(finding.term, labels) : null;
  const changes = finding.termChangeKinds.map((kind) => t(`reviews.termChanges.${kind}`)).join(", ");
  const item = finding.item;
  return (
    <li className="app-surface rounded border px-2 py-1.5 text-sm">
      {item !== null ? (
        <span className="mr-1">
          <span className="app-chip mr-1 px-1.5 py-0.5 text-xs">{t(`reviews.kinds.${item.kind}`)}</span>
          {inChangeSet ? (
            <button type="button" className="app-link font-semibold underline" onClick={() => { onFocusItem(item.itemId); }}>
              {item.name}
            </button>
          ) : (
            <Link to={appPaths.item(item.reference)} className="app-link font-semibold underline">
              {item.name}
            </Link>
          )}
        </span>
      ) : null}
      {finding.kind === "possible_duplicate" ? (
        <span>{finding.message}</span>
      ) : finding.kind === "term_used" ? (
        <span>{t("reviews.conflicts.uses", { term: termName, changes })}</span>
      ) : finding.kind === "unused_term_changed" ? (
        <span>{t("reviews.conflicts.unused", { term: termName, changes })}</span>
      ) : (
        <span>{t("reviews.conflicts.regressed", { check: finding.checkId })}</span>
      )}
      {finding.renamedTo !== null ? (
        <span className="app-text-muted"> {t("reviews.conflicts.renamedTo", { term: termDisplay(finding.renamedTo, labels) })}</span>
      ) : null}
      {finding.via !== null ? (
        <span className="app-text-muted">
          {" "}
          <Link to={appPaths.item(finding.via)} className="app-link underline">{t("reviews.conflicts.via")}</Link>
        </span>
      ) : null}
    </li>
  );
}

/** A term by the end of its IRI, with its label if that says something else. */
function termDisplay(iri: string, labels: Readonly<Record<string, string>>): string {
  const name = shortName(iri);
  const label = labels[iri];
  return label === undefined || label === name ? name : `${name} (“${label}”)`;
}
