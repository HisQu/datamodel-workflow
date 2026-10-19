import { installTestGta, uvIsInstalled } from "./gtaTestInstallation.js";

/** Installs the pinned GTA once, before any test file needs it (a few seconds when cached). */
export default async function setup(): Promise<void> {
  if (uvIsInstalled()) await installTestGta();
}
