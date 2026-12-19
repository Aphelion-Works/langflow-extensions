# Langflow desktop icon drop-in (llama.cpp)

Provider metadata in `lfx-llamacpp` uses icon key `LlamaCpp`. Langflow resolves that name in `lazyIconImports.ts` (same pattern as `Ollama` and `Github`).

IBM Langflow Desktop 1.13.5 does not ship this mapping yet. To paint the mark in the Model providers picker and model lists:

1. Copy this folder to `src/frontend/src/icons/LlamaCpp/` in the Langflow tree that builds Desktop.
2. Add to `lazyIconImports.ts`:

```ts
  LlamaCpp: () =>
    import("@/icons/LlamaCpp").then((mod) => ({ default: mod.LlamaCppIcon })),
```

3. Rebuild the Desktop frontend bundle.

The SVG source is MIT-licensed from [ggml-org/llama.cpp](https://github.com/ggml-org/llama.cpp) (`ui/lib/ui/static/favicon.svg`). See `src/lfx_llamacpp/assets/ATTRIBUTION.md`.