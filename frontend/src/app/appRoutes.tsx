import type { RouteObject } from "react-router";
import AuthCubeShell from "../features/auth/AuthCubeShell";
import FirstAdministratorSetupPage from "../features/auth/FirstAdministratorSetupPage";
import ForgotPasswordPage from "../features/auth/ForgotPasswordPage";
import InvitationAcceptancePage from "../features/auth/InvitationAcceptancePage";
import JoinLinkPage from "../features/auth/JoinLinkPage";
import RegisterPage from "../features/auth/RegisterPage";
import ResetPasswordPage from "../features/auth/ResetPasswordPage";
import WaitingForApprovalPage from "../features/auth/WaitingForApprovalPage";
import VerifyEmailPage from "../features/auth/VerifyEmailPage";
import ConnectorsPage from "../features/connectors/management/ConnectorsPage";
import ConnectorPairingPage from "../features/connectors/pairing/ConnectorPairingPage";
import ConnectionCallbackPage from "../features/profile/connections/ConnectionCallbackPage";
import ConnectorSetupPage from "../features/connectors/setup/ConnectorSetupPage";
import ReleasePage from "../features/knowledgeData/releases/ReleasePage";
import ResearchSpaceAdministrationPage from "../features/knowledgeData/releases/ResearchSpaceAdministrationPage";
import ExtractionPage from "../features/knowledgeData/extractions/ExtractionPage";
import ReadingRoundDocumentPage from "../features/knowledgeData/readingRounds/ReadingRoundDocumentPage";
import ReadingRoundOpenPage from "../features/knowledgeData/readingRounds/opening/ReadingRoundOpenPage";
import ReadingRoundPage from "../features/knowledgeData/readingRounds/ReadingRoundPage";
import OntologyPage from "../features/ontology/OntologyPage";
import TermsPage from "../features/ontology/page/TermsPage";
import VersionOverviewPage from "../features/ontology/overview/VersionOverviewPage";
import AccountsPage from "../features/administration/AccountsPage";
import AdministrationLayout from "../features/administration/AdministrationLayout";
import DeletedProjectsPage from "../features/administration/DeletedProjectsPage";
import InstallationGroupPage from "../features/administration/groups/InstallationGroupPage";
import InstallationGroupsPage from "../features/administration/groups/InstallationGroupsPage";
import InstallationSettingsPage from "../features/administration/InstallationSettingsPage";
import ProfileLayout from "../features/profile/ProfileLayout";
import PreferencesPage from "../features/profile/preferences/PreferencesPage";
import MyMemoriesPage from "../features/memories/MyMemoriesPage";
import ImportProposalPage from "../features/importProposals/ImportProposalPage";
import ItemPage from "../features/items/ItemPage";
import NewArtifactPage from "../features/processAuthoring/artifacts/NewArtifactPage";
import NewLabelListPage from "../features/processAuthoring/labelLists/NewLabelListPage";
import NewSkillPage from "../features/processAuthoring/skills/NewSkillPage";
import NewCapabilityOverridesPage from "../features/processAuthoring/capabilities/NewCapabilityOverridesPage";
import NewStepPage from "../features/processAuthoring/steps/NewStepPage";
import { NewToolPage } from "../features/processAuthoring";
import { NewWorkflowPage } from "../features/workflows";
import ProfilePage from "../features/profile/ProfilePage";
import { helpHandle } from "../features/help/helpArticles";
import LegacyGuideRedirect from "../features/help/LegacyGuideRedirect";
import ServerKeysPage from "../features/serverKeys/ServerKeysPage";
import ReviewPage from "../features/reviews/page/ReviewPage";
import SourceDocumentPage from "../features/sources/document/SourceDocumentPage";
import SourcesIndexPage from "../features/sources/SourcesIndexPage";
import ThreadsHome from "../features/threads/list/ThreadsHome";
import BatchVitaPage from "../features/batches/BatchVitaPage";
import BatchPage from "../features/batches/BatchPage";
import ThreadPage from "../features/threads/page/ThreadPage";
import RunGraphPage from "../features/threads/runGraph/RunGraphPage";
import ThreadPreparationPage from "../features/threads/prepare/ThreadPreparationPage";
import WorkflowPage from "../features/workflows/page/WorkflowPage";
import WorkflowsIndexPage from "../features/workflows/library/WorkflowsIndexPage";
import { asDetour } from "../shell/detour/detourRoutes";
import AllProjectsPage from "../projects/list/AllProjectsPage";
import ProjectAccessPage from "../projects/settings/access/ProjectAccessPage";
import ProjectGroupPage from "../projects/settings/access/ProjectGroupPage";
import ProjectSettingsLayout from "../projects/settings/ProjectSettingsLayout";
import { GeneralTab, HistoryTab, OpenAccessTab, RulesTab } from "../projects/settings/SettingsTabs";
import ProjectIssuesPage from "../features/discussion/ProjectIssuesPage";
import { appPaths, ROUTE_PATTERNS } from "../shared/routing/appPaths";
import { scopeOfPattern } from "../shared/routing/routeScopes";
import IssueReportPage from "../features/issueReports/IssueReportPage";
import LegacySectionRedirect from "./LegacySectionRedirect";
import PaneRedirect from "./PaneRedirect";
import { ItemEditAddress } from "../features/threads/prepare/author/EditAddressRedirect";
import RouteErrorPage from "./RouteErrorPage";
import NewTabPage from "../shell/workspace/NewTabPage";
import type { TabRoutes } from "../shell/workspace/workspaceTypes";
import LegacyProjectSettingsRedirect from "./LegacyProjectSettingsRedirect";
import NotInThisProject from "./NotInThisProject";

async function loadHelpCenter() {
  return { Component: (await import("../features/help/view/HelpCenterPage")).default };
}

/** The window's route that is the workspace: every path the window's own pages don't take (F90). */
export const WORKSPACE_ROUTE_ID = "workspace";

/**
 * The window's own pages, each a route outside every project (`ROUTE_SCOPES`): a path that is
 * no route of `ROUTE_PATTERNS`, or a project's page, stops the app at start, so no page of the
 * window escapes the route check (Q-37).
 */
function windowPages(pages: RouteObject[]): RouteObject[] {
  for (const { path } of pages) {
    if (path !== undefined && scopeOfPattern(path) !== "outside")
      throw new Error(`${path} is a page in a project: it belongs to the work tabs (TAB_PAGES)`);
  }
  return pages;
}

/** The window's own pages, outside the workspace: signing in, setup, help. */
export const WINDOW_ROUTES: RouteObject[] = [
  {
    errorElement: <RouteErrorPage place="window" />,
    children: [
      ...windowPages([
        { path: ROUTE_PATTERNS.landing, element: <AuthCubeShell /> },
        { path: ROUTE_PATTERNS.login, element: <AuthCubeShell /> },
        { path: ROUTE_PATTERNS.firstAdministratorSetup, element: <FirstAdministratorSetupPage /> },
        { path: ROUTE_PATTERNS.invitationAcceptance, element: <InvitationAcceptancePage /> },
        { path: ROUTE_PATTERNS.joinLink, element: <JoinLinkPage /> },
        { path: ROUTE_PATTERNS.waitingApproval, element: <WaitingForApprovalPage /> },
        { path: ROUTE_PATTERNS.verifyEmail, element: <VerifyEmailPage /> },
        { path: ROUTE_PATTERNS.forgotPassword, element: <ForgotPasswordPage /> },
        { path: ROUTE_PATTERNS.resetPassword, element: <ResetPasswordPage /> },
        { path: ROUTE_PATTERNS.register, element: <RegisterPage /> },
        // The help center (WA-6) is open without signing in, and loads only when opened.
        { path: ROUTE_PATTERNS.help, lazy: loadHelpCenter },
        { path: ROUTE_PATTERNS.helpPage, lazy: loadHelpCenter },
        { path: ROUTE_PATTERNS.legacyGuide, element: <LegacyGuideRedirect /> },
      ]),
      // Signed in, `App` shows the workspace here: its tabs route `TAB_ROUTES` each on their own.
      { id: WORKSPACE_ROUTE_ID, path: "*" },
    ],
  },
];

/**
 * Every page of a work tab (WA-10, F90), in a project or outside every project as
 * `ROUTE_SCOPES` says: the tabs' route tables are derived from it (`routesIn`). Paths come
 * from `ROUTE_PATTERNS` only.
 */
const TAB_PAGES: RouteObject[] = [
  { path: ROUTE_PATTERNS.newTab, element: <NewTabPage /> },
  { path: ROUTE_PATTERNS.projects, element: <AllProjectsPage />, handle: helpHandle("projects") },
  { path: ROUTE_PATTERNS.issueReport, element: <IssueReportPage />, handle: asDetour({}) },
  // Settings' addresses from before Q-37 named their project: the same tab of its settings now.
  { path: ROUTE_PATTERNS.legacyProjectSettings, element: <LegacyProjectSettingsRedirect /> },
  // The Memories page went: memories are kept in their own Threads (ADR-0031 D5).
  { path: ROUTE_PATTERNS.memories, element: <PaneRedirect to={ROUTE_PATTERNS.profileMemories} /> },
  {
    element: <ProfileLayout />,
    handle: asDetour({}),
    children: [
      { path: ROUTE_PATTERNS.profile, element: <ProfilePage />, handle: helpHandle("profile") },
      { path: ROUTE_PATTERNS.profilePreferences, element: <PreferencesPage />, handle: helpHandle("preferences") },
      { path: ROUTE_PATTERNS.profileConnectors, element: <ConnectorsPage />, handle: helpHandle("connectors") },
      { path: ROUTE_PATTERNS.profileMemories, element: <MyMemoriesPage />, handle: helpHandle("memories") },
    ],
  },
  {
    element: <AdministrationLayout />,
    handle: asDetour({}),
    children: [
      { path: ROUTE_PATTERNS.administrationAccounts, element: <AccountsPage />, handle: helpHandle("administration") },
      { path: ROUTE_PATTERNS.administrationServerKeys, element: <ServerKeysPage />, handle: helpHandle("serverKeys") },
      {
        path: ROUTE_PATTERNS.administrationInstallation,
        element: <InstallationSettingsPage />,
        handle: helpHandle("administration"),
      },
      {
        path: ROUTE_PATTERNS.administrationGroups,
        element: <InstallationGroupsPage />,
        handle: helpHandle("administration"),
      },
      {
        path: ROUTE_PATTERNS.administrationGroup,
        element: <InstallationGroupPage />,
        handle: helpHandle("administration"),
      },
      {
        path: ROUTE_PATTERNS.administrationDeletedProjects,
        element: <DeletedProjectsPage />,
        handle: helpHandle("administration"),
      },
      {
        path: ROUTE_PATTERNS.administrationResearchSpace,
        element: <ResearchSpaceAdministrationPage />,
        handle: helpHandle("administration"),
      },
    ],
  },
  {
    path: ROUTE_PATTERNS.connectorPairing,
    element: <ConnectorPairingPage />,
    handle: asDetour(helpHandle("connectors")),
  },
  {
    path: ROUTE_PATTERNS.connectionCallback,
    element: <ConnectionCallbackPage />,
    handle: asDetour(helpHandle("profile"), appPaths.profile()),
  },
  { path: ROUTE_PATTERNS.connectorSetup, element: <ConnectorSetupPage />, handle: asDetour(helpHandle("connectors")) },
  {
    element: <ProjectSettingsLayout />,
    handle: asDetour(helpHandle("projectSettings"), appPaths.projects()),
    children: [
      { path: ROUTE_PATTERNS.projectSettings, element: <OpenAccessTab /> },
      { path: ROUTE_PATTERNS.projectSettingsAccess, element: <ProjectAccessPage /> },
      { path: ROUTE_PATTERNS.projectSettingsGroup, element: <ProjectGroupPage /> },
      { path: ROUTE_PATTERNS.projectSettingsRules, element: <RulesTab /> },
      { path: ROUTE_PATTERNS.projectSettingsHistory, element: <HistoryTab /> },
      { path: ROUTE_PATTERNS.projectSettingsGeneral, element: <GeneralTab /> },
    ],
  },
  { path: ROUTE_PATTERNS.projectIssues, element: <ProjectIssuesPage />, handle: asDetour(helpHandle("reviews")) },
  { path: ROUTE_PATTERNS.legacySources, element: <LegacySectionRedirect /> },
  { path: ROUTE_PATTERNS.legacyOntology, element: <LegacySectionRedirect /> },
  { path: ROUTE_PATTERNS.legacyData, element: <LegacySectionRedirect /> },
  { path: ROUTE_PATTERNS.sources, element: <SourcesIndexPage />, handle: helpHandle("documents") },
  { path: ROUTE_PATTERNS.sourcesImport, element: <SourcesIndexPage importing />, handle: helpHandle("importCorpus") },
  { path: ROUTE_PATTERNS.sourceDocument, element: <SourceDocumentPage />, handle: helpHandle("documents") },
  {
    path: ROUTE_PATTERNS.newReadingRound,
    element: <ReadingRoundOpenPage />,
    handle: asDetour(helpHandle("documents")),
  },
  { path: ROUTE_PATTERNS.readingRound, element: <ReadingRoundPage />, handle: helpHandle("documents") },
  { path: ROUTE_PATTERNS.readingRoundDocument, element: <ReadingRoundDocumentPage />, handle: helpHandle("documents") },
  {
    path: ROUTE_PATTERNS.ontology,
    element: <OntologyPage />,
    children: [
      { index: true, element: <TermsPage />, handle: helpHandle("ontology") },
      { path: ROUTE_PATTERNS.ontologyVersion, element: <TermsPage />, handle: helpHandle("ontology") },
      { path: ROUTE_PATTERNS.ontologyTerm, element: <TermsPage />, handle: helpHandle("ontology") },
      {
        path: ROUTE_PATTERNS.ontologyVersionOverview,
        element: <VersionOverviewPage />,
        handle: asDetour(helpHandle("ontology")),
      },
      // The Instances list went (H-21): what waits is in the review inbox, the rest on the lenses.
      { path: ROUTE_PATTERNS.instances, element: <PaneRedirect to={ROUTE_PATTERNS.threads} /> },
      { path: ROUTE_PATTERNS.extraction, element: <ExtractionPage />, handle: asDetour(helpHandle("data")) },
      { path: ROUTE_PATTERNS.formerChecks, element: <PaneRedirect to={ROUTE_PATTERNS.ontology} /> },
      // The regests prototype moved to Documents, as a project's presentation of a document (P-07).
      { path: ROUTE_PATTERNS.legacyRegests, element: <PaneRedirect to={ROUTE_PATTERNS.sources} /> },
      { path: ROUTE_PATTERNS.formerReleases, element: <PaneRedirect to={ROUTE_PATTERNS.ontology} /> },
      { path: ROUTE_PATTERNS.release, element: <ReleasePage />, handle: asDetour(helpHandle("ontology")) },
    ],
  },
  { path: ROUTE_PATTERNS.threads, element: <ThreadsHome />, handle: helpHandle("threads") },
  { path: ROUTE_PATTERNS.threadPreparation, element: <ThreadPreparationPage />, handle: helpHandle("threads") },
  { path: ROUTE_PATTERNS.thread, element: <ThreadPage />, handle: helpHandle("threads") },
  { path: ROUTE_PATTERNS.runGraph, element: <RunGraphPage />, handle: helpHandle("threads") },
  { path: ROUTE_PATTERNS.threadHostOffer, element: <ThreadPage />, handle: helpHandle("threads") },
  { path: ROUTE_PATTERNS.batch, element: <BatchPage />, handle: helpHandle("batches") },
  {
    path: ROUTE_PATTERNS.batchVita,
    element: <BatchVitaPage />,
    handle: asDetour(helpHandle("batches"), ({ batchId = "" }) => appPaths.batch(batchId)),
  },
  { path: ROUTE_PATTERNS.workflows, element: <WorkflowsIndexPage />, handle: helpHandle("workflows") },
  // Authoring is a detour from the library: it leaves by the one Back (F87, W-11).
  { path: ROUTE_PATTERNS.newWorkflow, element: <NewWorkflowPage />, handle: asDetour(helpHandle("workflows")) },
  { path: ROUTE_PATTERNS.newStep, element: <NewStepPage />, handle: asDetour(helpHandle("workflows")) },
  { path: ROUTE_PATTERNS.newTool, element: <NewToolPage />, handle: asDetour(helpHandle("workflows")) },
  { path: ROUTE_PATTERNS.newArtifact, element: <NewArtifactPage />, handle: asDetour(helpHandle("workflows")) },
  { path: ROUTE_PATTERNS.newSkill, element: <NewSkillPage />, handle: asDetour(helpHandle("workflows")) },
  { path: ROUTE_PATTERNS.newLabelList, element: <NewLabelListPage />, handle: asDetour(helpHandle("workflows")) },
  {
    path: ROUTE_PATTERNS.newCapabilityOverrides,
    element: <NewCapabilityOverridesPage />,
    handle: asDetour(helpHandle("workflows")),
  },
  { path: ROUTE_PATTERNS.workflow, element: <WorkflowPage />, handle: helpHandle("workflows") },
  // The Reviews page went: the Threads list is the inbox (ADR-0031 D4).
  { path: ROUTE_PATTERNS.reviews, element: <PaneRedirect to={ROUTE_PATTERNS.threads} /> },
  { path: ROUTE_PATTERNS.review, element: <ReviewPage />, handle: asDetour(helpHandle("reviews")) },
  {
    path: ROUTE_PATTERNS.importProposal,
    element: <ImportProposalPage />,
    handle: asDetour(helpHandle("reviews"), appPaths.sources()),
  },
  { path: ROUTE_PATTERNS.item, element: <ItemPage />, handle: asDetour(helpHandle("workflows")) },
  { path: ROUTE_PATTERNS.itemEdit, element: <ItemEditAddress />, handle: asDetour(helpHandle("workflows")) },
];

/**
 * The pages of `routes` that live outside every project, or in one (`ROUTE_SCOPES`): a layout
 * keeps those of its pages, and goes without any.
 */
function routesIn(where: "outside" | "project", routes: readonly RouteObject[]): RouteObject[] {
  return routes.flatMap((route): RouteObject[] => {
    if (route.index === true) return [route];
    if (route.path !== undefined && (scopeOfPattern(route.path) === "outside") !== (where === "outside")) return [];
    if (route.children === undefined) return [route];
    const children = routesIn(where, route.children);
    return route.path === undefined && children.length === 0 ? [] : [{ ...route, children }];
  });
}

/**
 * The pages of a work tab, each tab routing them with a router of its own (Q-37): those of
 * its project under the project's basename, `/p/<project>`, or those outside every project.
 * In a project, a page outside it leaves the project, which the workspace does; outside, a
 * place in a project opens in its project (`PlaceGate`), so nothing routes it here.
 */
export const TAB_ROUTES: TabRoutes = {
  inProject: [
    {
      errorElement: <RouteErrorPage place="tab" />,
      children: [...routesIn("project", TAB_PAGES), { path: "*", element: <NotInThisProject /> }],
    },
  ],
  outside: [
    {
      errorElement: <RouteErrorPage place="tab" />,
      children: [...routesIn("outside", TAB_PAGES), { path: "*", element: null }],
    },
  ],
  frameError: <RouteErrorPage place="tab" />,
};
