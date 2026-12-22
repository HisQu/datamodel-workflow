import { Component, type ReactNode } from "react";
import { toUiError, type UiError } from "../errors/uiError";
import { StoppedPage } from "./RouteErrorPage";

/**
 * The working app's last boundary (NFR-5): an error thrown while rendering the session gate or the shell above every
 * tab's router, such as the top bar or a provider of the workspace, is said and logged on a page with Try again and
 * Sign out, never a blank window. Each tab's pages and frame have their own (`RouteErrorPage`). What sits above it,
 * the theme and the session, stays uncovered: the page itself needs the session to sign out.
 */
export default class WorkingAppBoundary extends Component<{ children: ReactNode }, { error: UiError | null }> {
  override state: { error: UiError | null } = { error: null };

  static getDerivedStateFromError(thrown: unknown): { error: UiError } {
    return { error: toUiError(thrown) };
  }

  override render(): ReactNode {
    // Signing out starts the boundary again (`App`): its session gate then takes the window to sign-in.
    return this.state.error === null ? this.props.children : <StoppedPage error={this.state.error} fillsWindow />;
  }
}
