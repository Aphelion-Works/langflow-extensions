"""Versioned, non-secret provider registry.

The file stores ids, names, variable keys, and optional endpoint metadata.
It never stores API keys. Writes are atomic and keep the previous file as a
sibling backup.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from lfx_custom_providers.identity import (
    MAX_PROVIDERS,
    IdentityError,
    canonical_name_for,
    new_suffix,
    provider_id_for,
    suffix_from_provider_id,
    validate_display_name,
    variable_keys_for,
)
from lfx_custom_providers.protocol import (
    PROTOCOL_OPENAI,
    ProtocolError,
    normalize_protocol,
)
from lfx_custom_providers.urls import ApiRootError, normalize_api_root

SCHEMA_VERSION = 1
_AUTH_HEADER_TOKEN = re.compile(r"^[!#$%&'*+.^_`|~0-9A-Za-z-]+$")
_SECRET_FIELDS = frozenset(
    {
        "access_token",
        "api_key",
        "apikey",
        "authorization",
        "password",
        "secret",
        "token",
    }
)


class RegistryError(Exception):
    """The registry cannot be read or changed."""

    def __init__(self, message: str, *, code: int = 2) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class Provider:
    """One registered endpoint. Identity fields never change after creation."""

    id: str
    canonical_name: str
    display_name: str
    kind: str
    base_url_variable: str
    api_key_variable: str
    base_url: str | None = None
    tool_calling: bool = False
    auth_header_name: str | None = None
    protocol: str = PROTOCOL_OPENAI

    def public_dict(self, *, include_endpoints: bool) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "id": self.id,
            "canonical_name": self.canonical_name,
            "display_name": self.display_name,
            "kind": self.kind,
            "base_url_variable": self.base_url_variable,
            "api_key_variable": self.api_key_variable,
            "capabilities": {
                "chat": True,
                "tool_calling": self.tool_calling,
                "embeddings": False,
            },
        }
        if include_endpoints and self.base_url:
            payload["base_url"] = self.base_url
        if self.auth_header_name:
            payload["auth_header_name"] = self.auth_header_name
        if self.protocol != PROTOCOL_OPENAI:
            payload["protocol"] = self.protocol
        return payload


class Registry:
    """The on-disk provider list for one config file."""

    def __init__(self, path: Path, providers: list[Provider] | None = None) -> None:
        self.path = path
        self.providers = list(providers or [])

    @classmethod
    def load(cls, path: Path) -> Registry:
        if not path.exists():
            return cls(path)
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise RegistryError(f"Could not read the provider registry: {exc}") from exc
        return cls(path, _providers_from_document(raw))

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "schema_version": SCHEMA_VERSION,
            "providers": [
                item.public_dict(include_endpoints=True) for item in self.providers
            ],
        }
        text = json.dumps(payload, indent=2, sort_keys=True) + "\n"
        temporary = self.path.with_suffix(self.path.suffix + ".tmp")
        temporary.write_text(text, encoding="utf-8")
        if self.path.exists():
            backup = self.path.with_suffix(self.path.suffix + ".bak")
            os.replace(self.path, backup)
        os.replace(temporary, self.path)

    def add(
        self,
        display_name: str,
        *,
        base_url: str | None = None,
        auth_header_name: str | None = None,
        protocol: str | None = None,
    ) -> Provider:
        if len(self.providers) >= MAX_PROVIDERS:
            raise RegistryError(
                f"Refusing to register more than {MAX_PROVIDERS} providers."
            )
        try:
            cleaned = validate_display_name(display_name, taken=self._taken_names())
        except IdentityError as exc:
            raise RegistryError(str(exc)) from exc
        normalized = _optional_base_url(base_url)
        header_name = _optional_auth_header_name(auth_header_name)
        wire_protocol = _optional_protocol(protocol)
        suffix = self._unique_suffix()
        provider = Provider(
            id=provider_id_for(suffix),
            canonical_name=canonical_name_for(suffix),
            display_name=cleaned,
            kind="openai_compatible",
            base_url_variable=variable_keys_for(suffix)[0],
            api_key_variable=variable_keys_for(suffix)[1],
            base_url=normalized,
            auth_header_name=header_name,
            protocol=wire_protocol,
        )
        self._reject_key_collision(provider)
        self.providers.append(provider)
        return provider

    def rename(self, provider_id: str, display_name: str) -> Provider:
        index = self._index(provider_id)
        current = self.providers[index]
        taken = self._taken_names()
        taken.discard(current.display_name.casefold())
        taken.discard(current.canonical_name.casefold())
        try:
            cleaned = validate_display_name(display_name, taken=taken)
        except IdentityError as exc:
            raise RegistryError(str(exc)) from exc
        renamed = Provider(
            id=current.id,
            canonical_name=current.canonical_name,
            display_name=cleaned,
            kind=current.kind,
            base_url_variable=current.base_url_variable,
            api_key_variable=current.api_key_variable,
            base_url=current.base_url,
            tool_calling=current.tool_calling,
            auth_header_name=current.auth_header_name,
            protocol=current.protocol,
        )
        self.providers[index] = renamed
        return renamed

    def update_base_url(self, provider_id: str, base_url: str | None) -> Provider:
        index = self._index(provider_id)
        current = self.providers[index]
        normalized = _optional_base_url(base_url)
        updated = Provider(
            id=current.id,
            canonical_name=current.canonical_name,
            display_name=current.display_name,
            kind=current.kind,
            base_url_variable=current.base_url_variable,
            api_key_variable=current.api_key_variable,
            base_url=normalized,
            tool_calling=current.tool_calling,
            auth_header_name=current.auth_header_name,
            protocol=current.protocol,
        )
        self.providers[index] = updated
        return updated

    def update_protocol(self, provider_id: str, protocol: str | None) -> Provider:
        index = self._index(provider_id)
        current = self.providers[index]
        updated = Provider(
            id=current.id,
            canonical_name=current.canonical_name,
            display_name=current.display_name,
            kind=current.kind,
            base_url_variable=current.base_url_variable,
            api_key_variable=current.api_key_variable,
            base_url=current.base_url,
            tool_calling=current.tool_calling,
            auth_header_name=current.auth_header_name,
            protocol=_optional_protocol(protocol),
        )
        self.providers[index] = updated
        return updated

    def update_auth_header(
        self, provider_id: str, auth_header_name: str | None
    ) -> Provider:
        index = self._index(provider_id)
        current = self.providers[index]
        updated = Provider(
            id=current.id,
            canonical_name=current.canonical_name,
            display_name=current.display_name,
            kind=current.kind,
            base_url_variable=current.base_url_variable,
            api_key_variable=current.api_key_variable,
            base_url=current.base_url,
            tool_calling=current.tool_calling,
            auth_header_name=_optional_auth_header_name(auth_header_name),
            protocol=current.protocol,
        )
        self.providers[index] = updated
        return updated

    def remove(self, provider_id: str) -> Provider:
        index = self._index(provider_id)
        return self.providers.pop(index)

    def export_document(self, *, include_endpoints: bool) -> dict[str, Any]:
        return {
            "schema_version": SCHEMA_VERSION,
            "providers": [
                item.public_dict(include_endpoints=include_endpoints)
                for item in self.providers
            ],
        }

    def import_document(self, document: object) -> list[Provider]:
        incoming = _providers_from_document(document)
        if not incoming:
            raise RegistryError("Import file does not contain any providers.")
        existing = {item.id for item in self.providers}
        overlap = [item.id for item in incoming if item.id in existing]
        if overlap:
            raise RegistryError(
                "Import refused because these ids already exist: "
                + ", ".join(overlap)
                + ". Existing providers were not replaced."
            )
        taken = self._taken_names()
        for item in incoming:
            folded = item.display_name.casefold()
            if folded in taken:
                raise RegistryError(
                    f"Import refused because {item.display_name!r} is already used."
                )
            taken.add(folded)
            taken.add(item.canonical_name.casefold())
            self._reject_key_collision(item)
        if len(self.providers) + len(incoming) > MAX_PROVIDERS:
            raise RegistryError(
                f"Import would exceed the {MAX_PROVIDERS} provider safety bound."
            )
        self.providers.extend(incoming)
        return incoming

    def get(self, provider_id: str) -> Provider:
        return self.providers[self._index(provider_id)]

    def _index(self, provider_id: str) -> int:
        for index, item in enumerate(self.providers):
            if item.id == provider_id:
                return index
        raise RegistryError(f"No provider with id {provider_id!r}.")

    def _taken_names(self) -> set[str]:
        taken: set[str] = set()
        for item in self.providers:
            taken.add(item.display_name.casefold())
            taken.add(item.canonical_name.casefold())
        return taken

    def _unique_suffix(self) -> str:
        used = {item.id for item in self.providers}
        for _ in range(20):
            suffix = new_suffix()
            if provider_id_for(suffix) not in used:
                return suffix
        raise RegistryError("Could not allocate a unique provider id.")

    def _reject_key_collision(self, provider: Provider) -> None:
        keys = {
            item.base_url_variable for item in self.providers if item.id != provider.id
        }
        keys.update(
            item.api_key_variable for item in self.providers if item.id != provider.id
        )
        if provider.base_url_variable in keys or provider.api_key_variable in keys:
            raise RegistryError("Provider variable keys must be unique.")


def _optional_protocol(protocol: str | None) -> str:
    try:
        return normalize_protocol(protocol)
    except ProtocolError as exc:
        raise RegistryError(str(exc)) from exc


def _optional_auth_header_name(auth_header_name: str | None) -> str | None:
    if auth_header_name is None or not str(auth_header_name).strip():
        return None
    cleaned = str(auth_header_name).strip()
    if not _AUTH_HEADER_TOKEN.fullmatch(cleaned):
        raise RegistryError("auth_header_name must be a valid HTTP header name token.")
    return cleaned


def _optional_base_url(base_url: str | None) -> str | None:
    if base_url is None or not str(base_url).strip():
        return None
    try:
        return normalize_api_root(base_url)
    except ApiRootError as exc:
        raise RegistryError(str(exc)) from exc


def _providers_from_document(raw: object) -> list[Provider]:
    if not isinstance(raw, dict):
        raise RegistryError("Provider registry must be a JSON object.")
    _reject_secret_fields(raw)
    if raw.get("schema_version") != SCHEMA_VERSION:
        raise RegistryError("Provider registry schema_version must be 1.")
    rows = raw.get("providers")
    if not isinstance(rows, list):
        raise RegistryError("Provider registry must contain a providers list.")
    providers: list[Provider] = []
    seen: set[str] = set()
    for row in rows:
        provider = _provider_from_row(row)
        if provider.id in seen:
            raise RegistryError(f"Duplicate provider id {provider.id}.")
        seen.add(provider.id)
        providers.append(provider)
    if len(providers) > MAX_PROVIDERS:
        raise RegistryError(
            f"Provider registry exceeds the {MAX_PROVIDERS} provider safety bound."
        )
    return providers


def _provider_from_row(row: object) -> Provider:
    if not isinstance(row, dict):
        raise RegistryError("Each provider must be a JSON object.")
    _reject_secret_fields(row)
    provider_id = row.get("id")
    if not isinstance(provider_id, str):
        raise RegistryError("Each provider needs a string id.")
    try:
        suffix = suffix_from_provider_id(provider_id)
        expected_name = canonical_name_for(suffix)
        expected_keys = variable_keys_for(suffix)
    except IdentityError as exc:
        raise RegistryError(str(exc)) from exc
    if row.get("canonical_name") != expected_name:
        raise RegistryError(
            f"Canonical name for {provider_id} does not match its id and cannot be imported."
        )
    if row.get("kind") != "openai_compatible":
        raise RegistryError(f"Provider {provider_id} is not openai_compatible.")
    if (
        row.get("base_url_variable") != expected_keys[0]
        or row.get("api_key_variable") != expected_keys[1]
    ):
        raise RegistryError(f"Variable keys for {provider_id} do not match its id.")
    display_name = row.get("display_name")
    try:
        cleaned = validate_display_name(
            display_name if isinstance(display_name, str) else "",
            taken=set(),
        )
    except IdentityError as exc:
        raise RegistryError(str(exc)) from exc
    base_url = row.get("base_url")
    normalized = None
    if base_url is not None:
        normalized = _optional_base_url(base_url if isinstance(base_url, str) else "")
    capabilities = row.get("capabilities") or {}
    if not isinstance(capabilities, dict):
        raise RegistryError("Provider capabilities must be an object.")
    if capabilities.get("embeddings") is True:
        raise RegistryError("Embeddings are not enabled for custom providers.")
    tool_calling = capabilities.get("tool_calling") is True
    header_raw = row.get("auth_header_name")
    header_name = None
    if header_raw is not None:
        if not isinstance(header_raw, str):
            raise RegistryError(
                f"auth_header_name for {provider_id} must be a string when set."
            )
        header_name = _optional_auth_header_name(header_raw)
    protocol = _optional_protocol(row.get("protocol"))
    return Provider(
        id=provider_id,
        canonical_name=expected_name,
        display_name=cleaned,
        kind="openai_compatible",
        base_url_variable=expected_keys[0],
        api_key_variable=expected_keys[1],
        base_url=normalized,
        tool_calling=tool_calling,
        auth_header_name=header_name,
        protocol=protocol,
    )


def _reject_secret_fields(payload: dict[str, Any]) -> None:
    found = sorted(_SECRET_FIELDS.intersection(payload))
    if found:
        raise RegistryError(
            "Provider config must not contain credential fields: " + ", ".join(found)
        )
