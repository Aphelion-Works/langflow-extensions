# lfx-m0-spike

Minimal provider-only extension for Milestone 0. It registers one provider so Langflow 1.13.5 can validate the manifest, load the `langflow.extensions` entry point, and keep `provider_id` separate from `display_name`.

This is not the llama.cpp package and it is not `lfx-custom-providers`.

| Field | Value |
|---|---|
| Extension id | `lfx-m0-spike` |
| Canonical provider `name` | `M0 Compat Spike` |
| `provider_id` | `local.m0.spike` |
| `display_name` | `M0 Display Label` |

The provider reuses the core `ChatOpenAI` class already registered by lfx. The wheel does not depend on `langchain-openai`, so installing it does not change that package.

Build the wheel from this directory:

```bash
python -m build --wheel --outdir dist
```

The committed wheel is `dist/lfx_m0_spike-0.1.0-py3-none-any.whl`.
