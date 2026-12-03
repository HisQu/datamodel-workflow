import type { ReactNode } from "react";
import type { Decision } from "../api/access/decisions";
import { NoticePartsContext, type NoticeParts } from "../errors/noticeParts";
import { AccessRemedy } from "../features/access";
import { OwnPcName } from "../features/connectors";
import NamedProject from "../projects/NamedProject";
import { RefusalRemedyContext } from "../ui/feedback/refusalRemedy";

const NOTICE_PARTS: NoticeParts = {
  projectName: (projectId) => <NamedProject projectId={projectId} />,
  pcName: (connectorId, say) => <OwnPcName connectorId={connectorId}>{say}</OwnPcName>,
};
const accessRemedy = (decision: Decision) => <AccessRemedy decision={decision} />;

/**
 * What the working app gives the shared refusal and error notices, once for every tab (B1): a
 * refusal's ways on from Access, and the project and PC names a notice reads. Each part reads its
 * own scope where it shows. Outside the working app, as at sign-in, the notices say their words only.
 */
export default function WorkingAppRemedies({ children }: { children: ReactNode }) {
  return (
    <RefusalRemedyContext.Provider value={accessRemedy}>
      <NoticePartsContext.Provider value={NOTICE_PARTS}>{children}</NoticePartsContext.Provider>
    </RefusalRemedyContext.Provider>
  );
}
