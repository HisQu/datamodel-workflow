# R4 · Single sign-on between a self-hosted research platform and a third-party editing app

Status: handed to Johannes to run, 2026-10-20.

Feeds: Q-117 (who made an edit in ResearchSpace, and shared login), MVP 3 milestone M3-8,
Q-9 and FR-ACCESS-2 (shared login with later apps).

```text
Research task: How do small, self-hosted research platforms give users one login across their own web application and a third-party web application, so that every change made in the third-party application is attributable to the same user account?

Background (neutral): A research team runs its own web application (Python backend, a few hundred users at most, deployed on one modest server where memory is scarce). Next to it runs a third-party, open-source, Java-based knowledge-graph application in which users view and edit data; it supports local users, LDAP and OpenID Connect (Keycloak is the documented example). Edits made in the third-party application must be traceable to the same person as in the team's own application. The team is in German academia, so institutional federated login may matter later.

Questions:
1. Which architectures are used in practice for this situation: (a) the team's own application acting as an OpenID Connect provider, (b) a separate identity provider that both applications trust, (c) an authenticating reverse proxy that passes identity to the applications by header, (d) institutional federation (SAML or OIDC, for example DFN-AAI or eduGAIN) behind one of these? What are the documented trade-offs of each?
2. For option (b), which identity providers are actively maintained and suitable for a small deployment? Compare at least Keycloak, Authentik, Zitadel, Ory (Hydra/Kratos), Dex, Authelia, Kanidm and Casdoor, plus others of comparable weight: implementation language, typical memory footprint at idle and under light load (with sources), licence, release activity, OIDC certification, supported flows, admin effort, and backup or upgrade burden.
3. For option (a), what does it take to run an OpenID Connect provider inside a Python web application (libraries such as Authlib, oidc-provider equivalents, django-oauth-toolkit, or others)? What security responsibilities move to the team, and which certification or conformance tests exist?
4. For option (c), what are the known security pitfalls of header-based identity propagation (header spoofing, bypass of the proxy, logout, session expiry), and how do well-maintained proxies (for example oauth2-proxy, Pomerium, Authelia, Traefik forward auth) mitigate them?
5. How should the subject identifier be chosen so that edit records in the third-party application stay attributable but contain no personal data (pairwise or public subject identifiers, stable internal IDs, avoiding e-mail addresses as keys)? What do GDPR guidance and OIDC specifications say?
6. How do such setups handle accounts that already exist in one application before the shared login is introduced (account linking, migration), and user deprovisioning across both applications?
7. Which research-infrastructure projects (digital humanities, research data platforms, knowledge-graph platforms) document how they solved shared login between their own application and a third-party one? What went wrong for them?

Method and output:
- Write the whole report in English.
- Use primary sources (official documentation, specifications such as OpenID Connect Core and the OIDC conformance programme, project repositories, security advisories, peer-reviewed papers). Mark secondary sources such as blog posts as such.
- For every source give: authors or organisation, title, venue or site, date, DOI or URL, access date. Number sources [S1] for practice and [P1] for papers.
- Attach a source number to every factual claim and say what kind of evidence it is (documentation, specification, peer-reviewed, preprint, practitioner report).
- Memory figures must come with their source and measurement conditions; say when no reliable figure exists.
- Report contradicting evidence, null results and unknowns explicitly. Do not fill gaps with assumptions.
- Deliver: a comparison table of the architectures (question 1) and of the identity providers (question 2), a short narrative per question, open problems, and the full bibliography, also as BibTeX.
```
