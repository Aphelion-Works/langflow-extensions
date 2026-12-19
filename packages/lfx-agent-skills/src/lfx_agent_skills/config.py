"""Operator-controlled repository configuration.

Nothing in this module is an agent-controlled argument. Tokens are accepted
only so a component can pass a resolved secret into the client; they are
omitted from ``repr`` and from export helpers.
"""

from __future__ import annotations

import ipaddress
import os
import re
import socket
from dataclasses import dataclass
from typing import Callable

from lfx_agent_skills.errors import ConfigError
from lfx_agent_skills.redaction import fingerprint, redact

_OWNER_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$")
_REPO_RE = re.compile(r"^[A-Za-z0-9._-]{1,100}$")
_REF_RE = re.compile(r"^[A-Za-z0-9._/-]{1,255}$")
_HOST_RE = re.compile(
    r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)*$"
)
_ENV_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,127}$")
_EXT_RE = re.compile(r"^[a-z0-9]{1,8}$")

DEFAULT_API_HOST = "api.github.com"
DEFAULT_GITLAB_API_HOST = "gitlab.com"
GIT_HOSTS = frozenset({"github", "gitlab"})
DEFAULT_EXTENSIONS = frozenset(
    {"md", "txt", "yaml", "yml", "json", "csv", "toml", "rst"}
)
LOOPBACK_HOSTS = frozenset({"localhost", "127.0.0.1"})
MAX_RESOURCE_BYTES_CEILING = 512 * 1024
MAX_SKILLS_CEILING = 200
MAX_TREE_ENTRIES = 5000
MAX_DEPTH = 6

Resolver = Callable[..., list]


@dataclass(frozen=True)
class Endpoint:
    """A validated GitHub API destination. The model cannot set this."""

    host: str
    port: int
    https: bool

    @property
    def origin(self) -> str:
        scheme = "https" if self.https else "http"
        if (self.https and self.port == 443) or (not self.https and self.port == 80):
            return f"{scheme}://{self.host}"
        return f"{scheme}://{self.host}:{self.port}"


@dataclass(frozen=True)
class SkillSource:
    """One approved repository, root, revision policy, and credential."""

    git_host: str
    endpoint: Endpoint
    owner: str
    repo: str
    requested_ref: str
    skills_root: str
    token: str | None
    timeout_seconds: float
    ttl_seconds: int
    refresh: bool
    allow_stale: bool
    invalidate_cache: bool
    max_resource_bytes: int
    allowed_extensions: frozenset[str]
    max_skills: int
    max_tree_entries: int
    max_depth: int

    @property
    def repository(self) -> str:
        return f"{self.owner}/{self.repo}"

    @property
    def auth_fingerprint(self) -> str:
        return fingerprint(self.token)

    def __repr__(self) -> str:
        auth = "token" if self.token else "public"
        return (
            f"SkillSource(repository={self.repository!r}, ref={self.requested_ref!r}, "
            f"root={self.skills_root!r}, auth={auth})"
        )


def parse_repository(value: str) -> tuple[str, str]:
    """Split an ``owner/name`` repository. Reject URLs and extra segments."""

    text = (value or "").strip()
    if (
        text.startswith(("http://", "https://", "git@", "ssh://"))
        or "\\" in text
        or "@" in text
    ):
        raise ConfigError(
            "Repository must be owner/name, not a URL or credential.",
            code="invalid-repository",
        )
    parts = text.split("/")
    if (
        len(parts) != 2
        or not _OWNER_RE.fullmatch(parts[0])
        or not _REPO_RE.fullmatch(parts[1])
    ):
        raise ConfigError(
            "Repository must look like owner/name using the forge's name rules.",
            code="invalid-repository",
        )
    if parts[1] in {".", ".."}:
        raise ConfigError("Repository name is not valid.", code="invalid-repository")
    return parts[0], parts[1]


def parse_git_ref(value: str) -> str:
    """Accept a branch, tag, or commit. Reject traversal and URL forms."""

    ref = (value or "").strip()
    if (
        not _REF_RE.fullmatch(ref)
        or ".." in ref
        or "//" in ref
        or ref.startswith("/")
        or ref.endswith("/")
        or ref.startswith("-")
        or "@{" in ref
        or ref.endswith(".lock")
    ):
        raise ConfigError(
            "Git reference must be a branch, tag, or commit without traversal or URL syntax.",
            code="invalid-ref",
        )
    return ref


def parse_extensions(value: str | None) -> frozenset[str]:
    """Parse a comma-separated extension allowlist. Empty means the default."""

    if value is None or not str(value).strip():
        return DEFAULT_EXTENSIONS
    parts = [
        part.strip().lower().lstrip(".")
        for part in str(value).split(",")
        if part.strip()
    ]
    if (
        not parts
        or len(parts) > 20
        or any(_EXT_RE.fullmatch(part) is None for part in parts)
    ):
        raise ConfigError(
            "Allowed extensions must be a comma-separated list of short text extensions.",
            code="invalid-extensions",
        )
    return frozenset(parts)


def _as_bool(value: object, *, default: bool) -> bool:
    if value is None or value == "":
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"1", "true", "yes", "on"}:
            return True
        if lowered in {"0", "false", "no", "off"}:
            return False
    raise ConfigError("Expected a boolean configuration value.", code="invalid-config")


def _as_int(
    value: object, *, default: int, minimum: int, maximum: int, code: str
) -> int:
    if value is None or value == "":
        number = default
    else:
        try:
            number = int(value)
        except (TypeError, ValueError):
            raise ConfigError(
                "Expected an integer configuration value.", code=code
            ) from None
    if number < minimum or number > maximum:
        raise ConfigError(
            f"Configuration value must be between {minimum} and {maximum}.",
            code=code,
        )
    return number


def validate_api_host(
    value: str | None, *, resolver: Resolver = socket.getaddrinfo
) -> Endpoint:
    """Allow api.github.com, an explicit enterprise hostname, or loopback tests.

    HTTP is allowed only for loopback. Non-loopback names must resolve only to
    public addresses. Redirect targets are never accepted here because the
    client does not follow redirects.
    """

    raw = (value or DEFAULT_API_HOST).strip().lower().rstrip(".")
    if "://" in raw or "/" in raw or "@" in raw or "\\" in raw or " " in raw:
        raise ConfigError(
            "API host must be a hostname such as api.github.com, not a URL.",
            code="invalid-host",
        )
    host = raw
    port: int | None = None
    if raw.count(":") == 1:
        host, port_text = raw.split(":")
        if not port_text.isdigit():
            raise ConfigError("API host port is not valid.", code="invalid-host")
        port = int(port_text)
        if port < 1 or port > 65535:
            raise ConfigError("API host port is not valid.", code="invalid-host")
    elif raw.count(":") > 1:
        raise ConfigError(
            "API host must be a hostname, not an IPv6 address.", code="invalid-host"
        )
    if not _HOST_RE.fullmatch(host):
        raise ConfigError("API host is not a valid hostname.", code="invalid-host")

    loopback = host in LOOPBACK_HOSTS
    if port is not None and not loopback:
        raise ConfigError(
            "A custom API port is only accepted for loopback tests.",
            code="invalid-host",
        )
    if host in {DEFAULT_API_HOST, DEFAULT_GITLAB_API_HOST}:
        return Endpoint(host=host, port=443, https=True)
    if loopback:
        return Endpoint(host=host, port=port or 80, https=False)
    _reject_nonpublic_resolution(host, resolver)
    return Endpoint(host=host, port=443, https=True)


def _reject_nonpublic_resolution(host: str, resolver: Resolver) -> None:
    try:
        infos = resolver(host, None)
    except socket.gaierror:
        raise ConfigError(
            "API host could not be resolved.", code="invalid-host"
        ) from None
    if not infos:
        raise ConfigError("API host could not be resolved.", code="invalid-host")
    for info in infos:
        address = ipaddress.ip_address(info[4][0])
        if (
            address.is_private
            or address.is_loopback
            or address.is_link_local
            or address.is_reserved
            or address.is_multicast
            or address.is_unspecified
        ):
            raise ConfigError(
                "API host resolves to a blocked address. Use api.github.com, gitlab.com, or a public enterprise host.",
                code="invalid-host",
            )


def resolve_token(
    *, auth_mode: str, token_value: str | None, token_env_var: str | None
) -> str | None:
    """Return the read-only token, or None for public mode.

    Public mode never sends a token, even if one is filled in. When an
    environment variable name is set, that variable wins over the secret field.
    """

    mode = (auth_mode or "public").strip().lower()
    if mode == "public":
        return None
    if mode != "token":
        raise ConfigError(
            "Authentication must be public or token.", code="invalid-auth"
        )
    env_name = (token_env_var or "").strip()
    if env_name:
        if not _ENV_RE.fullmatch(env_name):
            raise ConfigError(
                "Token environment variable must be a plain variable name.",
                code="invalid-auth",
            )
        value = os.environ.get(env_name, "")
        if not value.strip():
            raise ConfigError(
                f"Environment variable {env_name} is not set.",
                code="missing-token",
            )
        return _validate_token(value)
    if token_value and str(token_value).strip():
        return _validate_token(str(token_value))
    raise ConfigError(
        "Token mode requires a read-only personal access token in the secret field or token_env_var.",
        code="missing-token",
    )


def _validate_token(value: str) -> str:
    token = value.strip()
    if any(char.isspace() for char in token) or len(token) > 512 or len(token) < 8:
        raise ConfigError("The access token value is not usable.", code="invalid-auth")
    return token


def parse_git_host(value: str | None) -> str:
    host = (value or "github").strip().lower()
    if host not in GIT_HOSTS:
        raise ConfigError(
            "Git host must be github or gitlab.", code="invalid-git-host"
        )
    return host


def build_source(
    *,
    repository: str,
    git_host: str | None = "github",
    git_ref: str | None = "main",
    skills_root: str | None = "skills",
    auth_mode: str | None = "public",
    github_token: str | None = None,
    token_env_var: str | None = None,
    api_host: str | None = None,
    timeout_seconds: object = 15,
    ttl_seconds: object = 300,
    refresh: object = False,
    allow_stale: object = False,
    invalidate_cache: object = False,
    max_resource_bytes: object = 131072,
    allowed_extensions: str | None = None,
    max_skills: object = 50,
    resolver: Resolver = socket.getaddrinfo,
) -> SkillSource:
    """Validate operator settings and return a source that is safe to log."""

    from lfx_agent_skills.resource_policy import normalize_root

    owner, repo = parse_repository(repository)
    forge = parse_git_host(git_host)
    resolved_host = api_host
    if resolved_host is None or not str(resolved_host).strip():
        resolved_host = (
            DEFAULT_GITLAB_API_HOST if forge == "gitlab" else DEFAULT_API_HOST
        )
    try:
        token = resolve_token(
            auth_mode=auth_mode or "public",
            token_value=None if github_token is None else str(github_token),
            token_env_var=None if token_env_var is None else str(token_env_var),
        )
    except ConfigError:
        raise
    except Exception as exc:
        raise ConfigError(
            redact(str(exc), [None if github_token is None else str(github_token)]),
            code="invalid-auth",
        ) from None
    return SkillSource(
        git_host=forge,
        endpoint=validate_api_host(resolved_host, resolver=resolver),
        owner=owner,
        repo=repo,
        requested_ref=parse_git_ref(git_ref or "main"),
        skills_root=normalize_root(
            skills_root if skills_root is not None else "skills"
        ),
        token=token,
        timeout_seconds=float(
            _as_int(
                timeout_seconds,
                default=15,
                minimum=1,
                maximum=60,
                code="invalid-timeout",
            )
        ),
        ttl_seconds=_as_int(
            ttl_seconds, default=300, minimum=0, maximum=86400, code="invalid-ttl"
        ),
        refresh=_as_bool(refresh, default=False),
        allow_stale=_as_bool(allow_stale, default=False),
        invalidate_cache=_as_bool(invalidate_cache, default=False),
        max_resource_bytes=_as_int(
            max_resource_bytes,
            default=131072,
            minimum=1,
            maximum=MAX_RESOURCE_BYTES_CEILING,
            code="invalid-size",
        ),
        allowed_extensions=parse_extensions(allowed_extensions),
        max_skills=_as_int(
            max_skills,
            default=50,
            minimum=1,
            maximum=MAX_SKILLS_CEILING,
            code="invalid-catalog-limit",
        ),
        max_tree_entries=MAX_TREE_ENTRIES,
        max_depth=MAX_DEPTH,
    )


_EXPORT_KEYS = (
    "git_host",
    "repository",
    "git_ref",
    "skills_root",
    "auth_mode",
    "token_env_var",
    "api_host",
    "timeout_seconds",
    "ttl_seconds",
    "refresh",
    "allow_stale",
    "max_resource_bytes",
    "allowed_extensions",
    "max_skills",
    "skill_id",
    "query",
    "resource_path",
)


def export_configuration(values: dict[str, object]) -> dict[str, object]:
    """Return flow configuration with credential values removed.

    A token placed in any exported field is rejected rather than written out.
    The secret field is always exported as an empty string.
    """

    blank = ""
    exported: dict[str, object] = {"github_token": blank}
    for key in _EXPORT_KEYS:
        if key not in values:
            continue
        value = values[key]
        if isinstance(value, str) and _credential_like(value):
            raise ConfigError(
                "Refusing to export a credential-like configuration value.",
                code="export-blocked",
            )
        exported[key] = value
    return exported


def _credential_like(value: str) -> bool:
    lowered = value.lower()
    return (
        value.startswith("ghp_")
        or         value.startswith("github_pat_")
        or value.startswith("glpat-")
        or "bearer " in lowered
        or "sentinel-token" in lowered
    )
