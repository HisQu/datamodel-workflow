import { useTranslation } from "react-i18next";
import type { TFunction } from "i18next";
import { formatTimeAgo } from "../../../shared/formatting/relativeTimes";
import { appPaths } from "../../../shared/routing/appPaths";
import { WorkspaceLink } from "../../../shell/workspace";
import OptionLabel from "../../../ui/forms/OptionLabel";
import { ItemReferenceName } from "../../items";
import { DocumentVersionName } from "../../sources";
import { namedPerson } from "../../../projects/members/namedPerson";
import { useMemberNames, type MemberNames } from "../../../projects/members/useMemberNames";
import type { ResultOrigin, ResultSummary } from "../datasets/resultSummary";
import { proposalPath } from "../extractions/proposalPath";

/** The chooser's checkbox for a result; left out where the result is only shown. */
export interface ResultSelection {
  readonly checked: boolean;
  readonly onChange: (checked: boolean) => void;
}

/**
 * One accepted result as the release shows it, the same in the chooser, the review and the
 * finished Run (the orchestrator, 16 Nov: the last look before "under your name"): its size,
 * its document and the result, each opening; who made and who accepted it; and the process
 * schema and Run it came from.
 */
export default function ResultSummaryView({
  projectId,
  summary,
  select,
}: {
  projectId: string;
  summary: ResultSummary;
  select?: ResultSelection;
}) {
  const { t, i18n } = useTranslation();
  const people = useMemberNames(projectId);
  const size = t(summary.kind === "annotations" ? "data.index.annotations" : "data.index.statements", {
    count: summary.statements,
  });
  return (
    <div className="space-y-0.5">
      {select === undefined ? (
        <p>{size}</p>
      ) : (
        <OptionLabel align="start">
          <input
            type="checkbox"
            checked={select.checked}
            onChange={(event) => {
              select.onChange(event.target.checked);
            }}
          />
          <span>{size}</span>
        </OptionLabel>
      )}
      <div className={select === undefined ? "space-y-0.5" : "space-y-0.5 pl-6"}>
        <p className="flex flex-wrap gap-x-2">
          <DocumentVersionName reference={summary.document} />
          <WorkspaceLink route={proposalPath(summary.source)} className="app-link text-xs">
            {t("data.release.openResult")}
          </WorkspaceLink>
        </p>
        <p className="app-text-muted text-xs">
          {originText(t, people, summary.origin, summary.recordedAt, i18n.resolvedLanguage)}
        </p>
        <p className="app-text-muted flex flex-wrap gap-x-1 text-xs">
          {summary.processSchema === null ? null : (
            <>
              <span>{t("data.release.origin.processSchema")}</span>
              <ItemReferenceName reference={summary.processSchema} showVersion={false} />
              <span aria-hidden="true">·</span>
            </>
          )}
          <WorkspaceLink route={appPaths.thread(summary.run)} className="app-link">
            {t("data.release.origin.run")}
          </WorkspaceLink>
        </p>
      </div>
    </div>
  );
}

/** "Made by an agent step started by Ada, 3 days ago · Accepted by Ben, 2 days ago". */
function originText(
  t: TFunction,
  people: MemberNames,
  origin: ResultOrigin,
  recordedAt: string,
  language: string | undefined,
): string {
  const made = { time: formatTimeAgo(recordedAt, language) };
  const { made: maker, accepted } = origin;
  const madeText =
    maker.by === "agent"
      ? t("data.release.origin.agent", { ...made, ...namedPerson(people, maker.startedBy) })
      : maker.by === "review"
        ? t("data.release.origin.review", { ...made, ...namedPerson(people, maker.reviewer) })
        : t("data.release.origin.carried", { ...made, ...namedPerson(people, maker.curator) });
  const acceptedText =
    accepted === null
      ? null
      : t("data.release.origin.accepted", {
          time: formatTimeAgo(accepted.at, language),
          ...namedPerson(people, accepted.curator),
        });
  return acceptedText === null ? madeText : `${madeText} · ${acceptedText}`;
}
