import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import type { Extraction } from "../../../api/knowledgeData/knowledgeDataDecoders";
import { requestBlob } from "../../../api/http/httpClient";
import ErrorNotice from "../../../errors/ErrorNotice";
import { toUiError, type UiError } from "../../../errors/uiError";
import { wholeGraph } from "./aboxViewModel";
import SourceView from "../../../ui/content/source/SourceView";
import AppButton from "../../../ui/buttons/AppButton";

/** The statements' triples as Turtle, as D served them; a recorded result's own graph downloads. */
export default function ABoxTechnicalDetails({
  statements,
  recorded,
}: {
  statements: readonly { readonly triples: readonly string[] }[];
  recorded: Pick<Extraction, "threadId" | "outputEntry"> | null;
}) {
  const { t } = useTranslation();
  const [error, setError] = useState<UiError | null>(null);
  const [busy, setBusy] = useState(false);
  // Written once per statement list, not on each render; mounted while shut, so find in page still reaches it.
  const graph = useMemo(() => wholeGraph(statements), [statements]);
  const download = async () => {
    if (recorded === null) return;
    setBusy(true);
    setError(null);
    try {
      const response = await requestBlob({
        method: "GET",
        path: `/id/extractions/${encodeURIComponent(recorded.threadId)}/${String(recorded.outputEntry)}`,
        resolver: true,
        accept: "application/n-quads",
      });
      const url = URL.createObjectURL(response);
      const link = document.createElement("a");
      link.href = url;
      link.download = `extraction-${String(recorded.outputEntry)}.nq`;
      link.click();
      URL.revokeObjectURL(url);
    } catch (caught) {
      setError(toUiError(caught));
    } finally {
      setBusy(false);
    }
  };
  return (
    <details>
      <summary className="app-link cursor-pointer text-sm">{t("data.abox.technical")}</summary>
      <SourceView label={t("data.abox.technical")} language="turtle" value={graph} className="my-2" />
      {recorded === null ? null : (
        <AppButton
          variant="secondary"
          size="sm"
          disabled={busy}
          onClick={() => {
            void download();
          }}
        >
          {t("data.abox.download")}
        </AppButton>
      )}
      {error === null ? null : <ErrorNotice error={error} />}
    </details>
  );
}
