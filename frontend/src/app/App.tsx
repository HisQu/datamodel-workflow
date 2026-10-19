import { createBrowserRouter, RouterProvider } from "react-router";
import SessionProvider from "../session/SessionProvider";
import ThemeProvider from "../theme/ThemeProvider";
import { APP_ROUTES } from "./appRoutes";

const router = createBrowserRouter(APP_ROUTES);

export default function App() {
  return (
    <ThemeProvider>
      <SessionProvider>
        <RouterProvider router={router} />
      </SessionProvider>
    </ThemeProvider>
  );
}
