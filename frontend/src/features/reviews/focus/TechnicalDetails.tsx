import { useTranslation } from "react-i18next";

/** The unit's statements as N-Triples, off by default (`t`), as Daniel's viewer shows
 * "Technische Details" (curation-ui.md CU-3). */
export default function TechnicalDetails({
  added,
  removed,
  addedCount,
  removedCount,
}: {
  added: readonly string[];
  removed: readonly string[];
  addedCount: number;
  removedCount: number;
}) {
  const { t } = useTranslation();
  const lines = [...removed.map((line) => `- ${line}`), ...added.map((line) => `+ ${line}`)];
  const hidden = addedCount + removedCount - lines.length;
  return (
    <section aria-labelledby="unit-technical" className="space-y-1">
      <h4 id="unit-technical" className="app-subsection-title text-sm">{t("reviews.curation.technical")}</h4>
      <pre className="app-code-panel max-h-80 overflow-auto p-2 text-xs">{lines.join("\n") || "—"}</pre>
      {hidden > 0 ? <p className="app-text-muted text-xs">{t("reviews.curation.technicalMore", { count: hidden })}</p> : null}
    </section>
  );
}
