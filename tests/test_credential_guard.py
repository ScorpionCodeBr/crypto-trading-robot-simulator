"""Credential-guard tests: security designed without any secret.

Every "secret" below is an obvious synthetic string or a public RFC
test vector. The project has no account and no key (2026-12-17).
"""
import json
import logging
import os
from datetime import date

import pytest

from simulador.credential_guard import (ENV_API_KEY, ENV_API_SECRET,
                                        ENV_CREDENTIALS_FILE, CredentialError,
                                        HmacSha256Signer, RedactingLogFilter,
                                        SecretValue, ed25519_signer,
                                        load_credentials, redact, rotation_due,
                                        validate_key_permissions)

FAKE = "synthetic-not-a-real-secret-0123456789"


def test_absence_is_the_expected_state_before_p2():
    with pytest.raises(CredentialError, match="credentials_absent"):
        load_credentials(environ={})


def test_environment_pair_loads_and_never_prints():
    creds = load_credentials(environ={ENV_API_KEY: "synthetic-key-id",
                                      ENV_API_SECRET: FAKE})
    assert creds.source == "environment"
    assert creds.algorithm == "ed25519"          # preferred by default
    for rendered in (str(creds.api_secret), repr(creds.api_secret),
                     f"{creds.api_secret}", repr(creds), str(creds)):
        assert FAKE not in rendered and "synthetic-key-id" not in rendered
    assert creds.api_secret.reveal_for_signing() == FAKE


def test_incomplete_or_ambiguous_sources_refused(tmp_path):
    with pytest.raises(CredentialError, match="credentials_incomplete"):
        load_credentials(environ={ENV_API_KEY: "x"})
    with pytest.raises(CredentialError, match="credentials_ambiguous"):
        load_credentials(environ={ENV_API_KEY: "x", ENV_API_SECRET: "y",
                                  ENV_CREDENTIALS_FILE: str(tmp_path / "c")})
    with pytest.raises(CredentialError, match="secret_invalid"):
        SecretValue(" has spaces ")


def _write(path, mode=0o600):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"api_key": "synthetic-key-id",
                                "api_secret": FAKE,
                                "algorithm": "hmac_sha256"}),
                    encoding="utf-8")
    os.chmod(path, mode)
    return path


def test_credential_file_inside_repository_refused_even_via_symlink(tmp_path):
    repo = tmp_path / "repo"
    inside = _write(repo / "creds.json")
    with pytest.raises(CredentialError,
                       match="credentials_inside_repository"):
        load_credentials(environ={ENV_CREDENTIALS_FILE: str(inside)},
                         repo_root=repo)
    link = tmp_path / "outside-link.json"
    link.symlink_to(inside)
    with pytest.raises(CredentialError,
                       match="credentials_inside_repository"):
        load_credentials(environ={ENV_CREDENTIALS_FILE: str(link)},
                         repo_root=repo)


@pytest.mark.skipif(os.name != "posix", reason="POSIX modes")
def test_credential_file_must_be_owner_only(tmp_path):
    loose = _write(tmp_path / "vault" / "creds.json", mode=0o644)
    with pytest.raises(CredentialError,
                       match="credentials_file_permissions"):
        load_credentials(environ={ENV_CREDENTIALS_FILE: str(loose)},
                         repo_root=tmp_path / "repo")
    os.chmod(loose, 0o600)
    creds = load_credentials(environ={ENV_CREDENTIALS_FILE: str(loose)},
                             repo_root=tmp_path / "repo")
    assert creds.source == "file_outside_repo"
    assert creds.algorithm == "hmac_sha256"


def test_secret_never_leaks_through_redaction_or_logs():
    secret = SecretValue(FAKE)
    text = (f"POST /order?symbol=BTCUSDT&signature=abc123&apiKey={FAKE} "
            f'body={{"api_secret": "{FAKE}"}} X-Api-Key: {FAKE} '
            f"bare {FAKE} end")
    cleaned = redact(text, [secret])
    assert FAKE not in cleaned and "abc123" not in cleaned
    assert "BTCUSDT" in cleaned                 # context survives

    record = logging.LogRecord("t", logging.INFO, __file__, 1,
                               "key %s failed", (FAKE,), None)
    assert RedactingLogFilter([secret]).filter(record)
    assert FAKE not in record.getMessage()


def test_key_permissions_fail_closed():
    good = {"withdrawals_enabled": False, "ip_allowlist_enabled": True,
            "trading_enabled": True}
    assert validate_key_permissions(good).ok
    cases = [
        ({**good, "withdrawals_enabled": True},
         "permission_withdrawals_enabled_refused"),
        ({**good, "ip_allowlist_enabled": False},
         "permission_ip_allowlist_enabled_refused"),
        ({"trading_enabled": True},
         "permission_withdrawals_enabled_unreported"),
        ({**good, "margin_borrow_enabled": True},
         "permission_margin_borrow_enabled_refused"),
        ({**good, "withdrawals_enabled": "no"},
         "permission_withdrawals_enabled_unreported"),
    ]
    for record, code in cases:
        verdict = validate_key_permissions(record)
        assert not verdict.ok and code in verdict.codes


def test_hmac_signer_matches_rfc4231_and_ed25519_is_honest():
    # RFC 4231 test case 2 (public vector, not a credential).
    signer = HmacSha256Signer(SecretValue("Jefe"))
    assert signer.sign("what do ya want for nothing?") == \
        "5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843"
    assert "Jefe" not in repr(signer)
    with pytest.raises(CredentialError, match="signer_secret_type"):
        HmacSha256Signer("bare-string")
    with pytest.raises(NotImplementedError, match="ed25519_not_wired"):
        ed25519_signer(None)


def test_rotation_clock():
    assert not rotation_due(date(2027, 1, 1), date(2027, 3, 31))
    assert rotation_due(date(2027, 1, 1), date(2027, 4, 1))
