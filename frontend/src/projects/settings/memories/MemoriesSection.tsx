import { useTranslation } from "react-i18next";
import MemoryPolicyControls from "../../../features/memories/MemoryPolicyControls";
import Section from "../../../ui/forms/Section";

/**
 * The project's memories in its settings (ADR-0031 D5): what becomes of a project memory an
 * agent saves. Who may keep, edit and approve project memories are rules, with the others
 * above; each person's own memory settings are in their profile.
 */
export default function MemoriesSection({ projectId }: { projectId: string }) {
  const { t } = useTranslation();
  return (
    <Section title={t("projects.settings.memories.title")} hint={t("projects.settings.memories.hint")}>
      <MemoryPolicyControls projectId={projectId} />
    </Section>
  );
}
