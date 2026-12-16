import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { readUpstreamFile } from "../../../api/content/ontologyApi";
import { useLoad } from "../../../shared/loading/useLoad";
import { shortReference } from "../../../shared/references/shortReferences";

/**
 * Where an item that follows a repository file came from: the file, its commit and its repository, with a link to the
 * original. DMW stores the item in its canonical form (content.md D-9), so its text reads differently from the original;
 * the line says so (Johannes, 16 Dec 20:42: "Yes pls solve it so that the original file is viewable by the link but the
 * dmw functionality under the hood works as expected"). Nothing for an item no pin names, or while the pins can't be read.
 */
export default function UpstreamFileLine({ projectId, itemId }: { readonly projectId: string; readonly itemId: string }) {
  const { t } = useTranslation();
  const { state } = useLoad(useCallback((signal: AbortSignal) => readUpstreamFile(projectId, itemId, null, signal), [projectId, itemId]));
  if (state.status !== "loaded" || state.value === null) return null;
  const pin = state.value;
  const values = { path: pin.path, commit: shortReference("gitObject", pin.commit), repository: pin.repository };
  return (
    <p className="app-text-muted max-w-prose text-xs">
      {t(pin.modified ? "authoring.item.upstreamFileChanged" : "authoring.item.upstreamFile", values)}
      {pin.fileLink === null ? null : <>{" "}<a className="app-link underline" href={pin.fileLink} target="_blank" rel="noreferrer">{t("authoring.item.upstreamOpen")}</a></>}
    </p>
  );
}
