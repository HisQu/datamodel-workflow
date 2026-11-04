# Einen Agenten auf dem PC installieren

Der [DMW Connector](/help/glossary#connector) führt für Ihre Durchläufe einen [KI-Agenten](/help/glossary#agent) auf Ihrem PC aus. Er kann **Claude Code**, **Codex** und **OpenCode** nutzen.
Um KI-Funktionalitäten des DMW zu nutzen, benötigen Sie ein Abonnement bei einem
dieser Anbieter und müssen ihn auf dem PC installiert haben.
Alternativ kann Ihnen ein Administrator oder eine Administratorin die Berechtigung geben,
einen [Serverschlüssel](/help/server-keys) zu nutzen.

## Mitgeliefert oder Ihr eigenes {#included}

- Claude Code und Codex kommen mit dem DMW Connector. Wenn Sie Ihren PC verbinden, fragt die
  App DMW Connector zu jedem: was es ist, wie groß sein Download ist (einige hundert MB) und ob
  sie es mit dem DMW Connector herunterladen soll (**Herunterladen**). **Herunterladen** ist die erste Wahl.
  Ist eines schon auf Ihrem PC installiert, fragt die App nicht, und DMW nutzt Ihres.
- Sie können das später ändern, für jeden auf der eigenen Seite des PCs: Drücken Sie auf
  der Seite **Diesen PC verbinden** auf der Karte des Agenten **Auf ‹PC› einrichten** oder **Auf ‹PC› anmelden**, dann öffnet sie sich auf diesem PC (oder dort im Menü der App: **Agents › Set up agents on this PC…**). Sie zeigt beide nebeneinander:
  - Mitgeliefert: die Version, mit der der DMW Connector veröffentlicht und getestet wurde.
    Wenn Sie sie wählen, wird sie einmal geladen; die Seite zeigt ihre Größe. Sie ändert sich
    nur mit einem DMW Connector-Update.
  - Ihre Installation: das Claude Code oder Codex, das Sie selbst installiert haben. Der
    DMW Connector findet es und zeigt seine Version. Es aktualisiert sich selbst; was eine neuere
    Version kann, erfährt DMW, wenn es sie ausführt.

  Mit **Verwenden** wechseln Sie. Haben Sie noch nicht gewählt, hat die Seite einen Knopf
  **‹Agent› ‹Version› herunterladen**. Claude Code braucht einen Claude-Tarif Pro, Max, Team oder Enterprise oder ein
  Console-Konto; Codex meldet sich mit ChatGPT an.
- OpenCode installieren Sie selbst. Der DMW Connector startet es als `opencode acp`. Seine
  kostenlosen LLMs laufen ohne Konto; mit Anmeldung gibt es mehr.

Der DMW Connector installiert, aktualisiert oder meldet nie von sich aus einen Agenten an. Ein
mitgeliefertes Programm lädt er nur, wenn Sie es gewählt haben: beim Verbinden Ihres PCs oder
auf der Seite des PCs.

## Offizielle Installationsseiten {#install}

| Agent | Installationsseite |
|---|---|
| Claude Code | [code.claude.com/docs/en/setup](https://code.claude.com/docs/en/setup) |
| Codex | [learn.chatgpt.com/docs/codex/cli](https://learn.chatgpt.com/docs/codex/cli) |
| OpenCode | [opencode.ai/download](https://opencode.ai/download) |

Sie brauchen sie für OpenCode, und für Claude Code oder Codex nur, wenn Sie Ihre eigene
Installation wählen. Unter Windows arbeitet Claude Code am besten mit installiertem Git for
Windows, das ihm Git Bash gibt.

## Wie DMW sie findet {#discovery}

Beim Start des DMW Connectors und wenn sich seine Einstellungen ändern, fragt er jeden Agenten,
wer er ist, ohne eine Sitzung zu öffnen. Er meldet jeden an DMW, und die Seite **Diesen PC verbinden**
zeigt je Agent eine Karte: **Bereit**, **Anmeldung nötig**, **Nicht installiert**,
**Funktioniert nicht** oder **PC offline**.

OpenCode, und Claude Code oder Codex mit Ihrer eigenen Installation, gelten als installiert,
wenn ihr Programm im Programmpfad des PCs liegt. Drücken Sie nach der Installation auf der
eigenen Seite des PCs **Erneut prüfen**.

Welche LLMs ein Agent anbietet, ist das, was er in seiner letzten Sitzung auf diesem PC
gezeigt hat.

## Einen Agenten für DMW anmelden {#sign-in}

Jeder Agent hält seine DMW-Anmeldung und seine Sitzungen auf Ihrem PC in einem eigenen
Profil, getrennt von Ihren eigenen Anmeldungen. Claude Code und Codex lassen auch Ihre
eigenen Einstellungen außen vor; OpenCode liest weiterhin seine globale Konfiguration aus Ihrem
Benutzerordner.

Melden Sie jeden Agenten einmal für DMW an:

- auf der Seite **Diesen PC verbinden** mit **Auf ‹PC› anmelden** auf der Karte des Agenten: Seine
  Seite öffnet sich auf diesem PC, und die Karte sagt es, wenn das nicht ging; oder
- in einem Terminal auf dem PC: `dmw-connector agents login claude-code` (oder `codex`,
  `opencode`).

## Einen Agenten ausschalten {#turn-off}

Jeder Agent ist eingeschaltet, bis Sie ihn ausschalten, auf der eigenen Seite des PCs oder in
einem Terminal: `dmw-connector agents disable opencode`. `dmw-connector agents list` zeigt,
welche eingeschaltet sind.
