import { ArrowDownTrayIcon } from "@heroicons/react/24/outline";
import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { decodeProcessItemContent } from "../../../api/content/authoring/processContentDecoders";
import { readItemFile, type ItemVersion } from "../../../api/content/itemsApi";
import { downloadText } from "../../../shared/files/textDownload";
import { useLoad } from "../../../shared/loading/useLoad";
import AppButton from "../../../ui/buttons/AppButton";
import CopyReference from "../../../ui/content/CopyReference";
import SourceView from "../../../ui/content/source/SourceView";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import ToolDeclaration from "./ToolDeclaration";
import { toolFileName, toolLanguage } from "./toolFiles";

/**
 * A tool's page (P-2, IM-WORKFLOW-LISTS "A tool is a script one can read and edit as code"):
 * what it does, what it declares in plain parts, its code as code, and the file as stored
 * behind a fold. All but the file come from the item version the page read.
 */
export default function ToolDetails({ item }: { item: ItemVersion }) {
  const { t } = useTranslation();
  const content = decodeProcessItemContent(item.kind, item.definition);
  if (content?.kind !== "tool") return null;
  const tool = content.definition;
  return (
    <div className="space-y-4">
      <p className="text-sm">{item.description ?? tool.description}</p>
      <ToolDeclaration tool={tool} environment={item.environment ?? null} />
      <section className="app-card space-y-2 p-3">
        <h3 className="app-title text-base font-semibold">{t("authoring.toolPage.code")}</h3>
        <SourceView label={t("authoring.toolPage.codeOf", { tool: tool.name })} language={toolLanguage(tool.runtime)} value={tool.code} presentation="full" maxHeight={720} />
      </section>
      <StoredFile reference={item.reference} fileName={toolFileName(tool.name, tool.runtime)} language={toolLanguage(tool.runtime)} />
    </div>
  );
}

/** The file as stored, header and code, with its download and the version's reference, behind a closed fold (P-F). */
function StoredFile({ reference, fileName, language }: { reference: string; fileName: string; language: ReturnType<typeof toolLanguage> }) {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => readItemFile(reference, signal), [reference]);
  const { state, reload } = useLoad(load);
  return (
    <details className="app-card p-3">
      <summary className="app-title cursor-pointer text-sm font-semibold">{t("authoring.toolPage.storedFile")}</summary>
      {state.status !== "loaded" ? (
        <LoadStatus state={state} loadingLabel={t("authoring.toolPage.loading")} onRetry={reload} />
      ) : (
        <>
          <div className="mt-2 flex items-center justify-end gap-2">
            <CopyReference value={reference} />
            <AppButton size="xs" variant="ghost" onClick={() => { downloadText(fileName, state.value, "text/plain"); }}>
              <ArrowDownTrayIcon className="h-3.5 w-3.5" aria-hidden="true" />
              {t("authoring.toolPage.download", { file: fileName })}
            </AppButton>
          </div>
          <SourceView label={fileName} language={language} value={state.value} className="mt-2" />
        </>
      )}
    </details>
  );
}
