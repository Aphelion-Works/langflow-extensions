"""Read-only GitHub REST client.

The client issues GET requests to one validated API host. It does not follow
redirects, does not disable TLS verification, and has no write methods.
"""

from __future__ import annotations

import base64
import http.client
import json
import socket
import ssl
from dataclasses import dataclass
from urllib.parse import quote

from lfx_agent_skills.config import Endpoint
from lfx_agent_skills.errors import GitHubError
from lfx_agent_skills.redaction import redact

_USER_AGENT = "lfx-agent-skills/0.1.0"
_API_VERSION = "2022-11-28"
_JSON_ACCEPT = "application/vnd.github+json"
_MAX_ERROR_BYTES = 8192
_MAX_TREE_BYTES = 2 * 1024 * 1024
_REDIRECTS = {301, 302, 303, 307, 308}


@dataclass(frozen=True)
class FileFetch:
    """A file body, or a validated not-modified response."""

    not_modified: bool
    body: bytes
    etag: str | None


class GitHubClient:
    """GET-only client bound to one endpoint and one optional token."""

    def __init__(
        self, endpoint: Endpoint, token: str | None, *, timeout: float
    ) -> None:
        self._endpoint = endpoint
        self._token = token
        self._timeout = timeout

    def __repr__(self) -> str:
        auth = "token" if self._token else "public"
        return f"GitHubClient(origin={self._endpoint.origin!r}, auth={auth})"

    def resolve_commit(self, owner: str, repo: str, ref: str) -> str:
        payload = self._get_json(
            f"/repos/{_seg(owner)}/{_seg(repo)}/commits/{_seg(ref)}"
        )
        sha = payload.get("sha") if isinstance(payload, dict) else None
        if (
            not isinstance(sha, str)
            or len(sha) != 40
            or any(char not in "0123456789abcdef" for char in sha)
        ):
            raise GitHubError(
                "GitHub did not return an immutable commit SHA.", code="invalid-commit"
            )
        return sha

    def get_tree(self, owner: str, repo: str, commit: str) -> dict:
        payload = self._get_json(
            f"/repos/{_seg(owner)}/{_seg(repo)}/git/trees/{_seg(commit)}?recursive=1",
            max_bytes=_MAX_TREE_BYTES,
        )
        if not isinstance(payload, dict) or not isinstance(payload.get("tree"), list):
            raise GitHubError(
                "GitHub tree response was incomplete.", code="invalid-tree"
            )
        return payload

    def get_file(
        self,
        owner: str,
        repo: str,
        commit: str,
        path: str,
        *,
        etag: str | None,
        max_bytes: int,
    ) -> FileFetch:
        quoted = "/".join(_seg(part) for part in path.split("/"))
        status, headers, body = self._request(
            f"/repos/{_seg(owner)}/{_seg(repo)}/contents/{quoted}?ref={_seg(commit)}",
            accept=_JSON_ACCEPT,
            etag=etag,
            max_bytes=max(max_bytes * 2, 1024),
        )
        if status == 304:
            return FileFetch(not_modified=True, body=b"", etag=headers.get("etag"))
        self._raise_for_status(status, headers, body)
        try:
            payload = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise GitHubError(
                "GitHub file response was not valid JSON.", code="invalid-response"
            ) from None
        if not isinstance(payload, dict):
            raise GitHubError("GitHub path is not a file.", code="not-a-file")
        entry_type = payload.get("type")
        if entry_type == "symlink":
            raise GitHubError(
                "GitHub path is a symlink and was not followed.", code="symlink"
            )
        if entry_type == "submodule":
            raise GitHubError(
                "GitHub path is a submodule and was not followed.", code="submodule"
            )
        if entry_type != "file":
            raise GitHubError("GitHub path is not a file.", code="not-a-file")
        size = payload.get("size")
        if isinstance(size, int) and size > max_bytes:
            raise GitHubError("GitHub file exceeds the size limit.", code="too-large")
        content = payload.get("content")
        encoding = payload.get("encoding")
        if encoding != "base64" or not isinstance(content, str):
            raise GitHubError(
                "GitHub did not return inline text. Large and binary files are not fetched.",
                code="not-inline",
            )
        try:
            decoded = base64.b64decode("".join(content.split()), validate=True)
        except (ValueError, TypeError):
            raise GitHubError(
                "GitHub file content could not be decoded.", code="invalid-content"
            ) from None
        if len(decoded) > max_bytes:
            raise GitHubError("GitHub file exceeds the size limit.", code="too-large")
        return FileFetch(not_modified=False, body=decoded, etag=headers.get("etag"))

    def _get_json(
        self, path: str, *, max_bytes: int = _MAX_ERROR_BYTES * 8
    ) -> dict | list:
        status, headers, body = self._request(
            path, accept=_JSON_ACCEPT, etag=None, max_bytes=max_bytes
        )
        self._raise_for_status(status, headers, body)
        try:
            return json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise GitHubError(
                "GitHub response was not valid JSON.", code="invalid-response"
            ) from None

    def _request(
        self,
        path: str,
        *,
        accept: str,
        etag: str | None,
        max_bytes: int,
    ) -> tuple[int, dict[str, str], bytes]:
        if not path.startswith("/repos/"):
            raise GitHubError(
                "Refusing a request outside the GitHub repository API.",
                code="invalid-request",
            )
        headers = {
            "Accept": accept,
            "User-Agent": _USER_AGENT,
            "X-GitHub-Api-Version": _API_VERSION,
        }
        if etag:
            headers["If-None-Match"] = etag
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"
        endpoint = self._endpoint
        connection: http.client.HTTPConnection
        try:
            if endpoint.https:
                connection = http.client.HTTPSConnection(
                    endpoint.host,
                    endpoint.port,
                    timeout=self._timeout,
                    context=ssl.create_default_context(),
                )
            else:
                connection = http.client.HTTPConnection(
                    endpoint.host, endpoint.port, timeout=self._timeout
                )
            connection.request("GET", path, headers=headers)
            response = connection.getresponse()
            status = response.status
            response_headers = {
                key.lower(): value for key, value in response.getheaders()
            }
            if status in _REDIRECTS:
                response.read(_MAX_ERROR_BYTES)
                raise GitHubError(
                    "GitHub redirected the request. Redirects are disabled so credentials stay on the approved host.",
                    code="redirect",
                )
            body = _read_limited(response, max_bytes)
        except GitHubError:
            raise
        except (TimeoutError, socket.timeout):
            raise GitHubError("GitHub request timed out.", code="timeout") from None
        except OSError:
            raise GitHubError(
                "GitHub request failed before a response was received.", code="network"
            ) from None
        finally:
            try:
                connection.close()
            except UnboundLocalError:
                pass
        return status, response_headers, body

    def _raise_for_status(
        self, status: int, headers: dict[str, str], body: bytes
    ) -> None:
        if 200 <= status < 300:
            return
        message = _safe_message(body, self._token)
        if status == 401:
            raise GitHubError(
                "GitHub authentication failed. Check the read-only token for this repository.",
                code="unauthorized",
            )
        if status == 429 or _rate_limited(status, headers, message):
            retry_after = headers.get("retry-after", "")
            suffix = (
                f" Retry after {retry_after} seconds." if retry_after.isdigit() else ""
            )
            raise GitHubError(f"GitHub rate limit exceeded.{suffix}", code="rate-limit")
        if status == 403:
            raise GitHubError(
                "GitHub refused access. The token needs read-only Contents permission for this repository.",
                code="forbidden",
            )
        if status == 404:
            raise GitHubError(
                "GitHub repository, reference, or path was not found.", code="not-found"
            )
        raise GitHubError(
            f"GitHub request failed with status {status}. {message}".strip(),
            code="github-error",
        )


def _seg(value: str) -> str:
    return quote(value, safe="")


def _read_limited(response: http.client.HTTPResponse, max_bytes: int) -> bytes:
    chunks: list[bytes] = []
    remaining = max_bytes + 1
    while remaining > 0:
        chunk = response.read(min(65536, remaining))
        if not chunk:
            break
        chunks.append(chunk)
        remaining -= len(chunk)
    if remaining <= 0:
        response.close()
        raise GitHubError("GitHub response exceeded the size limit.", code="too-large")
    return b"".join(chunks)


def _rate_limited(status: int, headers: dict[str, str], message: str) -> bool:
    if headers.get("x-ratelimit-remaining") == "0":
        return True
    return status == 403 and "rate limit" in message.lower()


def _safe_message(body: bytes, token: str | None) -> str:
    try:
        payload = json.loads(body[:_MAX_ERROR_BYTES].decode("utf-8", errors="replace"))
    except json.JSONDecodeError:
        payload = None
    if isinstance(payload, dict) and isinstance(payload.get("message"), str):
        text = payload["message"][:300]
    else:
        text = ""
    return redact(text, [token])
