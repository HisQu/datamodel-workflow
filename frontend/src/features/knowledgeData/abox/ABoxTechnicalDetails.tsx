import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { Extraction } from "../../../api/knowledgeData/knowledgeDataDecoders";
import { requestBlob } from "../../../api/http/httpClient";
import ErrorNotice from "../../../errors/ErrorNotice";
import { toUiError, type UiError } from "../../../errors/uiError";
import { wholeGraph } from "./aboxViewModel";

export default function ABoxTechnicalDetails({ extraction }: { extraction: Pick<Extraction, "instanceStatements"> & Partial<Pick<Extraction, "threadId" | "outputEntry">> }) {
  const { t } = useTranslation();
  const [error, setError] = useState<UiError | null>(null);
  const [busy, setBusy] = useState(false);
  const download = async () => {
    if (extraction.threadId === undefined || extraction.outputEntry === undefined) return;
    setBusy(true);
    setError(null);
    try {
      const response = await requestBlob({ method: "GET", path: `/id/extractions/${encodeURIComponent(extraction.threadId)}/${String(extraction.outputEntry)}`, resolver: true, accept: "application/n-quads" });
      const url = URL.createObjectURL(response);
      const link = document.createElement("a");
      link.href = url;
      link.download = `extraction-${extraction.outputEntry}.nq`;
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
      <pre className="my-2 overflow-x-auto text-xs">{wholeGraph(extraction.instanceStatements)}</pre>
      {extraction.threadId === undefined || extraction.outputEntry === undefined ? null : <button type="button" className="app-link text-sm" disabled={busy} onClick={() => { void download(); }}>{t("data.abox.download")}</button>}
      {error === null ? null : <ErrorNotice error={error} />}
    </details>
  );
}
