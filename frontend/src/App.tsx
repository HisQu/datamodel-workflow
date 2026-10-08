import { useEffect, useState, type ReactNode } from "react";
import { Route, Routes } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AuthProvider, useAuth } from "./auth/AuthContext";
import { OntologyBranchProvider } from "./ontologyBranch/OntologyBranchContext";
import ApplicationWorkspace from "./application/ApplicationWorkspace";
import AuthCubeShell from "./components/auth/AuthCubeShell";
import VerifyEmail from "./auth/Verify";
import ForgotPassword from "./auth/ForgotPassword";
import ResetPassword from "./auth/ResetPassword";
import Profile from "./components/auth/Profile";

export default function App() {
  return <AuthProvider><AccountQueries>
    <Routes>
      <Route path="/" element={<AuthCubeShell />} />
      <Route path="/login" element={<AuthCubeShell />} />
      <Route path="/verify" element={<VerifyEmail />} />
      <Route path="/forgot" element={<ForgotPassword />} />
      <Route path="/reset" element={<ResetPassword />} />
      <Route path="/profile" element={<Profile />} />
      <Route path="/app/*" element={<OntologyBranchProvider><ApplicationWorkspace /></OntologyBranchProvider>} />
    </Routes>
  </AccountQueries></AuthProvider>;
}

function AccountQueries({ children }: { children: ReactNode }) {
  const { userId } = useAuth();
  return <OwnedQueries key={userId ?? "signed-out"}>{children}</OwnedQueries>;
}

function OwnedQueries({ children }: { children: ReactNode }) {
  const [queries] = useState(() => new QueryClient({ defaultOptions: { queries: { retry: false,
    refetchOnWindowFocus: false } } }));
  useEffect(() => () => queries.clear(), [queries]);
  return <QueryClientProvider client={queries}>{children}</QueryClientProvider>;
}
