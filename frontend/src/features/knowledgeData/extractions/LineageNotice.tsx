import { WorkspaceLink } from "../../../shell/workspace";
import { useTranslation } from "react-i18next";
import type { Extraction } from "../../../api/knowledgeData/knowledgeDataDecoders";
import { proposalPath } from "./proposalPath";
import { formatTimeAgo } from "../../../shared/formatting/relativeTimes";
import { namedPerson } from "../../../projects/members/namedPerson";
import { useMemberNames } from "../../../projects/members/useMemberNames";

export default function LineageNotice({ extraction }: { extraction: Extraction }) {
  const { t, i18n } = useTranslation();
  const people = useMemberNames(extraction.projectId);
  return (
    <div className="space-y-1 text-sm">
      {extraction.state === "proposed" && extraction.workingStateOf !== null ? (
        <p>{t("data.lineage.workingState", namedPerson(people, extraction.workingStateOf))}</p>
      ) : null}
      {extraction.lineage.pending.map((proposal) => (
        <p key={proposal.source}>
          <WorkspaceLink className="app-link" route={proposalPath(proposal.source)}>
            {t(proposal.newer ? "data.lineage.newer" : "data.lineage.pending", {
              ...namedPerson(people, proposal.by),
              time: formatTimeAgo(proposal.recordedAt, i18n.resolvedLanguage),
            })}
          </WorkspaceLink>
        </p>
      ))}
      {extraction.superseded.length > 0 ? (
        <p>
          {t("data.lineage.closed")}{" "}
          {extraction.superseded.map((source) => (
            <WorkspaceLink key={source} className="app-link mr-2" route={proposalPath(source)}>
              {source}
            </WorkspaceLink>
          ))}
        </p>
      ) : null}
      {extraction.skipped.length > 0 ? (
        <p>{t("data.lineage.skipped", { sources: extraction.skipped.join(", ") })}</p>
      ) : null}
    </div>
  );
}
