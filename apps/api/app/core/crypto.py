"""Envelope encryption for secrets stored in the database (users' provider API keys).

Each secret is encrypted with its own random 256-bit data key (AES-256-GCM). The data
key is then encrypted ("wrapped") with a master key derived from a server secret
(``COMPRESSO_CREDENTIALS_SECRET``, kept in AWS Secrets Manager in production). Both
layers bind a context string (workspace and provider) as associated data, so a stored
ciphertext cannot be moved to another workspace or provider and still decrypt.

Master keys are versioned. New secrets use the current version; older versions stay
readable while they are listed in ``COMPRESSO_CREDENTIALS_PREVIOUS_SECRETS``, so the
master secret can be rotated without losing stored keys.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

NONCE_BYTES = 12
MIN_SECRET_CHARS = 32


class CredentialsUnavailable(Exception):
    """No master secret is configured, or the stored version is no longer known."""


class DecryptionFailed(Exception):
    """The ciphertext, its context or the master key does not match."""


@dataclass(frozen=True, slots=True)
class Sealed:
    key_version: int
    wrapped_key: bytes
    nonce: bytes
    ciphertext: bytes


def derive_master_key(secret: str, version: int) -> bytes:
    if len(secret) < MIN_SECRET_CHARS:
        raise ValueError(f"The credentials secret must be at least {MIN_SECRET_CHARS} characters.")
    return HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=None,
        info=f"compresso-credentials-v{version}".encode(),
    ).derive(secret.encode())


class CredentialCipher:
    def __init__(self, master_keys: dict[int, bytes], current_version: int) -> None:
        if current_version not in master_keys:
            raise ValueError("The current key version has no master key.")
        self._keys = master_keys
        self.current_version = current_version

    @classmethod
    def from_secrets(
        cls, current: str, current_version: int, previous: dict[int, str] | None = None
    ) -> CredentialCipher:
        keys = {v: derive_master_key(s, v) for v, s in (previous or {}).items()}
        keys[current_version] = derive_master_key(current, current_version)
        return cls(keys, current_version)

    def seal(self, plaintext: str, context: str) -> Sealed:
        data_key = AESGCM.generate_key(bit_length=256)
        nonce = os.urandom(NONCE_BYTES)
        ciphertext = AESGCM(data_key).encrypt(nonce, plaintext.encode(), context.encode())
        wrap_nonce = os.urandom(NONCE_BYTES)
        wrapped = AESGCM(self._keys[self.current_version]).encrypt(
            wrap_nonce, data_key, f"data-key:{context}".encode()
        )
        return Sealed(self.current_version, wrap_nonce + wrapped, nonce, ciphertext)

    def open(self, sealed: Sealed, context: str) -> str:
        master = self._keys.get(sealed.key_version)
        if master is None:
            raise CredentialsUnavailable(
                f"Master key version {sealed.key_version} is not configured."
            )
        wrap_nonce, wrapped = sealed.wrapped_key[:NONCE_BYTES], sealed.wrapped_key[NONCE_BYTES:]
        try:
            data_key = AESGCM(master).decrypt(wrap_nonce, wrapped, f"data-key:{context}".encode())
            plaintext = AESGCM(data_key).decrypt(sealed.nonce, sealed.ciphertext, context.encode())
        except InvalidTag as exc:
            raise DecryptionFailed("The stored secret could not be decrypted.") from exc
        return plaintext.decode()
