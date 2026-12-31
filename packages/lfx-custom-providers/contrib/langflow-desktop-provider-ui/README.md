# Langflow Desktop: optional API key Save for fixed-endpoint custom providers

**lfx-custom-providers** registers providers with `api_key_required: false` and a single optional **API Key** field. The endpoint URL is configured on **Custom model providers**, not in Model providers.

Stock Langflow **1.13.5** only showed the credential form when a provider had a **required** variable. If every variable is optional, that UI showed **Activate** only and **Save/Replace** stayed disabled until the key field changed when `required: true`. The Aphelion fork on `lfx` 1.14.1 carries the native Model providers form; this note remains the historical Desktop patch for the older stock UI.

Apply this small patch to Desktop’s bundled Langflow frontend:

## `useProviderConfiguration.ts`

1. After `isVariableConfigured`, add `isOptionalCredentialForm` and extend `requiresConfiguration` / `hasNewValuesToSave` so optional-only providers with `live_discovery` use Save and allow validate-without-typing.
2. In `handleSaveAllVariables`, when there is nothing to persist and `isOptionalCredentialForm` is true, call `validateCredentials()` then refresh provider caches (no credential write).

See `Aphelion-Works/langflow` for the reference implementation in `src/frontend/src/modals/modelProviderModal/hooks/useProviderConfiguration.ts`.