import { useTranslation } from "react-i18next";
import type { RegistrationStatus } from "../../api/accountsApi";

/**
 * Why the sign-in pages offer no new account although the installation takes sign-ups: it holds
 * as many accounts as it allows, or its server is low on disk. Nothing while sign-up is open.
 */
export default function RegistrationClosedNote({
  status,
  className,
}: {
  status: RegistrationStatus;
  className?: string;
}) {
  const { t } = useTranslation();
  if (status.selfRegistration === "off" || status.closedBecause === null) return null;
  return <p className={className ?? "app-text-muted text-sm"}>{t(`register.closedBecause.${status.closedBecause}`)}</p>;
}
