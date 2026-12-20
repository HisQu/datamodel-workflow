import { ArrowDownTrayIcon } from "@heroicons/react/24/outline";
import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { decodeProcessItemContent } from "../../../api/content/authoring/processContentDecoders";
import { readItemFile, type ItemVersion } from "../../../api/content/itemsApi";
import { downloadText } from "../../../shared/files/textDownload";
import { useLoad } from "../../../shared/loading/useLoad";
import AppButton from "../../../ui/buttons/AppButton";
import CopyReference from "../../../ui/content/CopyReference";
import SourceView from "../../../ui/content/source/SourceView";
import LoadStatus from "../../../ui/feedback/LoadStatus";
import ExpandableSection from "../../../ui/layout/ExpandableSection";
import { ToolOnMyPcs } from "../../connectors";
import ToolDeclaration from "./ToolDeclaration";
import { toolFileName, toolLanguage } from "./toolFiles";

/**
 * A tool's page (P-2, IM-WORKFLOW-LISTS "A tool is a script one can read and edit as code"):
 * what it does, what it declares in plain parts, its code in the full source view as the item
 * page shows other items, and the file as stored behind the page's fold. All but the file
 * come from the item version the page read.
 */
export default function ToolDetails({ item }: { item: ItemVersion }) {
  const { t } = useTranslation();
  const content = decodeProcessItemContent(item.kind, item.definition);
  if (content?.kind !== "tool") return null;
  const tool = content.definition;
  return (
    <div className="space-y-4">
      <p className="text-sm">{item.description ?? tool.description}</p>
      <ToolDeclaration tool={tool} texts={item.toolTexts ?? null} environment={item.environment ?? null} />
      <ToolOnMyPcs itemId={item.itemId} name={tool.name} />
      <SourceView
        label={t("authoring.toolPage.codeOf", { tool: tool.name })}
        language={toolLanguage(tool.runtime)}
        value={tool.code}
        presentation="full"
      />
      <StoredFile
        reference={item.reference}
        fileName={toolFileName(tool.name, tool.runtime)}
        language={toolLanguage(tool.runtime)}
      />
    </div>
  );
}

type StoredFileProps = { reference: string; fileName: string; language: ReturnType<typeof toolLanguage> };

/** The file as stored, header and code, with its download and the version's reference, behind the shared closed fold (P-F); it is read when the fold first opens. */
function StoredFile(props: StoredFileProps) {
  const { t } = useTranslation();
  const [shown, setShown] = useState(false);
  return (
    <ExpandableSection
      title={t("authoring.toolPage.storedFile")}
      expanded={shown}
      onToggle={() => {
        setShown((open) => !open);
      }}
      persistAfterFirstExpand
    >
      <StoredFileBody {...props} />
    </ExpandableSection>
  );
}

function StoredFileBody({ reference, fileName, language }: StoredFileProps) {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => readItemFile(reference, signal), [reference]);
  const { state, reload } = useLoad(load);
  return state.status !== "loaded" ? (
    <LoadStatus state={state} loadingLabel={t("authoring.toolPage.loading")} onRetry={reload} />
  ) : (
    <SourceView
      label={fileName}
      language={language}
      value={state.value}
      actions={
        <>
          <CopyReference value={reference} />
          <AppButton
            size="xs"
            variant="ghost"
            onClick={() => {
              downloadText(fileName, state.value, "text/plain");
            }}
          >
            <ArrowDownTrayIcon className="h-3.5 w-3.5" aria-hidden="true" />
            {t("authoring.toolPage.download", { file: fileName })}
          </AppButton>
        </>
      }
    />
  );
}
