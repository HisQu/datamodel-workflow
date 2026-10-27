# Einen Agenten auf dem PC installieren

Der Connector von DMW führt für Ihre Threads einen KI-Agenten auf Ihrem PC aus. Er kann
**Claude Code**, **Codex** und **OpenCode** nutzen. Sie brauchen einen davon, mit einem Konto
oder Abonnement dafür.

## Mitgeliefert oder Ihr eigenes {#included}

- **Claude Code und Codex: Sie wählen,** für jeden auf der eigenen Seite des PCs (**Agents on
  this PC**):
  - **Mitgeliefert** (Voreinstellung): die Version, mit der der Connector veröffentlicht und
    getestet wurde. Sie wird einmal geladen, wenn Sie **Download** drücken; dort steht ihre
    Größe, einige hundert MB. Sie ändert sich nur mit einem Connector-Update.
  - **Ihre Installation**: das Claude Code oder Codex, das Sie selbst installiert haben. Der
    Connector findet es und zeigt seine Version. Es aktualisiert sich selbst; was eine neuere
    Version kann, erfährt DMW, wenn es sie ausführt.

  Findet der Connector Ihre eigene Installation, zeigt die Seite beide nebeneinander. Mit
  **Use** wechseln Sie. Claude Code braucht einen Claude-Tarif Pro, Max, Team oder Enterprise
  oder ein Console-Konto; Codex meldet sich mit ChatGPT an.
- **OpenCode installieren Sie selbst.** Der Connector startet es als `opencode acp`. Seine
  kostenlosen Modelle laufen ohne Konto; mit Anmeldung gibt es mehr.

Der Connector lädt, installiert, aktualisiert oder meldet nie von sich aus einen Agenten an;
ein mitgeliefertes Programm wird nur geladen, wenn Sie **Download** drücken.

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

Beim Start des Connectors und wenn sich seine Einstellungen ändern, fragt er jeden Agenten,
wer er ist, ohne eine Sitzung zu öffnen. Er meldet jeden an DMW, und die Seite **Connectors**
zeigt je Agent eine Karte: **Bereit**, **Anmeldung nötig**, **Nicht installiert**,
**Funktioniert nicht** oder **PC offline**.

OpenCode, und Claude Code oder Codex mit Ihrer eigenen Installation, gelten als installiert,
wenn ihr Programm im Programmpfad des PCs liegt. Drücken Sie nach der Installation auf der
eigenen Seite des PCs **Check again**.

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
