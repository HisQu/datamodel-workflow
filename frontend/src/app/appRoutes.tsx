import type { RouteObject } from "react-router";
import AuthCubeShell from "../features/auth/AuthCubeShell";
import FirstAdministratorSetupPage from "../features/auth/FirstAdministratorSetupPage";
import ForgotPasswordPage from "../features/auth/ForgotPasswordPage";
import InvitationAcceptancePage from "../features/auth/InvitationAcceptancePage";
import ResetPasswordPage from "../features/auth/ResetPasswordPage";
import VerifyEmailPage from "../features/auth/VerifyEmailPage";
import ConnectorsPage from "../features/connectors/management/ConnectorsPage";
import ConnectorPairingPage from "../features/connectors/pairing/ConnectorPairingPage";
import DataIndexPage from "../features/data/DataIndexPage";
import DatasetPage from "../features/data/datasets/DatasetPage";
import ExtractionPage from "../features/data/extractions/ExtractionPage";
import OntologyPage from "../features/ontology/OntologyPage";
import ProfileLayout from "../features/profile/ProfileLayout";
import ItemPage from "../features/items/ItemPage";
import ProfilePage from "../features/profile/ProfilePage";
import ReviewsIndexPage from "../features/reviews/list/ReviewsIndexPage";
import ReviewPage from "../features/reviews/page/ReviewPage";
import SourceDocumentPage from "../features/sources/document/SourceDocumentPage";
import CorpusImportPage from "../features/sources/import/CorpusImportPage";
import SourcesIndexPage from "../features/sources/SourcesIndexPage";
import ThreadsIndexPage from "../features/threads/list/ThreadsIndexPage";
import ThreadPage from "../features/threads/page/ThreadPage";
import AppShell from "../layout/AppShell";
import PlannedSectionPage from "../milestones/PlannedSectionPage";
import ProjectsPage from "../projects/ProjectsPage";
import { ROUTE_PATTERNS } from "./appPaths";
import NotFoundPage from "./NotFoundPage";
import RequireSession from "./RequireSession";
import RouteErrorPage from "./RouteErrorPage";

const workflowsPage = <PlannedSectionPage section="workflows" feature="workflows" />;

/** The route tree. Paths come from `ROUTE_PATTERNS` only. */
export const APP_ROUTES: RouteObject[] = [
  {
    errorElement: <RouteErrorPage />,
    children: [
      { path: ROUTE_PATTERNS.landing, element: <AuthCubeShell /> },
      { path: ROUTE_PATTERNS.login, element: <AuthCubeShell /> },
      { path: ROUTE_PATTERNS.firstAdministratorSetup, element: <FirstAdministratorSetupPage /> },
      { path: ROUTE_PATTERNS.invitationAcceptance, element: <InvitationAcceptancePage /> },
      { path: ROUTE_PATTERNS.verifyEmail, element: <VerifyEmailPage /> },
      { path: ROUTE_PATTERNS.forgotPassword, element: <ForgotPasswordPage /> },
      { path: ROUTE_PATTERNS.resetPassword, element: <ResetPasswordPage /> },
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
              { path: ROUTE_PATTERNS.threads, element: <ThreadsIndexPage /> },
              { path: ROUTE_PATTERNS.thread, element: <ThreadPage /> },
              { path: ROUTE_PATTERNS.threadHostOffer, element: <ThreadPage /> },
              { path: ROUTE_PATTERNS.workflows, element: workflowsPage },
              { path: ROUTE_PATTERNS.workflow, element: workflowsPage },
              { path: ROUTE_PATTERNS.reviews, element: <ReviewsIndexPage /> },
              { path: ROUTE_PATTERNS.review, element: <ReviewPage /> },
              { path: ROUTE_PATTERNS.item, element: <ItemPage /> },
              { path: ROUTE_PATTERNS.data, element: <DataIndexPage /> },
              { path: ROUTE_PATTERNS.dataset, element: <DatasetPage /> },
              { path: ROUTE_PATTERNS.extraction, element: <ExtractionPage /> },
              {
                element: <ProfileLayout />,
                children: [
                  { path: ROUTE_PATTERNS.profile, element: <ProfilePage /> },
                  { path: ROUTE_PATTERNS.profileConnectors, element: <ConnectorsPage /> },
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
