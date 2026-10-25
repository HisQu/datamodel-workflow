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
import DataIndexPage from "../features/knowledgeData/DataIndexPage";
import DatasetPage from "../features/knowledgeData/datasets/DatasetPage";
import ExtractionPage from "../features/knowledgeData/extractions/ExtractionPage";
import OntologyPage from "../features/ontology/OntologyPage";
import AccountApprovalsPage from "../features/profile/AccountApprovalsPage";
import ProfileLayout from "../features/profile/ProfileLayout";
import MemoriesPage from "../features/memories/MemoriesPage";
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
import ServerKeysPage from "../features/serverKeys/ServerKeysPage";
import ReviewsIndexPage from "../features/reviews/list/ReviewsIndexPage";
import ReviewPage from "../features/reviews/page/ReviewPage";
import SourceDocumentPage from "../features/sources/document/SourceDocumentPage";
import CorpusImportPage from "../features/sources/import/CorpusImportPage";
import SourcesIndexPage from "../features/sources/SourcesIndexPage";
import ThreadsIndexPage from "../features/threads/list/ThreadsIndexPage";
import BatchVitaPage from "../features/batches/BatchVitaPage";
import BatchPage from "../features/batches/BatchPage";
import ThreadPage from "../features/threads/page/ThreadPage";
import WorkflowPage from "../features/workflows/page/WorkflowPage";
import WorkflowsIndexPage from "../features/workflows/library/WorkflowsIndexPage";
import AppShell from "../shell/AppShell";
import ProjectsPage from "../projects/ProjectsPage";
import { ROUTE_PATTERNS } from "../shared/routing/appPaths";
import NotFoundPage from "./NotFoundPage";
import RequireSession from "./RequireSession";
import RouteErrorPage from "./RouteErrorPage";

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
      {
        element: <RequireSession />,
        children: [
          {
            element: <AppShell />,
            children: [
              { path: ROUTE_PATTERNS.projects, element: <ProjectsPage /> },
              { path: ROUTE_PATTERNS.sources, element: <SourcesIndexPage /> },
              { path: ROUTE_PATTERNS.sourcesImport, element: <CorpusImportPage /> },
              { path: ROUTE_PATTERNS.sourceDocument, element: <SourceDocumentPage /> },
              { path: ROUTE_PATTERNS.ontology, element: <OntologyPage /> },
              { path: ROUTE_PATTERNS.ontologyVersion, element: <OntologyPage /> },
              { path: ROUTE_PATTERNS.ontologyTerm, element: <OntologyPage /> },
              { path: ROUTE_PATTERNS.memories, element: <MemoriesPage /> },
              { path: ROUTE_PATTERNS.threads, element: <ThreadsIndexPage /> },
              { path: ROUTE_PATTERNS.thread, element: <ThreadPage /> },
              { path: ROUTE_PATTERNS.threadHostOffer, element: <ThreadPage /> },
              { path: ROUTE_PATTERNS.batch, element: <BatchPage /> },
              { path: ROUTE_PATTERNS.batchVita, element: <BatchVitaPage /> },
              { path: ROUTE_PATTERNS.workflows, element: <WorkflowsIndexPage /> },
              { path: ROUTE_PATTERNS.newStep, element: <NewStepPage /> },
              { path: ROUTE_PATTERNS.newArtifact, element: <NewArtifactPage /> },
              { path: ROUTE_PATTERNS.newSkill, element: <NewSkillPage /> },
              { path: ROUTE_PATTERNS.newLabelList, element: <NewLabelListPage /> },
              { path: ROUTE_PATTERNS.newCapabilityOverrides, element: <NewCapabilityOverridesPage /> },
              { path: ROUTE_PATTERNS.workflow, element: <WorkflowPage /> },
              { path: ROUTE_PATTERNS.reviews, element: <ReviewsIndexPage /> },
              { path: ROUTE_PATTERNS.review, element: <ReviewPage /> },
              { path: ROUTE_PATTERNS.importProposal, element: <ImportProposalPage /> },
              { path: ROUTE_PATTERNS.item, element: <ItemPage /> },
              { path: ROUTE_PATTERNS.itemEdit, element: <ItemEditPage /> },
              { path: ROUTE_PATTERNS.data, element: <DataIndexPage /> },
              { path: ROUTE_PATTERNS.dataset, element: <DatasetPage /> },
              { path: ROUTE_PATTERNS.extraction, element: <ExtractionPage /> },
              {
                element: <ProfileLayout />,
                children: [
                  { path: ROUTE_PATTERNS.profile, element: <ProfilePage /> },
                  { path: ROUTE_PATTERNS.profileConnectors, element: <ConnectorsPage /> },
                  { path: ROUTE_PATTERNS.profileMemories, element: <MyMemoriesPage /> },
                  { path: ROUTE_PATTERNS.profileAccounts, element: <AccountApprovalsPage /> },
                  { path: ROUTE_PATTERNS.profileServerKeys, element: <ServerKeysPage /> },
                ],
              },
              { path: ROUTE_PATTERNS.connectorPairing, element: <ConnectorPairingPage /> },
              { path: "*", element: <NotFoundPage /> },
            ],
          },
        ],
      },
    ],
  },
];
