import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { decodeProcessItemContent } from "../../../api/content/authoring/processContentDecoders";
import { builtInToolName } from "../../../api/content/processDefinitions";
import { getItemVersion } from "../../../api/content/itemsApi";
import { useLoad } from "../../../shared/loading/useLoad";
import SourceView from "../../../ui/content/source/SourceView";
import { toolLanguage } from "../../items";

/**
 * What the tool a step ran does, and its code, from the tool's item as reviewed (F67: "a
 * small description of the tool that was used"), in the same code view as the tool's page.
 * A built-in tool has no item to read.
 */
export default function ToolAbout({ tool }: { tool: string }) {
  return builtInToolName(tool) === null ? <ItemToolAbout tool={tool} /> : null;
}

function ItemToolAbout({ tool }: { tool: string }) {
  const { t } = useTranslation();
  const load = useCallback((signal: AbortSignal) => getItemVersion(tool, signal), [tool]);
  const { state } = useLoad(load);
  // The editor loads only once the fold opens: a closed disclosure still mounts its content.
  const [open, setOpen] = useState(false);
  if (state.status !== "loaded") return null;
  const content = decodeProcessItemContent(state.value.kind, state.value.definition);
  if (content?.kind !== "tool") return null;
  const script = content.definition;
  const description = state.value.description ?? script.description;
  return (
    <div className="space-y-1 text-xs">
      {description === "" ? null : <p className="app-text-muted">{description}</p>}
      <details
        onToggle={(event) => {
          setOpen(event.currentTarget.open);
        }}
      >
        <summary className="app-link cursor-pointer text-[11px]">{t("threads.toolStep.code")}</summary>
        {open ? (
          <SourceView
            label={t("threads.toolStep.codeOf", { tool: state.value.name })}
            language={toolLanguage(script.runtime)}
            value={script.code}
            presentation="full"
            className="mt-1"
          />
        ) : null}
      </details>
    </div>
  );
}
