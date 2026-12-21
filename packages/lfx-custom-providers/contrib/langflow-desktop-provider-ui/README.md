# Langflow Desktop: optional API key Save for fixed-endpoint custom providers

**lfx-custom-providers** registers providers with `api_key_required: false` and a single optional **API Key** field. The endpoint URL is configured on **Custom model providers**, not in Model providers.

Stock Langflow **1.13.5** only shows the credential form when a provider has a **required** variable. If every variable is optional, the UI shows **Activate** only and **Save/Replace** stays disabled until the key field changes when `required: true`.

Apply this small patch to Desktop’s bundled Langflow (same files as llama.cpp’s [contrib README](../../../lfx-llamacpp/contrib/langflow-desktop-provider-ui/README.md)):

## `useProviderConfiguration.ts`

1. After `isVariableConfigured`, add `isOptionalCredentialForm` and extend `requiresConfiguration` / `hasNewValuesToSave` so optional-only providers with `live_discovery` use Save and allow validate-without-typing.
2. In `handleSaveAllVariables`, when there is nothing to persist and `isOptionalCredentialForm` is true, call `validateCredentials()` then refresh provider caches (no credential write).

See `Aphelion-Works/langflow` for the reference implementation in `src/frontend/src/modals/modelProviderModal/hooks/useProviderConfiguration.ts`.