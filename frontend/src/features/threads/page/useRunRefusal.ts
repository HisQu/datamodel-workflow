import { useTranslation } from "react-i18next";
import { refusalText } from "../../../ui/feedback/refusalWords";
import { useThreadContext } from "./threadPageContext";
import { allows, type ViewerRefusal } from "./viewerActions";

/**
 * A refusal in the Run view, in words. A Run that needs no DMW Connector (module C's `needs`) runs on no PC, so someone
 * refused because it is not theirs hears whose Run it is, never that it is not connected (package run-needs-honest),
 * and how to take it over only where module C lets them ask for its host role: never an invitation to what they can't do.
 */
export function useRunRefusalText(): (refusal: ViewerRefusal) => string {
  const { t } = useTranslation();
  const { overview, nameOf } = useThreadContext();
  return (refusal) => {
    if (refusal !== "saved_not_host" || overview.needs.connector) return refusalText(t, refusal);
    const words = allows(overview.viewer, "request_hosting")
      ? "threads.current.runTakeOver"
      : "threads.current.runNotHost";
    return t(words, { host: nameOf(overview.host) });
  };
}
