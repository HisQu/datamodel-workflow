"""Sign-in for the local ResearchSpace stack through DMW (ADR-0024).

`prepare_identity` writes the files ResearchSpace reads at start-up: its environment
(OIDC single sign-on, no local users, a short session) and its roles. `register_client`
registers ResearchSpace as the one confidential, pairwise client of the stack's Hydra.
Everything is local and fictional; the client secret lives in `client-secret` next to the
other generated files, which are not committed.
"""

import argparse
import hashlib
import json
import secrets
import time
import urllib.error
import urllib.request
from pathlib import Path

CLIENT_ID = "dmw-researchspace"
EDITOR_ROLE = "dmw-editor"
# ResearchSpace asks for these; DMW's consent releases only what the app is configured for.
CLIENT_SCOPES = "openid profile email"
# A session ends by itself after this long, so a disabled account loses a cached tab quickly
# (ADR-0024, five-minute bound). The proposal path checks the account on every save as well.
SESSION_SECONDS = 300

ENVIRONMENT = """\
sso=oidc
enableLocalUsers=true
enableLocalLogin=false
shiroSessionTimeoutSecs={session_seconds}
platformBaseIri={platform_origin}
"""

# What a signed-in editor may do in the interface. Nothing here writes to a shared graph:
# saves go to DMW as proposals (ADR-0025), and DMW's own checks decide who may submit.
ROLE_PERMISSIONS = (
    "sparql:default:query:*",
    "sparql:assets:query:*",
    "pages:view:regex(<((?!(http://www.researchspace.org/resource/admin/)).)*>)",
    "api:config:environment:resourceUrlMapping:read",
    "api:config:ui:*:read",
    "api:config:global:homePage:read",
    "ui:page:view:toolbar:*",
)
ROLES = """[users]
# No local human accounts: the image's default admin, guest and anonymous users are gone.
# A recovery administrator is added on purpose, by hand, never by this tool (ADR-0024).

[roles]
{role} = {permissions}
"""


# ResearchSpace 4.1.0's own OIDC ini names pac4j filters of `io.buji.pac4j.filter`, which the
# bundled buji-pac4j 8.2.0 no longer has, so single sign-on fails at start-up. Its Java side
# already uses these pac4j-jee classes; naming them here repairs the ini without a copy of it.
# The ini's `${RS_SSO_...}` placeholders also come out blank for the client, so the values
# are set here too (the file holds the local, fictional client secret and is not committed).
# Without buji-pac4j's bridge the pac4j profile never logs the Shiro subject in: pages load,
# but every permission check (SPARQL, REST) sees an anonymous user.
# All of this is a stopgap for upstream defects (docs/components/accounts.md, M3-8 findings).
SSO_PARAMETERS = """[main]
securityFilter = org.pac4j.jee.filter.SecurityFilter
callbackFilter = org.pac4j.jee.filter.CallbackFilter
logoutFilter = org.pac4j.jee.filter.LogoutFilter
oidcDiscoveryUri.value = {discovery}
clientId.value = {client_id}
clientSecret.value = {secret}
roleJsonPaths.value = \\$.{role_claim}
pac4jToShiroBridge = io.buji.pac4j.bridge.Pac4jShiroBridge
pac4jToShiroBridge.config = $config
"""


def _request(method: str, url: str, body: dict[str, object] | None = None) -> int:
    request = urllib.request.Request(  # noqa: S310 - loopback URL given by the recipe
        url,
        method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310
            return int(response.status)
    except urllib.error.HTTPError as error:
        return int(error.code)
    except OSError:
        return 0


def prepare_identity(
    output: Path,
    *,
    platform_origin: str,
    issuer: str,
    role_claim: str = "ext.roles",  # Hydra nests extra access-token claims under `ext`
) -> None:
    """Write ResearchSpace's SSO environment, roles and `client-secret`. An existing
    `client-secret` keeps its secret, so a restart does not change the registered client."""
    config = output / "config"
    config.mkdir(parents=True, exist_ok=True)
    (config / "environment.prop").write_text(
        ENVIRONMENT.format(session_seconds=SESSION_SECONDS, platform_origin=platform_origin),
        encoding="utf-8",
    )
    (config / "shiro.ini").write_text(
        ROLES.format(role=EDITOR_ROLE, permissions=", ".join(ROLE_PERMISSIONS)), encoding="utf-8"
    )
    secret_file = config / "client-secret"
    if not secret_file.exists():
        secret_file.write_text(secrets.token_urlsafe(32), encoding="utf-8")
    # The gateway's credential at DMW (CP-2). DMW is configured with its SHA-256 only.
    service_token = config / "service-token"
    if not service_token.exists():
        service_token.write_text(secrets.token_urlsafe(32), encoding="utf-8")
    (config / "shiro-sso-params.ini").write_text(
        SSO_PARAMETERS.format(
            discovery=f"{issuer.rstrip('/')}/.well-known/openid-configuration",
            client_id=CLIENT_ID,
            secret=secret_file.read_text(encoding="utf-8"),
            role_claim=role_claim,
        ),
        encoding="utf-8",
    )


def _wait_until_ready(admin_url: str, seconds: int = 60) -> None:
    deadline = time.monotonic() + seconds
    while _request("GET", f"{admin_url.rstrip('/')}/health/ready") != 200:  # noqa: PLR2004
        if time.monotonic() > deadline:
            raise SystemExit("Hydra did not become ready.")
        time.sleep(1)


def register_client(output: Path, *, admin_url: str, platform_origin: str) -> None:
    """Create or update ResearchSpace's client in Hydra: Code with a client secret, the
    callback and logout URLs of this stack only."""
    _wait_until_ready(admin_url)
    client: dict[str, object] = {
        "client_id": CLIENT_ID,
        "client_name": "ResearchSpace (local stack)",
        "client_secret": (output / "config/client-secret").read_text(encoding="utf-8"),
        "grant_types": ["authorization_code"],
        "response_types": ["code"],
        "scope": CLIENT_SCOPES,
        "redirect_uris": [f"{platform_origin}/sso/callback?client_name=OidcClient"],
        "post_logout_redirect_uris": [platform_origin, f"{platform_origin}/"],
        "token_endpoint_auth_method": "client_secret_post",
        # Hydra cannot combine pairwise subjects with JWT access tokens. DMW allocates the
        # per-app pseudonym itself and gives it to Hydra as the subject (ADR-0024 as built).
        "subject_type": "public",
        # ResearchSpace reads its roles from the access token and parses it as a JWT.
        "access_token_strategy": "jwt",
    }
    base = f"{admin_url.rstrip('/')}/admin/clients"
    status = _request("PUT", f"{base}/{CLIENT_ID}", client)
    if status == 404:  # noqa: PLR2004 - HTTP status
        status = _request("POST", base, client)
    if status not in {200, 201}:
        raise SystemExit(f"Hydra refused the ResearchSpace client: HTTP {status}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["prepare", "register"])
    parser.add_argument("output", type=Path)
    parser.add_argument("--platform-origin", default="http://localhost:10217")
    parser.add_argument("--issuer", default="http://host.docker.internal:10218")
    parser.add_argument("--admin-url", default="http://127.0.0.1:10219")
    args = parser.parse_args()
    if args.action == "prepare":
        prepare_identity(args.output, platform_origin=args.platform_origin, issuer=args.issuer)
        token = (args.output / "config/service-token").read_bytes().strip()
        # Only the digest goes into DMW's configuration (service_token_sha256).
        print(f'service_token_sha256 = "{hashlib.sha256(token).hexdigest()}"')
    else:
        register_client(args.output, admin_url=args.admin_url, platform_origin=args.platform_origin)
