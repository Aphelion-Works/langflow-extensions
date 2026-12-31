# Langflow: llama.cpp base URL default (Ollama-style plain text)

**lfx-llamacpp** ships `options[0]` + `combobox: true` in `extension.json` so the 1.14.1 UI prefills `http://127.0.0.1:8080/v1` without a further frontend patch. Aphelion-Works/langflow 1.14.1 also prefills `LLAMACPP_BASE_URL` with that default.

If you prefer a **plain text** field (`options: []`) with only a grey placeholder (exactly how bundled Ollama works), patch the frontend like this:

Langflow treats Ollama like this:

- Manifest: `OLLAMA_BASE_URL` has `options: []` (plain text field).
- UI: `getPlaceholder()` in `ProviderConfigurationForm.tsx` returns `http://localhost:11434` when the provider is Ollama and the variable name includes `url`.
- Activate (providers without required config): `options[0] || "http://localhost:11434"`.

Use the patches below only when you change the manifest back to `options: []` for llama.cpp:

## 1. Placeholder (configuration form)

In `src/frontend/src/modals/modelProviderModal/components/ProviderConfigurationForm.tsx`, inside `getPlaceholder`, after the Ollama branch:

```typescript
  if (
    (providerLower.includes("llama") || providerLower === "llama.cpp") &&
    name.includes("url")
  ) {
    return "http://127.0.0.1:8080/v1";
  }
```

## 2. Activate fallback (optional)

In `useProviderConfiguration.ts`, in `handleActivateProvider`, extend the default value:

```typescript
    const placeholderValue =
      firstVariable?.options?.[0] ||
      (providerName === "llama.cpp"
        ? "http://127.0.0.1:8080/v1"
        : "http://localhost:11434");
```

Constant in this package: `lfx_llamacpp.branding.LLAMACPP_DEFAULT_BASE_URL`.
