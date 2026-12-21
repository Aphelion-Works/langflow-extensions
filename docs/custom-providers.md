# Milestone 2 — custom provider registration

**Updated:** 18 December 2026, Europe/London.
**Target:** Langflow Desktop 1.13.5, `lfx` 1.13.5, `langchain-openai` 1.4.1, Desktop venv `/Users/ricardo.work/.langflow/.langflow-venv`.

This milestone is the registration engine in `packages/lfx-custom-providers`. It is a separate package from `lfx-m0-spike`, `lfx-agent-skills`, and `lfx-llamacpp`. The visual manager is Milestone 3 and is not in this package.

## What the target API already proved

Milestone 0 showed that `lfx` 1.13.5 keeps `provider_id` and the canonical `name` stable when `display_name` changes, and that the model picker uses the canonical name. A label rename therefore does not rewrite saved-flow provider identity. The visible picker row stays the canonical name `Custom OpenAI <id>` rather than the mutable label. That is the supported rename, not a promise that the picker text follows the label.

An extension manifest must contain at least one provider. `langflow-providers build` refuses an empty registry and does not install an invalid manifest.

## Identity

| Field | Changes on rename? |
|---|---|
| `id` (`local.compat.<8 hex>`) | No |
| Canonical name (`Custom OpenAI <8 hex>`) | No |
| `LF_CUSTOM_<HEX>_BASE_URL` and `LF_CUSTOM_<HEX>_API_KEY` | No |
| Display name | Yes |

Exports omit API keys. Base URLs are omitted unless `--include-endpoints` is passed. Import refuses ids that already exist instead of replacing them.

## Protocol

Each provider stores a non-secret `protocol` field:

| Value | Chat path |
|---|---|
| `openai_compatible` (default when omitted) | `/v1/chat/completions` |
| `claude_compatible` | `/v1/messages` |

The user still configures the server API root in `LF_CUSTOM_<HEX>_BASE_URL`. Claude-compatible requests include `anthropic-version` and use `x-api-key` by default unless an `auth_header_name` override is set. Secrets stay in Langflow credentials or the matching `LF_CUSTOM_<HEX>_API_KEY` environment variable, never in the registry or export JSON.

## Runtime

Discovery and chat use Langflow's SSRF-safe HTTP client. Loopback literals are allowed. Other private hosts need `LANGFLOW_SSRF_ALLOWED_HOSTS`. A key that comes from the process environment is sent only when `LANGFLOW_PROVIDER_CREDENTIAL_ALLOWED_HOSTS` allows that host. `OPENAI_API_KEY` is not read. One unreachable endpoint returns no models and leaves the other providers registered.

The wheel version is `0.1.0+r.<registry hash>`. Installing it does not quit Desktop. Restart Desktop after `langflow-providers install --desktop`.

## Checks

Automated tests run against the Desktop venv's `lfx` 1.13.5. They cover one, two, and twenty providers, rename plus reimport, separate discovery and chat, and a dead endpoint beside a live one. A Desktop restart that shows the providers in the picker is not part of this milestone.
