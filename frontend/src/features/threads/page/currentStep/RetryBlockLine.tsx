import { useState } from "react";
import { useTranslation } from "react-i18next";
import AppButton from "../../../../ui/buttons/AppButton";
import AttachConnectorDialog from "../../hosting/AttachConnectorDialog";
import type { RetryBlock } from "../../llmChoice/RunsWithCard";
import { useThreadContext } from "../threadPageContext";
import { allows } from "../viewerActions";

/**
 * What stops a failed step's Try again, said beside it at rest, never only on hover (#234, visual review V234-1).
 * Where the Run runs on no PC, the way to choose one: the hosting line's own dialog, as its "Choose where it runs…" opens it.
 */
export default function RetryBlockLine({ id, block }: { id: string; block: NonNullable<RetryBlock> }) {
  const { t } = useTranslation();
  const { overview } = useThreadContext();
  const [choosing, setChoosing] = useState(false);
  const mayChoose = block.choosePc && overview.needs.connector && allows(overview.viewer, "attach");
  return (
    <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs">
      <span id={id} className="app-status-text-warning">
        {block.reason}
      </span>
      {mayChoose ? (
        <AppButton
          variant="secondary"
          size="xs"
          onClick={() => {
            setChoosing(true);
          }}
        >
          {t("threads.header.chooseWhere")}
        </AppButton>
      ) : null}
      {choosing ? (
        <AttachConnectorDialog
          onClose={() => {
            setChoosing(false);
          }}
        />
      ) : null}
    </div>
  );
}
