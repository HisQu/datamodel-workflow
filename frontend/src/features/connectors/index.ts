/**
 * The person's PCs and their connectors: getting, pairing and setting one up, the Connectors
 * page, and asking a PC for something from elsewhere in the app. Other features import from here.
 */
export { testedVersionOffered } from "./management/catalogueNote";
export { FollowPcProvider, useFollowing, type FollowPc } from "./pcPage/followPc";
// For app/WorkingAppRemedies only; W1 moves it to the app-facing entry (pages.ts).
export { default as OwnPcName } from "./management/OwnPcName";
export { default as OpenOnPc } from "./pcPage/OpenOnPc";
export { default as ConnectorIndicator } from "./presence/ConnectorIndicator";
export { default as ToolOnMyPcs } from "./management/ToolOnMyPcs";
