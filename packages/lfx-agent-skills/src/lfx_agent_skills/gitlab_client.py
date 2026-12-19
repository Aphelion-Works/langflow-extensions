"""Read-only GitLab REST API v4 client."""

from __future__ import annotations

import http.client
import json
import socket
import ssl
from urllib.parse import quote

from lfx_agent_skills.config import Endpoint
from lfx_agent_skills.errors import GitHubError
from lfx_agent_skills.github_client import FileFetch, _read_limited

_USER_AGENT = "lfx-agent-skills/0.1.0"
_API_PREFIX = "/api/v4"
_JSON_ACCEPT = "application/json"
_MAX_ERROR_BYTES = 8192
_MAX_TREE_BYTES = 2 * 1024 * 1024
_MAX_COMMIT_JSON = 512 * 1024
_REDIRECTS = {301, 302, 303, 307, 308}


class GitLabClient:
    """GET-only GitLab API client bound to one endpoint and one optional token."""

    def __init__(
        self, endpoint: Endpoint, token: str | None, *, timeout: float
    ) -> None:
        self._endpoint = endpoint
        self._token = token
        self._timeout = timeout

    def __repr__(self) -> str:
        auth = "token" if self._token else "public"
        return f"GitLabClient(origin={self._endpoint.origin!r}, auth={auth})"

    def resolve_commit(self, owner: str, repo: str, ref: str) -> str:
        project = _project(owner, repo)
        payload = self._get_json(
            f"{_API_PREFIX}/projects/{project}/repository/commits/{_seg(ref)}",
            max_bytes=_MAX_COMMIT_JSON,
        )
        sha = payload.get("id") if isinstance(payload, dict) else None
        if (
            not isinstance(sha, str)
            or len(sha) != 40
            or any(char not in "0123456789abcdef" for char in sha)
        ):
            raise GitHubError(
                "GitLab did not return an immutable commit SHA.", code="invalid-commit"
            )
        return sha

    def get_tree(self, owner: str, repo: str, commit: str) -> dict:
        project = _project(owner, repo)
        payload = self._get_json(
            f"{_API_PREFIX}/projects/{project}/repository/tree"
            f"?recursive=true&ref={_seg(commit)}",
            max_bytes=_MAX_TREE_BYTES,
        )
        if not isinstance(payload, list):
            raise GitHubError(
                "GitLab tree response was incomplete.", code="invalid-tree"
            )
        entries: list[dict[str, object]] = []
        for item in payload:
            if not isinstance(item, dict):
                continue
            path = item.get("path")
            if not isinstance(path, str):
                continue
            entry_type = item.get("type")
            mode = item.get("mode")
            if entry_type == "blob":
                entries.append(
                    {
                        "path": path,
                        "mode": str(mode or "100644"),
                        "type": "blob",
                        "sha": "0" * 40,
                    }
                )
            elif entry_type == "tree":
                entries.append(
                    {
                        "path": path,
                        "mode": "040000",
                        "type": "tree",
                        "sha": "0" * 40,
                    }
                )
        return {"sha": commit, "truncated": False, "tree": entries}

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
        project = _project(owner, repo)
        quoted_path = "/".join(_seg(part) for part in path.split("/"))
        status, headers, body = self._request(
            f"{_API_PREFIX}/projects/{project}/repository/files/{quoted_path}/raw"
            f"?ref={_seg(commit)}",
            accept="*/*",
            etag=etag,
            max_bytes=max(max_bytes * 2, 1024),
        )
        if status == 304:
            return FileFetch(not_modified=True, body=b"", etag=headers.get("etag"))
        self._raise_for_status(status, headers, body)
        if len(body) > max_bytes:
            raise GitHubError("GitLab file exceeds the size limit.", code="too-large")
        return FileFetch(not_modified=False, body=body, etag=headers.get("etag"))

    def _get_json(self, path: str, *, max_bytes: int = _MAX_ERROR_BYTES * 8) -> dict | list:
        status, headers, body = self._request(
            path, accept=_JSON_ACCEPT, etag=None, max_bytes=max_bytes
        )
        self._raise_for_status(status, headers, body)
        try:
            return json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise GitHubError(
                "GitLab response was not valid JSON.", code="invalid-response"
            ) from None

    def _request(
        self,
        path: str,
        *,
        accept: str,
        etag: str | None,
        max_bytes: int,
    ) -> tuple[int, dict[str, str], bytes]:
        if not path.startswith(f"{_API_PREFIX}/projects/"):
            raise GitHubError(
                "Refusing a request outside the GitLab repository API.",
                code="invalid-request",
            )
        headers = {"Accept": accept, "User-Agent": _USER_AGENT}
        if etag:
            headers["If-None-Match"] = etag
        if self._token:
            headers["PRIVATE-TOKEN"] = self._token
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
                    "GitLab redirected the request. Redirects are disabled so credentials stay on the approved host.",
                    code="redirect",
                )
            body = _read_limited(response, max_bytes)
        except GitHubError:
            raise
        except (TimeoutError, socket.timeout):
            raise GitHubError("GitLab request timed out.", code="timeout") from None
        except OSError:
            raise GitHubError(
                "GitLab request failed before a response was received.", code="network"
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
                "GitLab authentication failed. Check the read-only token for this project.",
                code="unauthorized",
            )
        if status == 404:
            raise GitHubError(
                "GitLab project, reference, or path was not found.", code="not-found"
            )
        if status == 403 and "rate limit" in message.lower():
            raise GitHubError(f"GitLab rate limit exceeded. {message}".strip(), code="rate-limit")
        if status == 403:
            raise GitHubError(
                "GitLab refused access. The token needs read-only repository access.",
                code="forbidden",
            )
        raise GitHubError(
            f"GitLab request failed with status {status}. {message}".strip(),
            code="gitlab-error",
        )


def _project(owner: str, repo: str) -> str:
    return quote(f"{owner}/{repo}", safe="")


def _seg(value: str) -> str:
    return quote(value, safe="")


def _safe_message(body: bytes, token: str | None) -> str:
    from lfx_agent_skills.github_client import _safe_message as github_safe

    return github_safe(body, token)