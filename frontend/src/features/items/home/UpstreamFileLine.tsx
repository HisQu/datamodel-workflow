import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { readUpstreamFile } from "../../../api/content/ontologyApi";
import { useLoad } from "../../../shared/loading/useLoad";

/**
 * Where an item that follows a repository file came from: the file and its repository, with a link to the original at
 * the commit the pin names. DMW stores the item in its canonical form (content.md D-9), so its text reads differently from the original;
 * the line says so (Johannes, 16 Dec 20:42: "Yes pls solve it so that the original file is viewable by the link but the
 * dmw functionality under the hood works as expected"). A module's name says no version, so the line says the one its file
 * states, as the module list does (16 Dec 20:42: "the version is not in the filename but in the file itself"). Nothing
 * for an item no pin names, or while the pins can't be read.
 */
export default function UpstreamFileLine({
  projectId,
  itemId,
}: {
  readonly projectId: string;
  readonly itemId: string;
}) {
  const { t } = useTranslation();
  const { state } = useLoad(
    useCallback((signal: AbortSignal) => readUpstreamFile(projectId, itemId, null, signal), [projectId, itemId]),
  );
  if (state.status !== "loaded" || state.value === null) return null;
  const pin = state.value;
  const values = { path: pin.path, repository: pin.repository };
  return (
    <p className="app-text-muted max-w-prose text-xs">
      {pin.release === null ? null : (
        <>
          {t("ontologyViewer.overview.release", { release: pin.release })}
          {" · "}
        </>
      )}
      {t(pin.modified ? "authoring.item.upstreamFileChanged" : "authoring.item.upstreamFile", values)}
      {pin.fileLink === null ? null : (
        <>
          {" "}
          <a className="app-link underline" href={pin.fileLink} target="_blank" rel="noreferrer">
            {t("authoring.item.upstreamOpen")}
          </a>
        </>
      )}
    </p>
  );
}
