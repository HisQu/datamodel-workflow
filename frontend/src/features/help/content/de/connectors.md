# Den eigenen PC verbinden

Der [Agent](/help/glossary#agent) läuft auf Ihrem eigenen PC, über den
[Connector](/help/glossary#connector) von DMW, mit Ihrem eigenen
Abonnement von Claude Code oder Codex. Seine Anfragen gehen von Ihrem PC aus,
nicht vom DMW-Server.

## Installieren und koppeln {#pair}

Um dem DMW zu befähigen über Ihren PC Anfragen an die Agenten zu schicken, müssen Sie zunächst
den DMW mit ihrem PC verbinden.

Öffnen Sie hierfür die Seite **Diesen PC verbinden** in dem Sie rechts oben in der Menüleiste
auf Ihr Profilbild und dann auf **Diesen PC verbinden** klicken.

Laden Sie dann die App **DMW Connector** für Ihr System herunter und installieren Sie sie:

### Windows
Laden Sie die DMW Connector App herunter in dem Sie auf **Andere Systeme: Windows** klicken
und installieren Sie sie dann in dem Sie die heruntergeladene Datei mit Doppelklick öffnen.
Die App ist noch nicht signiert, daher bekommen Sie eine Warnung, wenn Sie die App das
erste Mal öffnen.

### MacOS und Linux
Fügen Sie ihn in ein Terminal auf diesem PC ein (auf dem Mac: die App Terminal). Er installiert den DMW Connector nur für Sie, ohne Administratorrechte, und startet ihn bei jeder Anmeldung.

Wählen Sie dann **DMW Connector öffnen**. Die App fragt, ob Sie diesen Server bestätigen. Dann
bietet sie an, Claude Code und Codex mit dem Connector herunterzuladen, je eine Frage;
**Download** ist die erste Wahl, und nach einem, das Sie schon installiert haben, fragt sie nicht
([Mitgeliefert oder Ihr eigenes](/help/agents#included)). Danach öffnet Ihr Browser eine Seite,
auf der Sie **Kopplung bestätigen** wählen.

> [!WARNING/Nur den eigenen Code bestätigen]
> Bestätigen Sie eine Kopplung nur, wenn Sie sie selbst auf Ihrem PC gestartet haben.
> Sonst wählen Sie **Ablehnen**.

Das ist einmal je PC nötig. Danach hat jeder Agent auf der Seite **Diesen PC verbinden** eine Karte,
die sagt, ob er bereit ist, und ihn verbindet. Welche Agenten Sie nutzen können und
wie Sie einen installieren, steht unter [Einen Agenten auf dem PC installieren](/help/agents).

Einen API-Schlüssel hinterlegen Sie ebenso: Die Karte einer API-Route bietet **Schlüssel auf ‹PC› hinterlegen**. Das öffnet die eigene Seite dieses PCs. Dort geben Sie den Schlüssel ein; DMW prüft
ihn beim Anbieter, und er bleibt im Schlüsselbund dieses PCs, nie auf dem DMW-Server.

Was ein Connector tut:

- Er ist ein kleines Programm auf einem PC. Sobald er mit Ihrem Konto gekoppelt ist,
  schickt DMW ihm Arbeit aus Threads, und er führt KI-Agenten auf diesem PC aus.
- Er arbeitet mit den Agenten-Anmeldungen, Abonnements und API-Schlüsseln der Person, die
  ihn auf diesem PC eingerichtet hat; Nutzung und Kosten fallen also dort an.
- Anmeldungen und API-Schlüssel bleiben auf diesem PC. Sie erreichen den DMW-Server nie in
  lesbarer Form.
- Was ein Agent auf dem PC darf, etwa Ordner lesen oder Programme ausführen, wird auf
  diesem PC festgelegt, nie vom Server.
- Sie können einen Connector jederzeit unter **Diesen PC verbinden** widerrufen. Er kann sich dann
  nicht mehr verbinden.

## Die App auf Ihrem PC {#app}

Die App läuft im Hintergrund. Ihr Symbol im Infobereich oder in der Menüleiste zeigt den
Zustand des Connectors: grün, wenn er bereit ist, gelb, wenn er Sie braucht, rot nach einem
Fehler, grau, wenn er aus ist. Ihr Menü zeigt den Zustand und führt zur Seite Ihres PCs und
zur Freigabeseite für Werkzeuge.

Ist eine neue Version da, lädt die App sie herunter und sagt es Ihnen. Sie wird installiert,
wenn Sie im Menü **Install** wählen, sobald die laufenden Turns enden; ein Turn wird nie
abgebrochen. **Check for updates now** sieht sofort nach.

## Ihre Connectors {#list}

Das Kontomenü (Ihr Avatar) → **Diesen PC verbinden** listet Ihre gekoppelten PCs und ob jeder online
ist. Entfernen Sie einen PC, den Sie nicht mehr nutzen.

## Werkzeuge auf Ihrem PC {#tool-consent}

Manche Schritte führen ein geprüftes Programm, ein Werkzeug, auf dem PC des Hosts aus. Läuft
eine Werkzeugversion zum ersten Mal auf Ihrem PC, fragt der Connector Sie um Erlaubnis, auf
der Seite Ihres PCs oder in einem Terminal. Niemand sonst kann das für Sie erlauben.

Die **Werkzeugfreigabe** jedes Agenten auf der Seite Ihres PCs ist einer seiner eigenen
Berechtigungsmodi, so wie Claude Code und Codex sie nennen. Seine Turns laufen in diesem
Modus, und Werkzeuge, die er ausführt, folgen ihm: In einem Modus, der nie fragt, laufen sie
ohne Rückfrage.

Behalten Sie beim Live-Schalten eines Threads das Berechtigungsprofil `dmw_tools_only`, wenn
Sie nicht sicher mehr brauchen: Dann darf der Agent nur die Werkzeuge von DMW nutzen und
sonst nichts auf Ihrem PC.
