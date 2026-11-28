"""Sign-in to Microsoft Graph as the API's app registration, with a Key Vault certificate.

The app registration lives in the External ID tenant; the managed identities in
the home tenant, and Entra does not allow one as credential for the other
(AADSTS700236). So the API proves who it is with a certificate:

- Terraform creates `graph-api-cert` in Key Vault with a key that cannot be
  exported. Only the public part is uploaded to the app registration.
- The API writes a short client assertion (a JWT), Key Vault signs it, and
  Entra exchanges it for a Graph token. The private key never leaves the vault.
- Key Vault renews the certificate 30 days before expiry. Until the new public
  part is uploaded, Entra rejects it, so the previous version is used instead
  and admins see a warning (Admin -> Maintenance).

Same method locally (az login) and in Azure (managed identity).
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import logging
import threading
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from azure.core.credentials import AccessToken
from azure.core.exceptions import ClientAuthenticationError, HttpResponseError, ResourceNotFoundError
from azure.identity import ClientAssertionCredential, DefaultAzureCredential
from azure.keyvault.certificates import CertificateClient
from azure.keyvault.keys.crypto import CryptographyClient, SignatureAlgorithm

from app.config import get_settings

logger = logging.getLogger(__name__)

ASSERTION_LIFETIME = 600  # seconds
# Entra does not know this key: the renewed certificate is not uploaded yet.
UNKNOWN_KEY_CODES = ("AADSTS700027", "AADSTS700024")
WARN_DAYS = 30


class SignInNotConfigured(RuntimeError):
    """Graph sign-in cannot work until someone fixes the setup. Safe to log: never holds a token or assertion."""


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def build_assertion(
    client_id: str, token_url: str, cert_sha256: bytes, sign: Callable[[bytes], bytes], now: float | None = None
) -> str:
    """RS256 client assertion. `sign` gets the SHA-256 digest of the signing input
    and returns the raw RSA signature (Key Vault in production, a local key in tests)."""
    now = int(time.time() if now is None else now)
    header = {"alg": "RS256", "typ": "JWT", "x5t#S256": _b64url(cert_sha256)}
    claims = {
        "iss": client_id,
        "sub": client_id,
        "aud": token_url,
        "jti": str(uuid.uuid4()),
        "nbf": now,
        "exp": now + ASSERTION_LIFETIME,
    }
    signing_input = f"{_b64url(json.dumps(header).encode())}.{_b64url(json.dumps(claims).encode())}"
    signature = sign(hashlib.sha256(signing_input.encode()).digest())
    return f"{signing_input}.{_b64url(signature)}"


@dataclass(frozen=True)
class CertVersion:
    version: str
    key_id: str  # the key of exactly this version, so Key Vault signs with it
    sha256: bytes
    thumbprint: str  # SHA-1, as shown in the portal
    expires_on: datetime
    created_on: datetime


@dataclass(frozen=True)
class CertStatus:
    in_use: CertVersion | None
    renewal_waiting: CertVersion | None  # newer version Entra rejected: not uploaded yet
    warning: str | None


def usable_versions(client: CertificateClient, name: str, now: datetime) -> list[CertVersion]:
    """Enabled, unexpired versions, newest first, at most two (current and the one it replaced)."""
    props = [
        p
        for p in client.list_properties_of_certificate_versions(name)
        if p.enabled and p.expires_on and p.expires_on > now and p.created_on
    ]
    props.sort(key=lambda p: p.created_on, reverse=True)
    versions = []
    for p in props[:2]:
        cert = client.get_certificate_version(name, p.version)
        versions.append(
            CertVersion(
                version=p.version,
                key_id=cert.key_id,
                sha256=hashlib.sha256(bytes(cert.cer)).digest(),
                thumbprint=bytes(p.x509_thumbprint).hex().upper(),
                expires_on=p.expires_on,
                created_on=p.created_on,
            )
        )
    return versions


class GraphSignIn:
    """Picks the certificate version Entra accepts and hands out cached Graph tokens.

    The Key Vault SDK and the credential are synchronous; calls run in a worker
    thread so the event loop never waits on them. Tokens are cached by the
    credential, so Key Vault is asked to sign about once an hour.
    """

    def __init__(
        self,
        vault_url: str,
        cert_name: str,
        tenant_id: str,
        client_id: str,
        vault_credential=None,
        certificate_client=None,
        assertion_credential=ClientAssertionCredential,
        crypto_client=CryptographyClient,
    ):
        self._vault_url = vault_url
        self._cert_name = cert_name
        self._tenant_id = tenant_id
        self._client_id = client_id
        self._token_url = f"https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/token"
        self._vault_credential = vault_credential
        self._certificates = certificate_client
        self._assertion_credential = assertion_credential
        self._crypto_client = crypto_client
        self._lock = threading.Lock()
        self._versions: list[CertVersion] = []
        self._chosen: tuple[CertVersion, ClientAssertionCredential] | None = None
        self._rejected: CertVersion | None = None

    # --- setup -------------------------------------------------------------

    def _vault(self):
        if not self._vault_url:
            raise SignInNotConfigured("KEY_VAULT_URL is empty: Graph signs in with a Key Vault certificate")
        if self._vault_credential is None:
            self._vault_credential = DefaultAzureCredential()
        if self._certificates is None:
            self._certificates = CertificateClient(self._vault_url, self._vault_credential)
        return self._certificates

    def _load_versions(self) -> list[CertVersion]:
        try:
            versions = usable_versions(self._vault(), self._cert_name, datetime.now(UTC))
        except ResourceNotFoundError:
            raise SignInNotConfigured(
                f"Key Vault {self._vault_url} has no certificate '{self._cert_name}' (see docs/secrets.md)"
            ) from None
        except ClientAuthenticationError:
            raise SignInNotConfigured(
                f"Could not sign in to Key Vault {self._vault_url}: run `az login` locally, "
                "or check the app's managed identity in Azure"
            ) from None
        except HttpResponseError as err:
            raise SignInNotConfigured(
                f"Key Vault {self._vault_url} refused certificate '{self._cert_name}' (HTTP {err.status_code}): "
                "check the 'Key Vault Certificate User' role"
            ) from None
        if not versions:
            raise SignInNotConfigured(f"Certificate '{self._cert_name}' has no enabled, unexpired version")
        return versions

    def _credential_for(self, version: CertVersion) -> ClientAssertionCredential:
        signer = self._crypto_client(version.key_id, self._vault_credential)

        def assertion() -> str:
            try:
                return build_assertion(
                    self._client_id,
                    self._token_url,
                    version.sha256,
                    lambda digest: signer.sign(SignatureAlgorithm.rs256, digest).signature,
                )
            except HttpResponseError as err:
                raise SignInNotConfigured(
                    f"Key Vault refused to sign with '{self._cert_name}' (HTTP {err.status_code}): "
                    "check the 'Key Vault Crypto User' role on its key"
                ) from None

        return self._assertion_credential(self._tenant_id, self._client_id, assertion)

    # --- tokens ------------------------------------------------------------

    def _try(self, version: CertVersion, scope: str) -> tuple[ClientAssertionCredential, AccessToken] | None:
        """Token with this version, or None if Entra does not know its key."""
        credential = self._credential_for(version)
        try:
            return credential, credential.get_token(scope)
        except ClientAuthenticationError as err:
            credential.close()
            if any(code in str(err) for code in UNKNOWN_KEY_CODES):
                return None
            raise SignInNotConfigured(f"Entra refused the Graph sign-in: {_aadsts(err)}") from None

    def get_token_sync(self, scope: str) -> AccessToken:
        with self._lock:
            if self._chosen is None:
                self._versions = self._load_versions()
                self._rejected = None
                for version in self._versions:
                    result = self._try(version, scope)
                    if result is not None:
                        self._chosen = (version, result[0])
                        if version is not self._versions[0]:
                            self._rejected = self._versions[0]
                            logger.warning(
                                "Graph certificate %s (thumbprint %s) is not uploaded to the app registration yet; "
                                "using the previous version until it is",
                                self._cert_name,
                                self._rejected.thumbprint,
                            )
                        return result[1]
                raise SignInNotConfigured(
                    f"Entra knows none of the versions of certificate '{self._cert_name}' "
                    f"(thumbprints {', '.join(v.thumbprint for v in self._versions)}): "
                    "upload the public certificate to the API app registration (docs/secrets.md)"
                )
            version, credential = self._chosen
        try:
            return credential.get_token(scope)
        except ClientAuthenticationError as err:
            with self._lock:
                self._chosen = None  # e.g. the uploaded certificate was removed: pick again next time
            raise SignInNotConfigured(f"Entra refused the Graph sign-in: {_aadsts(err)}") from None

    async def get_token(self, scope: str) -> AccessToken:
        return await asyncio.to_thread(self.get_token_sync, scope)

    # --- status for admins --------------------------------------------------

    def status(self, now: datetime | None = None) -> CertStatus:
        now = now or datetime.now(UTC)
        in_use = self._chosen[0] if self._chosen else None
        warning = None
        if self._rejected is not None and in_use is not None:
            warning = (
                f"The renewed certificate (thumbprint {self._rejected.thumbprint}) is not uploaded yet. "
                f"The old one works until {in_use.expires_on:%d %b %Y}."
            )
        elif in_use and in_use.expires_on - now < timedelta(days=WARN_DAYS):
            warning = f"The certificate expires on {in_use.expires_on:%d %b %Y} and has not been renewed."
        return CertStatus(in_use=in_use, renewal_waiting=self._rejected, warning=warning)

    async def check(self, scope: str) -> CertStatus:
        """For the admin page: sign in now (picking again if a renewal was waiting) and report."""
        if self._rejected is not None:
            self.reset()  # maybe the renewed certificate has been uploaded since
        await self.get_token(scope)
        return self.status()

    def reset(self) -> None:
        """Pick the version again on next use (e.g. after the renewed certificate was uploaded)."""
        with self._lock:
            if self._chosen:
                self._chosen[1].close()
            self._chosen = None

    def close(self) -> None:
        self.reset()
        if self._certificates is not None:
            self._certificates.close()
        if self._vault_credential is not None:
            self._vault_credential.close()


def _aadsts(err: ClientAuthenticationError) -> str:
    """Only the AADSTS code and its first sentence: the error text never holds a token, but stays short."""
    text = str(err.message or err)
    start = text.find("AADSTS")
    return text[start:].split(".")[0] if start >= 0 else type(err).__name__


_signin: GraphSignIn | None = None


def get_signin() -> GraphSignIn:
    global _signin
    if _signin is None:
        s = get_settings()
        _signin = GraphSignIn(s.key_vault_url, s.graph_cert_name, s.auth_tenant_id, s.auth_api_client_id)
    return _signin


def close() -> None:
    global _signin
    if _signin is not None:
        _signin.close()
        _signin = None
