import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { RegestAnchor } from "../../../../api/knowledgeData/regestApi";

interface AnchorWarningProps {
  /** Each statement's anchor outcomes, as the server checked them against the pinned text, by statement key. */
  readonly anchors: ReadonlyMap<string, readonly RegestAnchor[]>;
  /** The label each marked statement reads with, by key; a statement without one is no mark and is not counted. */
  readonly labels: ReadonlyMap<string, string>;
  /** Chooses the statement's card and brings it into view. */
  readonly onShow: (key: string) => void;
}

/**
 * One compact warning for marks whose words could not be placed (document-view.md §1, "Diagnostics"; I6): how many,
 * and on demand which, each leading to its card, with the reason. The cards stay where they are; Technical keeps each
 * anchor's offsets and quote.
 */
export default function AnchorWarning({ anchors, labels, onShow }: AnchorWarningProps) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const failed = [...anchors].flatMap(([key, outcomes]) => {
    const label = labels.get(key);
    const reasons = [...new Set(outcomes.map((anchor) => anchor.status).filter((status) => status !== "placed"))];
    return label === undefined || reasons.length === 0 ? [] : [{ key, label, reasons }];
  });
  if (failed.length === 0) return null;
  return (
    <div className="app-notice-warning mb-2 rounded p-2 text-sm" role="status">
      {t("sources.document.regest.unplacedMarks", { count: failed.length })}{" "}
      <button type="button" className="app-link text-xs" aria-expanded={open} onClick={() => { setOpen(!open); }}>
        {t(open ? "sources.document.regest.hideWhich" : "sources.document.regest.showWhich")}
      </button>
      {open ? (
        <ul className="mt-1 space-y-0.5 text-xs">
          {failed.map(({ key, label, reasons }) => (
            <li key={key}>
              <button type="button" className="app-link" onClick={() => { onShow(key); }}>{label}</button>{" "}
              <span className="app-text-muted">{reasons.map((reason) => t(`sources.document.regest.anchorProblems.${reason}`)).join(", ")}</span>
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}

/** The words a statement's anchors recorded, for a card whose words have no place in the text (S1). */
export function RecordedWords({ anchors }: { anchors: readonly RegestAnchor[] }) {
  const quotes = [...new Set(anchors.flatMap((anchor) => (anchor.quote === null || anchor.quote === "" ? [] : [anchor.quote])))];
  if (quotes.length === 0) return null;
  return <p className="app-text-muted text-xs">{quotes.map((quote) => <q key={quote} className="mr-2">{quote}</q>)}</p>;
}
