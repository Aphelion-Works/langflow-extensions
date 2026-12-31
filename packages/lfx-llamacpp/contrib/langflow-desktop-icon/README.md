# Langflow desktop icon drop-in (llama.cpp)

Provider metadata in `lfx-llamacpp` uses icon key `LlamaCpp`. Langflow resolves that name in `lazyIconImports.ts` (same pattern as `Ollama` and `Github`).

Aphelion-Works/langflow 1.14.1 already registers this mapping. Use the steps below only on a Langflow frontend that does not ship `LlamaCpp`:

1. Copy this folder to `src/frontend/src/icons/LlamaCpp/` in the Langflow tree that builds the UI.
2. Add to `lazyIconImports.ts`:

```ts
  LlamaCpp: () =>
    import("@/icons/LlamaCpp").then((mod) => ({ default: mod.LlamaCppIcon })),
```

3. Rebuild the frontend bundle.

The SVG source is MIT-licensed from [ggml-org/llama.cpp](https://github.com/ggml-org/llama.cpp) (`ui/lib/ui/static/favicon.svg`). See `src/lfx_llamacpp/assets/ATTRIBUTION.md`.
