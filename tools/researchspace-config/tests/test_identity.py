"""The sign-in files of the local stack: fictional values, written without ResearchSpace code."""

from pathlib import Path

from dmw_researchspace.identity import CLIENT_ID, EDITOR_ROLE, SESSION_SECONDS, prepare_identity

ISSUER = "http://auth.example.invalid:10218"
ORIGIN = "http://localhost:10217"


def test_prepare_writes_single_sign_on_without_local_credentials(tmp_path: Path) -> None:
    prepare_identity(tmp_path, platform_origin=ORIGIN, issuer=ISSUER)
    config = tmp_path / "config"

    environment = (config / "environment.prop").read_text(encoding="utf-8")
    assert "sso=oidc" in environment
    assert "enableLocalLogin=false" in environment
    assert f"shiroSessionTimeoutSecs={SESSION_SECONDS}" in environment
    assert f"platformBaseIri={ORIGIN}" in environment

    shiro = (config / "shiro.ini").read_text(encoding="utf-8")
    # No user is declared: the image's default admin, guest and anonymous accounts are replaced.
    users = shiro.split("[users]")[1].split("[roles]")[0]
    assert [line for line in users.splitlines() if line.strip() and not line.startswith("#")] == []
    assert f"{EDITOR_ROLE} = " in shiro
    assert "update" not in shiro.lower()
    assert "forms:" not in shiro


def test_the_client_secret_is_made_once_and_the_ini_names_the_repaired_filters(
    tmp_path: Path,
) -> None:
    prepare_identity(tmp_path, platform_origin=ORIGIN, issuer=ISSUER)
    secret = (tmp_path / "config/client-secret").read_text(encoding="utf-8")
    first = (tmp_path / "config/shiro-sso-params.ini").read_text(encoding="utf-8")
    prepare_identity(tmp_path, platform_origin=ORIGIN, issuer=ISSUER)

    assert (tmp_path / "config/client-secret").read_text(encoding="utf-8") == secret
    assert len(secret) >= 32  # noqa: PLR2004 - a long random secret
    assert first == (tmp_path / "config/shiro-sso-params.ini").read_text(encoding="utf-8")
    for line in (
        "securityFilter = org.pac4j.jee.filter.SecurityFilter",
        "callbackFilter = org.pac4j.jee.filter.CallbackFilter",
        "logoutFilter = org.pac4j.jee.filter.LogoutFilter",
        f"clientId.value = {CLIENT_ID}",
        f"clientSecret.value = {secret}",
        f"oidcDiscoveryUri.value = {ISSUER}/.well-known/openid-configuration",
        "roleJsonPaths.value = \\$.ext.roles",
        "pac4jToShiroBridge.config = $config",
    ):
        assert line in first
