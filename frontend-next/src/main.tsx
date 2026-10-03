import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createRootRoute, createRoute, createRouter, RouterProvider } from "@tanstack/react-router";
import { AuthProvider } from "./auth";
import { ThemeProvider } from "./theme/ThemeContext";
import { parseWorkspaceSearch } from "./workspace/navigation";
import Workspace from "./workspace/Workspace";
import Application from "./workspace/Application";
import "./workspace/workspace.css";
import "./i18n";

const root = createRootRoute({ component: Application });
const index = createRoute({ getParentRoute: () => root, path: "/", validateSearch: parseWorkspaceSearch, component: Workspace });
const router = createRouter({ routeTree: root.addChildren([index]) });
declare module "@tanstack/react-router" { interface Register { router: typeof router; } }
const queries = new QueryClient({ defaultOptions: { queries: { staleTime: 1500, retry: false, refetchOnWindowFocus: false } } });

createRoot(document.getElementById("root")!).render(<StrictMode>
  <QueryClientProvider client={queries}><AuthProvider><ThemeProvider><RouterProvider router={router} /></ThemeProvider></AuthProvider></QueryClientProvider>
</StrictMode>);
