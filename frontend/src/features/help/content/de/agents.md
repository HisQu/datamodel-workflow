# Einen Agenten auf dem PC installieren

Der Connector von DMW führt für Ihre Threads einen KI-Agenten auf Ihrem PC aus. Er kann
**Claude Code**, **Codex** und **OpenCode** nutzen. Sie brauchen einen davon, mit einem Konto
oder Abonnement dafür.

## Was mit dem Connector kommt {#included}

- **Claude Code und Codex kommen mit dem Connector.** Seine Adapter für sie bringen die
  Programme der Agenten mit; Sie müssen nichts weiter installieren. Claude Code braucht einen
  Claude-Tarif Pro, Max, Team oder Enterprise oder ein Console-Konto; Codex meldet sich mit
  ChatGPT an.
- **OpenCode installieren Sie selbst.** Der Connector startet es als `opencode acp`. Seine
  kostenlosen Modelle laufen ohne Konto; mit Anmeldung gibt es mehr.

Der Connector lädt, installiert, aktualisiert oder meldet nie von sich aus einen Agenten an.

## Offizielle Installationsseiten {#install}

| Agent | Installationsseite |
|---|---|
| Claude Code | [code.claude.com/docs/en/setup](https://code.claude.com/docs/en/setup) |
| Codex | [learn.chatgpt.com/docs/codex/cli](https://learn.chatgpt.com/docs/codex/cli) |
| OpenCode | [opencode.ai/download](https://opencode.ai/download) |

Sie brauchen sie für OpenCode, und für Claude Code oder Codex nur, wenn Sie diese auch außerhalb
von DMW nutzen. Unter Windows arbeitet Claude Code am besten mit installiertem Git for
Windows, das ihm Git Bash gibt.

## Wie DMW sie findet {#discovery}

Beim Start des Connectors und wenn sich seine Einstellungen ändern, fragt er jeden Agenten,
wer er ist, ohne eine Sitzung zu öffnen. Er meldet jeden an DMW, und die Seite **Connectors**
zeigt je Agent eine Karte: **Bereit**, **Anmeldung nötig**, **Nicht installiert**,
**Funktioniert nicht** oder **PC offline**.

OpenCode gilt als installiert, wenn das Programm `opencode` im Programmpfad des PCs liegt.
Starten Sie den Connector nach der Installation neu.

Welche Modelle ein Agent anbietet, ist das, was er in seiner letzten Sitzung auf diesem PC
gezeigt hat.

## Einen Agenten für DMW anmelden {#sign-in}

Jeder Agent hält seine DMW-Anmeldung und seine Sitzungen auf Ihrem PC in einem eigenen
Profil, getrennt von Ihren eigenen Anmeldungen. Claude Code und Codex lassen auch Ihre
eigenen Einstellungen außen vor; OpenCode liest weiterhin seine globale Konfiguration aus Ihrem
Benutzerordner.

Melden Sie jeden Agenten einmal für DMW an:

- auf der Seite **Connectors** mit **Auf diesem PC anmelden** auf der Karte des Agenten; oder
- in einem Terminal auf dem PC: `dmw-connector agents login claude-code` (oder `codex`,
  `opencode`).

## Einen Agenten ausschalten {#turn-off}

Jeder Agent ist eingeschaltet, bis Sie ihn ausschalten, auf der eigenen Seite des PCs oder in
einem Terminal: `dmw-connector agents disable opencode`. `dmw-connector agents list` zeigt,
welche eingeschaltet sind.
