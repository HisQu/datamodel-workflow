import React, { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { ApiClient } from "../../api/client";
import { createThreadApi, threadErrorMessage } from "../../threads/api";
import { downloadFile, sanitizeDownloadBaseName } from "../../utils/download";
import AppButton from "../ui/AppButton";

interface Props {
  api: ApiClient;
  ownerId: string;
  threadId: string;
  draftItemId: string;
  revision: number;
}

export default function ThreadDraftProvenance({ api, ownerId, threadId, draftItemId, revision }: Props) {
  const { t } = useTranslation();
  const scope = JSON.stringify([ownerId, threadId, draftItemId, revision]);
  const current = useRef({ api, scope });
  current.current = { api, scope };
  const request = useRef(0);
  const [loading, setLoading] = useState<string | null>(null);
  const [error, setError] = useState<{ scope: string; message: string } | null>(null);

  useEffect(() => {
    request.current += 1;
    setLoading(null);
    setError(null);
    return () => { request.current += 1; };
  }, [api, scope]);

  const download = async () => {
    if (loading === scope) return;
    const serial = ++request.current;
    const isCurrentRequest = () => serial === request.current && current.current.api === api && current.current.scope === scope;
    setLoading(scope);
    setError(null);
    try {
      const result = await createThreadApi(api).draftProvenance(threadId, draftItemId, revision);
      if (!isCurrentRequest()) return;
      if (result.format !== "nt" || typeof result.content !== "string") throw new Error(t("threads.provenanceUnavailable"));
      downloadFile({
        filename: `draft-provenance_${sanitizeDownloadBaseName(threadId)}_${sanitizeDownloadBaseName(draftItemId)}_r${revision}.nt`,
        content: new Blob([result.content], { type: "application/n-triples" }),
      });
    } catch (cause) {
      if (isCurrentRequest())
        setError({ scope, message: threadErrorMessage(cause) || t("threads.provenanceUnavailable") });
    } finally {
      if (isCurrentRequest()) setLoading(null);
    }
  };

  return <div className="threads-draft-provenance">
    <AppButton size="xs" disabled={loading === scope} onClick={() => void download()}>
      {t("threads.downloadProvenance")}</AppButton>
    {error?.scope === scope && <p role="alert" className="threads-error">{error.message}</p>}
  </div>;
}
