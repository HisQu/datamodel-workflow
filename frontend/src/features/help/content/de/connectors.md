# Den eigenen PC verbinden

Der Agent läuft auf Ihrem eigenen PC, über den **Connector** von DMW, mit Ihrem eigenen
Abonnement von Claude Code oder Codex. Seine Anfragen gehen von Ihrem PC aus, nicht vom
DMW-Server.

## Installieren und koppeln {#pair}

Installieren Sie den Connector einmal; Ihre Administration oder die Einrichtungshilfe hilft
dabei. Beim Start zeigt er einen Code, und Ihr Browser öffnet eine Seite mit demselben Code.
Prüfen Sie, dass beide Codes übereinstimmen, und wählen Sie **Kopplung bestätigen**.

> [!WARNING/Nur den eigenen Code bestätigen]
> Bestätigen Sie eine Kopplung nur, wenn Sie sie selbst auf Ihrem PC gestartet haben.
> Sonst wählen Sie **Ablehnen**.

Das ist einmal je PC nötig. Auf der Seite **Connectors** führt Sie **Meinen PC einrichten**
hindurch, und jeder Agent hat eine Karte, die sagt, ob er bereit ist, und ihn verbindet.
Welche Agenten Sie nutzen können und wie Sie einen installieren, steht unter
[Einen Agenten auf dem PC installieren](/help/agents).

Was ein Connector tut:

- Er ist ein kleines Programm auf einem PC. Sobald er mit Ihrem Konto gekoppelt ist,
  schickt DMW ihm Arbeit aus Threads, und er führt KI-Agenten auf diesem PC aus.
- Er arbeitet mit den Agenten-Anmeldungen, Abonnements und API-Schlüsseln der Person, die
  ihn auf diesem PC eingerichtet hat; Nutzung und Kosten fallen also dort an.
- Anmeldungen und API-Schlüssel bleiben auf diesem PC. Sie erreichen den DMW-Server nie in
  lesbarer Form.
- Was ein Agent auf dem PC darf, etwa Ordner lesen oder Programme ausführen, wird auf
  diesem PC festgelegt, nie vom Server.
- Sie können einen Connector jederzeit unter **Connectors** widerrufen. Er kann sich dann
  nicht mehr verbinden.

## Ihre Connectors {#list}

Das Kontomenü (Ihr Avatar) → **Connectors** listet Ihre gekoppelten PCs und ob jeder online
ist. Entfernen Sie einen PC, den Sie nicht mehr nutzen.

## Werkzeuge auf Ihrem PC {#tool-consent}

Manche Schritte führen ein geprüftes Programm, ein Werkzeug, auf dem PC des Hosts aus. Läuft
eine Werkzeugversion zum ersten Mal auf Ihrem PC, fragt der Connector Sie in einem Terminal
um Erlaubnis. Niemand sonst kann das für Sie erlauben.

Behalten Sie beim Live-Schalten eines Threads das Berechtigungsprofil `dmw_tools_only`, wenn
Sie nicht sicher mehr brauchen: Dann darf der Agent nur die Werkzeuge von DMW nutzen und
sonst nichts auf Ihrem PC.
