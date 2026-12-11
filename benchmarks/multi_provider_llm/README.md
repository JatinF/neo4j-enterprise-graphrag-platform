# Multi-provider LLM benchmark

Compares models on the hardest task in the platform: writing Cypher with **no templates** and the
question's own intent removed from the few-shot examples, on original and unseen phrasings. Every
model gets identical prompts, guardrails and questions.

```bash
graphrag provider-eval --providers "ollama:qwen2.5-coder:3b,openai:gpt-4.1-mini,anthropic:claude-sonnet-5-5,gemini:gemini-2.5-flash"
```

Hosted providers run when `OPENAI_API_KEY`, `ANTHROPIC_API_KEY` or `GEMINI_API_KEY` are set (locally or
as repository secrets). Skipped providers are listed in the report, never silently dropped.
Results: [`results/llm-provider-comparison`](../../results/llm-provider-comparison/summary.md).
