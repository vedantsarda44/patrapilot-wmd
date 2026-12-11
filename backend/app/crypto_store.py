"""Authenticated encryption for locally retained case payloads.

Production keys are injected from a deployment secret manager. Local Windows
development keys are wrapped with current-user DPAPI; other development hosts
use a private-permission key file and must not store real applicant records.
"""

from __future__ import annotations

import base64
import ctypes
import json
import os
import re
import secrets
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM


class StorageSecurityError(RuntimeError):
    pass


_KEY_ID = re.compile(r"^[A-Za-z0-9._-]{1,32}$")
_ENVELOPE = "pp1"
_DPAPI_PREFIX = b"PDP1"


def _dpapi(data: bytes, *, protect: bool) -> bytes:
    if os.name != "nt":
        raise StorageSecurityError("Windows DPAPI is unavailable on this platform.")

    class DataBlob(ctypes.Structure):
        _fields_ = [("cbData", ctypes.c_ulong), ("pbData", ctypes.POINTER(ctypes.c_ubyte))]

    source = ctypes.create_string_buffer(data)
    source_blob = DataBlob(len(data), ctypes.cast(source, ctypes.POINTER(ctypes.c_ubyte)))
    target_blob = DataBlob()
    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    description = ctypes.c_wchar_p("PatraPilot local case key")
    if protect:
        ok = crypt32.CryptProtectData(
            ctypes.byref(source_blob), description, None, None, None, 0x1, ctypes.byref(target_blob)
        )
    else:
        ok = crypt32.CryptUnprotectData(
            ctypes.byref(source_blob), None, None, None, None, 0x1, ctypes.byref(target_blob)
        )
    if not ok:
        raise StorageSecurityError("Windows could not protect the local case key for this user.")
    try:
        return ctypes.string_at(target_blob.pbData, target_blob.cbData)
    finally:
        kernel32.LocalFree(ctypes.cast(target_blob.pbData, ctypes.c_void_p))


def _read_or_create_development_key(path: Path) -> bytes:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        encoded = path.read_bytes()
        if encoded.startswith(_DPAPI_PREFIX):
            return _dpapi(encoded[len(_DPAPI_PREFIX):], protect=False)
        if os.name == "nt":
            raise StorageSecurityError("The local key file is not DPAPI protected; refusing to use it on Windows.")
        try:
            path.chmod(0o600)
        except OSError as exc:
            raise StorageSecurityError("Could not restrict permissions on the local development key.") from exc
        if len(encoded) != 32:
            raise StorageSecurityError("The local development key has an invalid length.")
        return encoded

    key = secrets.token_bytes(32)
    protected = _DPAPI_PREFIX + _dpapi(key, protect=True) if os.name == "nt" else key
    temporary = path.with_name(path.name + f".{secrets.token_hex(6)}.tmp")
    try:
        with open(temporary, "xb") as output:
            output.write(protected)
            output.flush()
            os.fsync(output.fileno())
        if os.name != "nt":
            temporary.chmod(0o600)
        try:
            os.replace(temporary, path)
        except OSError:
            if path.exists():
                temporary.unlink(missing_ok=True)
                return _read_or_create_development_key(path)
            raise
    finally:
        temporary.unlink(missing_ok=True)
    return key


class PayloadKeyring:
    def __init__(self, keys: dict[str, bytes], active_key_id: str):
        if active_key_id not in keys:
            raise StorageSecurityError("The active case-encryption key ID is not present in the keyring.")
        self.keys = keys
        self.active_key_id = active_key_id

    @property
    def development_key(self):
        return self.active_key_id.startswith("local-")

    @classmethod
    def from_environment(cls, database_path: Path, *, production: bool):
        configured = os.environ.get("PATRA_CASE_ENCRYPTION_KEYS")
        if configured:
            try:
                encoded_keys = json.loads(configured)
                if not isinstance(encoded_keys, dict) or not encoded_keys:
                    raise ValueError("The keyring must be a non-empty JSON object.")
                keys = {}
                for key_id, encoded_key in encoded_keys.items():
                    if not isinstance(key_id, str) or not _KEY_ID.fullmatch(key_id):
                        raise ValueError("Invalid key ID.")
                    if not isinstance(encoded_key, str):
                        raise ValueError("Invalid key value.")
                    raw = base64.b64decode(encoded_key, validate=True)
                    if len(raw) != 32:
                        raise ValueError("AES-256 keys must decode to exactly 32 bytes.")
                    keys[key_id] = raw
                active = os.environ.get("PATRA_CASE_ENCRYPTION_ACTIVE_KEY_ID", next(iter(keys)))
                return cls(keys, active)
            except (ValueError, TypeError, json.JSONDecodeError) as exc:
                raise StorageSecurityError("PATRA_CASE_ENCRYPTION_KEYS is invalid; expected key IDs and base64 AES-256 keys.") from exc

        if production:
            raise StorageSecurityError(
                "Production requires PATRA_CASE_ENCRYPTION_KEYS injected from a managed secret store."
            )
        key_path = database_path.with_name(database_path.name + ".key")
        return cls({"local-dpapi" if os.name == "nt" else "local-file": _read_or_create_development_key(key_path)},
                   "local-dpapi" if os.name == "nt" else "local-file")

    def encrypt(self, case_id: str, payload: dict) -> str:
        key_id = self.active_key_id
        nonce = secrets.token_bytes(12)
        aad = f"patrapilot.case.v1:{case_id}".encode("utf-8")
        plaintext = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        ciphertext = AESGCM(self.keys[key_id]).encrypt(nonce, plaintext, aad)
        token = base64.urlsafe_b64encode(nonce + ciphertext).decode("ascii").rstrip("=")
        return f"{_ENVELOPE}.{key_id}.{token}"

    def decrypt(self, case_id: str, envelope: str) -> dict:
        try:
            version, key_id, token = envelope.split(".", 2)
            if version != _ENVELOPE or key_id not in self.keys:
                raise ValueError("Unsupported envelope or key ID.")
            raw = base64.urlsafe_b64decode(token + "=" * (-len(token) % 4))
            nonce, ciphertext = raw[:12], raw[12:]
            if len(nonce) != 12 or not ciphertext:
                raise ValueError("Malformed encrypted payload.")
            aad = f"patrapilot.case.v1:{case_id}".encode("utf-8")
            plaintext = AESGCM(self.keys[key_id]).decrypt(nonce, ciphertext, aad)
            value = json.loads(plaintext)
            if not isinstance(value, dict) or value.get("id") != case_id:
                raise ValueError("Encrypted case identity does not match its row.")
            return value
        except Exception as exc:
            if isinstance(exc, StorageSecurityError):
                raise
            raise StorageSecurityError("The case payload could not be authenticated or decrypted.") from exc

