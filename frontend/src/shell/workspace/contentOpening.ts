import type { Placement } from "./workspaceTypes";

/** Content opens (Johannes, 5 Nov 17:51): one account choice, explicit commands unchanged. */
export class ContentOpeningPreference {
  constructor(
    private inNewTab: boolean,
    private readonly changed: () => void,
  ) {}

  get placement(): "newTab" | "active" {
    return this.inNewTab ? "newTab" : "active";
  }

  set(inNewTab: boolean): void {
    if (this.inNewTab === inNewTab) return;
    this.inNewTab = inNewTab;
    this.changed();
  }

  resolve(placement: Placement): Exclude<Placement, "content"> {
    return placement === "content" ? this.placement : placement;
  }
}
