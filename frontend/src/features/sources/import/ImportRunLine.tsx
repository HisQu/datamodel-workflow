import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { appPaths } from "../../../shared/routing/appPaths";
import { WorkspaceLink } from "../../../shell/workspace";
import type { useHandOver } from "./useHandOver";

/** The receipt's line on the Run that imports, with the way to it once this person is known not to be refused there. */
export default function ImportRunLine({
  threadId,
  run,
  children,
}: {
  readonly threadId: string;
  readonly run: ReturnType<typeof useHandOver>;
  /** What else is known of the Run. */
  readonly children?: ReactNode;
}) {
  const { t } = useTranslation();
  if (run === "waiting" || run === "unavailable")
    return <p role="status">{t(`sources.import.run.${run === "waiting" ? "starting" : run}`)}</p>;
  return (
    <p role="status">
      {t("sources.import.run.started")}{" "}
      <WorkspaceLink className="app-link font-medium underline" route={appPaths.thread(threadId)}>
        {t("sources.import.run.open")}
      </WorkspaceLink>
      {children}
    </p>
  );
}
