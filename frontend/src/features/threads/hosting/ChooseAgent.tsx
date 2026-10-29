import { useTranslation } from "react-i18next";
import { ThreadDefaultRunsWith } from "../llmChoice/RunsWithCard";
import { useThreadContext } from "../page/threadPageContext";

/**
 * No LLM chosen for the Thread yet (F67): its host sees the Thread's "Runs with" row, with
 * Choose, the one component and name (W-07), which also leads to connecting a PC; anyone else
 * reads whose choice it is.
 */
export default function ChooseAgent() {
  const { t } = useTranslation();
  const { overview, viewerIsHost, nameOf } = useThreadContext();
  if (!viewerIsHost) {
    return <span>{t("threads.composer.hostChoosesAgent", { name: nameOf(overview.host) })}</span>;
  }
  return <ThreadDefaultRunsWith />;
}
