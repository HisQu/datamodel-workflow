import { useTranslation } from "react-i18next";
import { refusalText } from "../../../ui/feedback/refusalWords";
import { useThreadContext } from "./threadPageContext";
import type { ViewerRefusal } from "./viewerActions";

/**
 * A refusal in the Run view, in words. A Run that needs no DMW Connector (module C's `needs`) runs on no PC, so someone
 * refused because it is not theirs hears whose Run it is, never that it is not connected (package run-needs-honest).
 */
export function useRunRefusalText(): (refusal: ViewerRefusal) => string {
  const { t } = useTranslation();
  const { overview, nameOf } = useThreadContext();
  return (refusal) =>
    refusal === "saved_not_host" && !overview.needs.connector ? t("threads.current.runNotHost", { host: nameOf(overview.host) }) : refusalText(t, refusal);
}
