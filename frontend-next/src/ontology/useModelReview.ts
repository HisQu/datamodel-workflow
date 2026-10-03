import { useQuery } from "@tanstack/react-query";
import type { components } from "../api/schema.generated";
import { api, requireData } from "../api/client";
import { useUiTranslation } from "../i18n/useUiTranslation";
import { sameResultReference } from "../threads/exactResult";

type ArtifactRef = components["schemas"]["ArtifactRef"];

/** Shared exact model projection query for inline review and candidate panes. */
export function useModelReview(reference: ArtifactRef, accountId: string, comparison?: ArtifactRef) {
  const { t } = useUiTranslation();
  return useQuery({
    queryKey: ["model-review", accountId, reference, comparison ?? null],
    enabled: !!accountId && reference.kind === "model",
    queryFn: async ({ signal }) => {
      const data = requireData(await api.POST("/api/results/model-review", {
        body: { reference, ...(comparison ? { comparison } : {}) }, signal,
      }));
      if (!sameResultReference(data.reference, reference)
        || (comparison ? !data.comparison || !sameResultReference(data.comparison.reference, comparison) : data.comparison !== null)) {
        throw new Error(t("modelReview.identityError"));
      }
      return data;
    },
  });
}
