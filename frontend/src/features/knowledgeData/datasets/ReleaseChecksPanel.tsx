import { useTranslation } from "react-i18next";
import type { MemberCheck, MemberCheckStatus, ReleaseChecks } from "../../../api/knowledgeData/releaseCheckDecoders";
import CheckResultList from "../../reviews/checks/CheckResultList";

const STATUS_CLASS: Readonly<Record<MemberCheckStatus, string>> = {
  pass: "app-chip-success",
  fail: "app-chip-danger",
  cannot_run: "app-chip-warning",
  no_instance_data: "app-chip-info",
};

/**
 * A release's check report (knowledge-data.md, D4): the one model version every member was
 * checked against, each member's result with the checker's reasons, and the consistency
 * checks of the merged release with exactly the rules that ran. The same view for a stored
 * version and for a refused one.
 */
export default function ReleaseChecksPanel({ checks }: { checks: ReleaseChecks }) {
  const { t } = useTranslation();
  return (
    <div className="space-y-2 text-sm">
      <p>
        {t("data.releaseChecks.against")}{" "}
        <span className="break-all font-mono text-xs">{checks.contentVersion}</span>
      </p>
      {checks.shortened ? <p className="app-text-muted text-xs">{t("data.releaseChecks.shortened")}</p> : null}
      <h5 className="app-subsection-title text-xs">{t("data.releaseChecks.members")}</h5>
      <p className="app-text-muted text-xs">
        {checks.shapesChecks.length === 0 ? t("data.releaseChecks.noShapes") : t("data.releaseChecks.shapesRan", { count: checks.shapesChecks.length })}
      </p>
      {checks.shapesChecks.length > 0 ? (
        <ul className="app-text-muted list-disc pl-5 font-mono text-xs">
          {checks.shapesChecks.map((reference) => <li key={reference} className="break-all">{reference}</li>)}
        </ul>
      ) : null}
      <ul className="space-y-2">
        {checks.members.map((member) => (
          <MemberRow key={member.extraction} member={member} contentVersion={checks.contentVersion} />
        ))}
      </ul>
      <h5 className="app-subsection-title text-xs">{t("data.releaseChecks.merged")}</h5>
      <CheckResultList results={checks.consistency} />
      <p className="app-text-muted text-xs">{t("data.releaseChecks.engine", { engine: checks.engine })}</p>
    </div>
  );
}

function MemberRow({ member, contentVersion }: { member: MemberCheck; contentVersion: string }) {
  const { t } = useTranslation();
  const checked = member.status !== "no_instance_data";
  const older = checked && member.writtenAgainst !== null && member.writtenAgainst !== contentVersion;
  const unlisted = checked && member.status !== "pass" && member.problems.length === 0;
  return (
    <li className="flex flex-wrap items-start gap-2">
      <span className={`app-chip ${STATUS_CLASS[member.status]} px-1.5 py-0.5 text-xs`}>{t(`data.releaseChecks.status.${member.status}`)}</span>
      <span className="min-w-0 flex-1 space-y-1">
        <span className="block break-all font-mono text-xs">{member.extraction}</span>
        {older ? <span className="app-text-muted block break-all text-xs">{t("data.releaseChecks.older", { version: member.writtenAgainst })}</span> : null}
        {member.status === "no_instance_data" ? <span className="app-text-muted block text-xs">{t("data.releaseChecks.noInstanceData")}</span> : null}
        {member.problems.length > 0 ? (
          <ul className="list-disc pl-5 text-xs">
            {member.problems.map((problem, index) => (
              // The checker may give the same reason for several statements.
              <li key={`${String(index)}:${problem.reason}`}>
                {problem.statement === null ? problem.reason : t("data.releaseChecks.statementProblem", { number: problem.statement + 1, reason: problem.reason })}
              </li>
            ))}
          </ul>
        ) : null}
        {unlisted ? <span className="app-text-muted block text-xs">{t("data.releaseChecks.unlisted")}</span> : null}
      </span>
    </li>
  );
}
