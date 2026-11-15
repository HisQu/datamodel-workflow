import { useTranslation } from "react-i18next";
import type { TFunction } from "i18next";
import { formatTimeAgo } from "../../../shared/formatting/relativeTimes";
import { WorkspaceLink } from "../../../shell/workspace";
import OptionLabel from "../../../ui/forms/OptionLabel";
import DocumentVersionName from "../../sources/document/DocumentVersionName";
import { namedPerson } from "../../threads/data/namedPerson";
import { useMemberNames, type MemberNames } from "../../threads/data/useMemberNames";
import { withInclusion, type AcceptedChoice } from "../datasets/acceptedResults";
import type { ResultOrigin } from "../datasets/resultOrigin";
import { proposalPath } from "../extractions/proposalPath";

/**
 * The accepted results a release holds (K-5): the newest accepted revision of each lineage
 * is picked by default, so opening the dialog never publishes old and corrected values
 * together (M3-9-C14); an older revision may be picked instead. Each says what it is: its
 * document, its kind and size, who made and who accepted it, and opens in its one view
 * (Johannes, 12 Nov 10:50: "no overview what actually is released there").
 */
export default function AcceptedResultsPicker({
  projectId,
  choices,
  origins,
  overrides,
  onChange,
}: {
  projectId: string;
  choices: readonly AcceptedChoice[];
  origins: ReadonlyMap<string, ResultOrigin>;
  overrides: ReadonlyMap<string, boolean>;
  onChange: (overrides: ReadonlyMap<string, boolean>) => void;
}) {
  const { t, i18n } = useTranslation();
  const people = useMemberNames(projectId);
  if (choices.length === 0) {
    return <p className="app-text-muted text-sm">{t("data.dataset.noAccepted")}</p>;
  }
  return (
    <div className="space-y-2">
      <p className="app-text-muted text-xs">{t("data.dataset.oneRevision")}</p>
      <ul className="max-h-64 space-y-2 overflow-y-auto text-sm">
        {choices.map((choice) => {
          const origin = origins.get(choice.source);
          return (
            <li key={choice.source}>
              <OptionLabel align="start">
                <input
                  type="checkbox"
                  checked={overrides.get(choice.source) ?? choice.defaultIncluded}
                  onChange={(event) => { onChange(withInclusion(choices, overrides, choice, event.target.checked)); }}
                />
                <span>{t(choice.kind === "annotations" ? "data.index.annotations" : "data.index.statements", { count: choice.statements })}</span>
              </OptionLabel>
              <div className="space-y-0.5 pl-6">
                <p className="flex flex-wrap gap-x-2">
                  <DocumentVersionName reference={choice.document} />
                  <WorkspaceLink route={proposalPath(choice.source)} className="app-link text-xs">{t("data.release.openResult")}</WorkspaceLink>
                </p>
                {origin === undefined ? null : <p className="app-text-muted text-xs">{originText(t, people, origin, choice.recordedAt, i18n.resolvedLanguage)}</p>}
                {choice.replaces.length > 0 ? <p className="app-text-muted text-xs">{t("data.dataset.replaces", { sources: choice.replaces.join(", ") })}</p> : null}
                {!choice.defaultIncluded ? <p className="app-text-muted text-xs">{t("data.dataset.earlierRevision")}</p> : null}
              </div>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

/** "Made by an agent step started by Ada, 3 days ago · Accepted by Ben, 2 days ago". */
function originText(t: TFunction, people: MemberNames, origin: ResultOrigin, recordedAt: string, language: string | undefined): string {
  const made = { time: formatTimeAgo(recordedAt, language) };
  const { made: maker, accepted } = origin;
  const madeText =
    maker.by === "agent"
      ? t("data.release.origin.agent", { ...made, ...namedPerson(people, maker.startedBy) })
      : maker.by === "review"
        ? t("data.release.origin.review", { ...made, ...namedPerson(people, maker.reviewer) })
        : t("data.release.origin.carried", { ...made, ...namedPerson(people, maker.curator) });
  const acceptedText = accepted === null ? null : t("data.release.origin.accepted", { time: formatTimeAgo(accepted.at, language), ...namedPerson(people, accepted.curator) });
  return acceptedText === null ? madeText : `${madeText} · ${acceptedText}`;
}
