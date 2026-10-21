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


def test_the_secrets_are_made_once_and_the_client_settings_go_to_the_environment(
    tmp_path: Path,
) -> None:
    prepare_identity(tmp_path, platform_origin=ORIGIN, issuer=ISSUER)
    config = tmp_path / "config"
    secret = (config / "client-secret").read_text(encoding="utf-8")
    token = (config / "service-token").read_text(encoding="utf-8")
    first = (config / "identity.env").read_text(encoding="utf-8")
    prepare_identity(tmp_path, platform_origin=ORIGIN, issuer=ISSUER)

    assert (config / "client-secret").read_text(encoding="utf-8") == secret
    assert (config / "service-token").read_text(encoding="utf-8") == token
    assert len(secret) >= 32  # noqa: PLR2004 - a long random secret
    assert secret != token
    assert first == (config / "identity.env").read_text(encoding="utf-8")
    assert first.splitlines() == [
        f"RS_SSO_OIDC_DISCOVERY_URI={ISSUER}/.well-known/openid-configuration",
        f"RS_SSO_CLIENT_ID={CLIENT_ID}",
        f"RS_SSO_CLIENT_SECRET={secret}",
    ]
    # The fork ships the repaired OIDC ini: no override of it is written any more.
    assert not (config / "shiro-sso-params.ini").exists()
