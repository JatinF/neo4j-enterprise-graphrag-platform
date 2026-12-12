# Multi-provider LLM comparison: LLM-generated Cypher

Neo4j 5.26.35 enterprise · templates disabled · leave-one-intent-out few-shot · same guardrails and questions for every model

| Model | Phrasing | n | Executed | First try | Guardrail blocks | F1 | Exact | p50 ms |
|---|---|---|---|---|---|---|---|---|
| `ollama:qwen2.5-coder:3b` | original | 12 | 0.917 | 0.5 | 0.083 | 0.083 | 0.083 | 13266 |
| `ollama:qwen2.5-coder:3b` | unseen | 12 | 1.0 | 0.667 | 0.0 | 0.083 | 0.083 | 9229 |
| `ollama:llama3.2:3b` | original | 12 | 0.583 | 0.167 | 0.5 | 0.0 | 0.0 | 98080 |
| `ollama:llama3.2:3b` | unseen | 12 | 0.833 | 0.75 | 0.167 | 0.0 | 0.0 | 16260 |
| `ollama:qwen2.5:3b` | original | 12 | 1.0 | 1.0 | 0.0 | 0.25 | 0.25 | 9173 |
| `ollama:qwen2.5:3b` | unseen | 12 | 0.667 | 0.5 | 0.167 | 0.25 | 0.25 | 11326 |

## Not run

- `openai:gpt-4.1-mini`: API key not configured
- `anthropic:claude-sonnet-5-5`: API key not configured
- `gemini:gemini-2.5-flash`: API key not configured

Add the provider key as a repository secret (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`) and re-run the `evaluation` workflow to include hosted models.
