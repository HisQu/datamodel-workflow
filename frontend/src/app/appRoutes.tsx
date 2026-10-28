import type { RouteObject } from "react-router";
import AuthCubeShell from "../features/auth/AuthCubeShell";
import FirstAdministratorSetupPage from "../features/auth/FirstAdministratorSetupPage";
import ForgotPasswordPage from "../features/auth/ForgotPasswordPage";
import InvitationAcceptancePage from "../features/auth/InvitationAcceptancePage";
import RegisterPage from "../features/auth/RegisterPage";
import ResetPasswordPage from "../features/auth/ResetPasswordPage";
import WaitingForApprovalPage from "../features/auth/WaitingForApprovalPage";
import VerifyEmailPage from "../features/auth/VerifyEmailPage";
import ConnectorsPage from "../features/connectors/management/ConnectorsPage";
import ConnectorPairingPage from "../features/connectors/pairing/ConnectorPairingPage";
import ConnectionCallbackPage from "../features/profile/connections/ConnectionCallbackPage";
import ConnectorSetupPage from "../features/connectors/setup/ConnectorSetupPage";
import ReleasePage from "../features/knowledgeData/releases/ReleasePage";
import ReleasesPage from "../features/knowledgeData/releases/ReleasesPage";
import ResearchSpaceAdministrationPage from "../features/knowledgeData/releases/ResearchSpaceAdministrationPage";
import ExtractionPage from "../features/knowledgeData/extractions/ExtractionPage";
import OntologyPage from "../features/ontology/OntologyPage";
import ChecksPage from "../features/ontology/checks/ChecksPage";
import RegestsPage from "../features/ontology/regests/RegestsPage";
import TermsPage from "../features/ontology/page/TermsPage";
import AccountsPage from "../features/administration/AccountsPage";
import AdministrationLayout from "../features/administration/AdministrationLayout";
import GroupsPage from "../features/administration/GroupsPage";
import InstallationSettingsPage from "../features/administration/InstallationSettingsPage";
import ProfileLayout from "../features/profile/ProfileLayout";
import MyMemoriesPage from "../features/memories/MyMemoriesPage";
import ImportProposalPage from "../features/importProposals/ImportProposalPage";
import ItemPage from "../features/items/ItemPage";
import NewArtifactPage from "../features/processAuthoring/artifacts/NewArtifactPage";
import NewLabelListPage from "../features/processAuthoring/labelLists/NewLabelListPage";
import NewSkillPage from "../features/processAuthoring/skills/NewSkillPage";
import NewCapabilityOverridesPage from "../features/processAuthoring/capabilities/NewCapabilityOverridesPage";
import ItemEditPage from "../features/processAuthoring/ItemEditPage";
import NewStepPage from "../features/processAuthoring/steps/NewStepPage";
import ProfilePage from "../features/profile/ProfilePage";
import { helpHandle } from "../features/help/helpArticles";
import LegacyGuideRedirect from "../features/help/LegacyGuideRedirect";
import ServerKeysPage from "../features/serverKeys/ServerKeysPage";
import ReviewPage from "../features/reviews/page/ReviewPage";
import SourceDocumentPage from "../features/sources/document/SourceDocumentPage";
import SourcesIndexPage from "../features/sources/SourcesIndexPage";
import ThreadsIndexPage from "../features/threads/list/ThreadsIndexPage";
import BatchVitaPage from "../features/batches/BatchVitaPage";
import BatchPage from "../features/batches/BatchPage";
import ThreadPage from "../features/threads/page/ThreadPage";
import ThreadPreparationPage from "../features/threads/prepare/ThreadPreparationPage";
import WorkflowPage from "../features/workflows/page/WorkflowPage";
import WorkflowsIndexPage from "../features/workflows/library/WorkflowsIndexPage";
import AppShell from "../shell/AppShell";
import AllProjectsPage from "../projects/list/AllProjectsPage";
import ProjectSettingsPage from "../projects/settings/ProjectSettingsPage";
import { ROUTE_PATTERNS } from "../shared/routing/appPaths";
import IssueReportPage from "../features/issueReports/IssueReportPage";
import LegacySectionRedirect from "./LegacySectionRedirect";
import PaneRedirect from "./PaneRedirect";
import NotFoundPage from "./NotFoundPage";
import RequireSession from "./RequireSession";
import RouteErrorPage from "./RouteErrorPage";

async function loadHelpCenter() {
  return { Component: (await import("../features/help/view/HelpCenterPage")).default };
}

/** The route tree. Paths come from `ROUTE_PATTERNS` only. */
export const APP_ROUTES: RouteObject[] = [
  {
    errorElement: <RouteErrorPage />,
    children: [
      { path: ROUTE_PATTERNS.landing, element: <AuthCubeShell /> },
      { path: ROUTE_PATTERNS.login, element: <AuthCubeShell /> },
      { path: ROUTE_PATTERNS.firstAdministratorSetup, element: <FirstAdministratorSetupPage /> },
      { path: ROUTE_PATTERNS.invitationAcceptance, element: <InvitationAcceptancePage /> },
      { path: ROUTE_PATTERNS.waitingApproval, element: <WaitingForApprovalPage /> },
      { path: ROUTE_PATTERNS.verifyEmail, element: <VerifyEmailPage /> },
      { path: ROUTE_PATTERNS.forgotPassword, element: <ForgotPasswordPage /> },
      { path: ROUTE_PATTERNS.resetPassword, element: <ResetPasswordPage /> },
      { path: ROUTE_PATTERNS.register, element: <RegisterPage /> },
      // The help center (WA-6) is open without signing in, and loads only when opened.
      { path: ROUTE_PATTERNS.help, lazy: loadHelpCenter },
      { path: ROUTE_PATTERNS.helpPage, lazy: loadHelpCenter },
      { path: ROUTE_PATTERNS.legacyGuide, element: <LegacyGuideRedirect /> },
      {
        element: <RequireSession />,
        children: [
          {
            element: <AppShell />,
            children: [
              { path: ROUTE_PATTERNS.projects, element: <AllProjectsPage />, handle: helpHandle("projects") },
              { path: ROUTE_PATTERNS.issueReport, element: <IssueReportPage /> },
              { path: ROUTE_PATTERNS.projectSettings, element: <ProjectSettingsPage />, handle: helpHandle("projectSettings") },
              { path: ROUTE_PATTERNS.legacySources, element: <LegacySectionRedirect /> },
              { path: ROUTE_PATTERNS.legacyOntology, element: <LegacySectionRedirect /> },
              { path: ROUTE_PATTERNS.legacyData, element: <LegacySectionRedirect /> },
              { path: ROUTE_PATTERNS.sources, element: <SourcesIndexPage />, handle: helpHandle("documents") },
              { path: ROUTE_PATTERNS.sourcesImport, element: <SourcesIndexPage importing />, handle: helpHandle("importCorpus") },
              { path: ROUTE_PATTERNS.sourceDocument, element: <SourceDocumentPage />, handle: helpHandle("documents") },
              {
                path: ROUTE_PATTERNS.ontology,
                element: <OntologyPage />,
                children: [
                  { index: true, element: <TermsPage />, handle: helpHandle("ontology") },
                  { path: ROUTE_PATTERNS.ontologyVersion, element: <TermsPage />, handle: helpHandle("ontology") },
                  { path: ROUTE_PATTERNS.ontologyTerm, element: <TermsPage />, handle: helpHandle("ontology") },
                  // The Instances list went (H-21): what waits is in the review inbox, the rest on the lenses.
                  { path: ROUTE_PATTERNS.instances, element: <PaneRedirect to={ROUTE_PATTERNS.threads} /> },
                  { path: ROUTE_PATTERNS.extraction, element: <ExtractionPage />, handle: helpHandle("data") },
                  { path: ROUTE_PATTERNS.ontologyChecks, element: <ChecksPage />, handle: helpHandle("ontology") },
                  { path: ROUTE_PATTERNS.ontologyChecksVersion, element: <ChecksPage />, handle: helpHandle("ontology") },
                  { path: ROUTE_PATTERNS.regests, element: <RegestsPage />, handle: helpHandle("ontology") },
                  { path: ROUTE_PATTERNS.regestsVersion, element: <RegestsPage />, handle: helpHandle("ontology") },
                  { path: ROUTE_PATTERNS.releases, element: <ReleasesPage />, handle: helpHandle("ontology") },
                  { path: ROUTE_PATTERNS.release, element: <ReleasePage />, handle: helpHandle("ontology") },
                ],
              },
              // The Memories page went: memories are kept in their own Threads (ADR-0031 D5).
              { path: ROUTE_PATTERNS.memories, element: <PaneRedirect to={ROUTE_PATTERNS.profileMemories} /> },
              { path: ROUTE_PATTERNS.threads, element: <ThreadsIndexPage />, handle: helpHandle("threads") },
              { path: ROUTE_PATTERNS.threadPreparation, element: <ThreadPreparationPage />, handle: helpHandle("threads") },
              { path: ROUTE_PATTERNS.thread, element: <ThreadPage />, handle: helpHandle("threads") },
              { path: ROUTE_PATTERNS.threadHostOffer, element: <ThreadPage />, handle: helpHandle("threads") },
              { path: ROUTE_PATTERNS.batch, element: <BatchPage />, handle: helpHandle("batches") },
              { path: ROUTE_PATTERNS.batchVita, element: <BatchVitaPage />, handle: helpHandle("batches") },
              { path: ROUTE_PATTERNS.workflows, element: <WorkflowsIndexPage />, handle: helpHandle("workflows") },
              { path: ROUTE_PATTERNS.newStep, element: <NewStepPage />, handle: helpHandle("workflows") },
              { path: ROUTE_PATTERNS.newArtifact, element: <NewArtifactPage />, handle: helpHandle("workflows") },
              { path: ROUTE_PATTERNS.newSkill, element: <NewSkillPage />, handle: helpHandle("workflows") },
              { path: ROUTE_PATTERNS.newLabelList, element: <NewLabelListPage />, handle: helpHandle("workflows") },
              { path: ROUTE_PATTERNS.newCapabilityOverrides, element: <NewCapabilityOverridesPage />, handle: helpHandle("workflows") },
              { path: ROUTE_PATTERNS.workflow, element: <WorkflowPage />, handle: helpHandle("workflows") },
              // The Reviews page went: the Threads list is the inbox (ADR-0031 D4).
              { path: ROUTE_PATTERNS.reviews, element: <PaneRedirect to={ROUTE_PATTERNS.threads} /> },
              { path: ROUTE_PATTERNS.review, element: <ReviewPage />, handle: helpHandle("reviews") },
              { path: ROUTE_PATTERNS.importProposal, element: <ImportProposalPage />, handle: helpHandle("reviews") },
              { path: ROUTE_PATTERNS.item, element: <ItemPage />, handle: helpHandle("workflows") },
              { path: ROUTE_PATTERNS.itemEdit, element: <ItemEditPage />, handle: helpHandle("workflows") },
              {
                element: <ProfileLayout />,
                children: [
                  { path: ROUTE_PATTERNS.profile, element: <ProfilePage />, handle: helpHandle("profile") },
                  { path: ROUTE_PATTERNS.profileConnectors, element: <ConnectorsPage />, handle: helpHandle("connectors") },
                  { path: ROUTE_PATTERNS.profileMemories, element: <MyMemoriesPage />, handle: helpHandle("memories") },
                ],
              },
              {
                element: <AdministrationLayout />,
                children: [
                  { path: ROUTE_PATTERNS.administrationAccounts, element: <AccountsPage />, handle: helpHandle("administration") },
                  { path: ROUTE_PATTERNS.administrationServerKeys, element: <ServerKeysPage />, handle: helpHandle("administration") },
                  { path: ROUTE_PATTERNS.administrationInstallation, element: <InstallationSettingsPage />, handle: helpHandle("administration") },
                  { path: ROUTE_PATTERNS.administrationGroups, element: <GroupsPage />, handle: helpHandle("administration") },
                  { path: ROUTE_PATTERNS.administrationResearchSpace, element: <ResearchSpaceAdministrationPage />, handle: helpHandle("administration") },
                ],
              },
              { path: ROUTE_PATTERNS.connectorPairing, element: <ConnectorPairingPage />, handle: helpHandle("connectors") },
              { path: ROUTE_PATTERNS.connectionCallback, element: <ConnectionCallbackPage />, handle: helpHandle("profile") },
              { path: ROUTE_PATTERNS.connectorSetup, element: <ConnectorSetupPage />, handle: helpHandle("connectors") },
              { path: "*", element: <NotFoundPage /> },
            ],
          },
        ],
      },
    ],
  },
];
