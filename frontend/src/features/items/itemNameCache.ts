import { getItemVersion } from "../../api/content/itemsApi";

const MAXIMUM_NAMES = 256;

/** Owned by one signed-in session and project. Failed reads can be tried again. */
export class ItemNameCache {
  private readonly names = new Map<string, Promise<string | null>>();
  private generation = 0;

  constructor(
    readonly sessionKey: string | null,
    readonly projectId: string | null,
    private readonly load: (reference: string) => Promise<string> = (reference) => getItemVersion(reference).then((item) => item.name),
  ) {}

  nameOf(reference: string): Promise<string | null> {
    if (this.sessionKey === null || this.projectId === null) {
      return Promise.resolve(null);
    }
    const existing = this.names.get(reference);
    if (existing !== undefined) {
      return existing;
    }
    const generation = this.generation;
    const pending = this.load(reference).then(
      (name) => this.generation === generation ? name : null,
      () => {
        if (this.names.get(reference) === pending) {
          this.names.delete(reference);
        }
        return null;
      },
    );
    this.names.set(reference, pending);
    if (this.names.size > MAXIMUM_NAMES) {
      const oldest = this.names.keys().next().value;
      if (oldest !== undefined) {
        this.names.delete(oldest);
      }
    }
    return pending;
  }

  clear(): void {
    this.generation += 1;
    this.names.clear();
  }
}
