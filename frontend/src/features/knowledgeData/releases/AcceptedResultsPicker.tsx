import { useTranslation } from "react-i18next";
import { withInclusion, type AcceptedChoice } from "../datasets/acceptedResults";
import type { ResultSummary } from "../datasets/resultSummary";
import ResultSummaryView from "./ResultSummaryView";

/**
 * The accepted results a release holds (K-5): the newest accepted revision of each lineage
 * is picked by default, so opening the dialog never publishes old and corrected values
 * together (M3-9-C14); an older revision may be picked instead. Each says what it is, as
 * `ResultSummaryView` shows it wherever the release lists it (Johannes, 12 Nov 10:50: "no
 * overview what actually is released there").
 */
export default function AcceptedResultsPicker({
  projectId,
  choices,
  summaries,
  overrides,
  onChange,
}: {
  projectId: string;
  choices: readonly AcceptedChoice[];
  /** What each result is, by its source. */
  summaries: ReadonlyMap<string, ResultSummary>;
  overrides: ReadonlyMap<string, boolean>;
  onChange: (overrides: ReadonlyMap<string, boolean>) => void;
}) {
  const { t } = useTranslation();
  if (choices.length === 0) {
    return <p className="app-text-muted text-sm">{t("data.dataset.noAccepted")}</p>;
  }
  return (
    <div className="space-y-2">
      <p className="app-text-muted text-xs">{t("data.dataset.oneRevision")}</p>
      <ul className="max-h-64 space-y-2 overflow-y-auto text-sm">
        {choices.map((choice) => {
          const summary = summaries.get(choice.source);
          if (summary === undefined) return null;
          const select = {
            checked: overrides.get(choice.source) ?? choice.defaultIncluded,
            onChange: (checked: boolean) => {
              onChange(withInclusion(choices, overrides, choice, checked));
            },
          };
          return (
            <li key={choice.source}>
              <ResultSummaryView projectId={projectId} summary={summary} select={select} />
              <div className="space-y-0.5 pl-6">
                {choice.replaces.length > 0 ? (
                  <p className="app-text-muted text-xs">
                    {t("data.dataset.replaces", { sources: choice.replaces.join(", ") })}
                  </p>
                ) : null}
                {!choice.defaultIncluded ? (
                  <p className="app-text-muted text-xs">{t("data.dataset.earlierRevision")}</p>
                ) : null}
              </div>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
