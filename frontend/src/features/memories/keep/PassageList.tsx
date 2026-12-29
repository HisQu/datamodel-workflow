import { useTranslation } from "react-i18next";
import { passagePreview } from "../memoryActions";

export interface ListedPassage {
  /** `null` when the passage is not available to the reader. */
  readonly quote: string | null;
  /** The entry it is quoted from, as a number or as its reference. */
  readonly entry: number | string;
}

/**
 * The passages a memory quotes, as the keep preparation and the keep and review steps show
 * them. `full` shows each passage whole, as a review must (an approver confirms exactly what
 * it quotes); otherwise each is shortened to a preview. One that is not available is a plain line in its place.
 */
export default function PassageList({
  passages,
  className = "space-y-2",
  full = false,
}: {
  passages: readonly ListedPassage[];
  className?: string;
  full?: boolean;
}) {
  const { t } = useTranslation();
  return (
    <ul className={className}>
      {passages.map(({ quote, entry }, place) =>
        quote === null ? (
          <li key={place} className="app-text-muted text-sm">
            {t("memories.passageUnavailable")}
          </li>
        ) : (
          <li key={place} className="app-card-muted space-y-1 border-l-4 border-l-[var(--app-accent)] p-2 text-sm">
            <blockquote className="whitespace-pre-wrap">{full ? quote : passagePreview(quote, 400)}</blockquote>
            <p className="app-text-muted text-xs">{t("memories.keep.fromEntry", { number: entry })}</p>
          </li>
        ),
      )}
    </ul>
  );
}
