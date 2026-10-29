import { useTranslation } from "react-i18next";
import AppButton from "../../../ui/buttons/AppButton";
import { THREAD_RUNS_WITH_CHOOSE } from "../llmChoice/RunsWithCard";
import { useThreadContext } from "../page/threadPageContext";

/**
 * No LLM chosen for the Thread yet (F67): its host gets one action that opens the header's own
 * "Runs with" picker, the one place the Thread's default is chosen (W-07, S12 decided (a) by the
 * lead): the same component and state, scrolled into view and focused, never a second row.
 * Anyone else reads whose choice it is.
 */
export default function ChooseAgent() {
  const { t } = useTranslation();
  const { overview, viewerIsHost, nameOf } = useThreadContext();
  if (!viewerIsHost) {
    return <span>{t("threads.composer.hostChoosesAgent", { name: nameOf(overview.host) })}</span>;
  }
  const open = () => {
    const choose = document.getElementById(THREAD_RUNS_WITH_CHOOSE);
    choose?.scrollIntoView({ block: "nearest" });
    choose?.click();
  };
  return (
    <AppButton variant="primary" size="xs" onClick={open}>
      {t(overview.settings.route === null ? "threads.llm.chooseUnderRunsWith" : "threads.header.change")}
    </AppButton>
  );
}
