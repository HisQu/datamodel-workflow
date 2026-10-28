import { useTranslation } from "react-i18next";
import ReferenceDisplay from "../../../ui/content/ReferenceDisplay";
import { Link } from "react-router";
import type { TermUsage } from "../../../api/content/ontologyApi";
import { ITEM_KINDS } from "../../../api/content/reviewDecoders";
import { appPaths } from "../../../shared/routing/appPaths";
import { itemKindText } from "../../workflows/inputCards/typeWords";

/**
 * Where the term is used at this version: shapes, competency questions, examples, label
 * lists, other modules, and steps or Workflows through what they pin (the same reading
 * as the review's conflict check). Each entry opens the exact item version.
 */
export default function TermUsageList({ usage }: { usage: readonly TermUsage[] }) {
  const { t } = useTranslation();
  if (usage.length === 0) {
    return <p className="app-text-muted text-sm">{t("ontologyViewer.usage.none")}</p>;
  }
  return (
    <div className="space-y-2">
      {ITEM_KINDS.map((kind) => {
        const ofKind = usage.filter((entry) => entry.kind === kind);
        if (ofKind.length === 0) {
          return null;
        }
        return (
          <div key={kind}>
            <p className="app-label text-xs">{itemKindText(kind, t)}</p>
            <ul className="space-y-0.5">
              {ofKind.map((entry) => (
                <li key={entry.reference} className="text-sm">
                  <Link className="app-action-link" to={appPaths.item(entry.reference)} title={entry.reference}>
                    {entry.name}
                  </Link>
                  {entry.via !== null ? (
                    <span className="app-text-muted ml-2 text-xs">
                      {t("ontologyViewer.usage.via")}{" "}
                      <ReferenceDisplay kind="itemId" value={entry.via} href={appPaths.item(entry.via)} copy={false} />
                    </span>
                  ) : null}
                </li>
              ))}
            </ul>
          </div>
        );
      })}
    </div>
  );
}
