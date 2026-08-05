# Local LLM Serving

This runbook starts the v0.3 local proposal service on the validated development
baseline: Apple M5 Max, 40-core GPU, Metal 4, and 128 GB unified memory.

## Selected runtime and model

| Item | Selection |
|---|---|
| Runtime | Docker Model Runner 1.1.x |
| Inference engine | `llama.cpp` with Metal |
| API | OpenAI-compatible chat completions |
| Model | `Qwen3.5-35B-A3B` |
| Source artifact | `hf.co/unsloth/Qwen3.5-35B-A3B-GGUF:Q5_K_M` |
| Local serving artifact | `groot/qwen3.5-35b-a3b:q5-k-m-64k` |
| Quantization | `Q5_K_M` |
| Context | 65,536 tokens, fixed in the local OCI model |
| Local model payload | approximately 26.2 GB plus multimodal projector |
| Initial application output limit | 2,048 tokens |
| Initial sampling temperature | 0.1 |
| Structured-query reasoning | disabled; enable explicitly for reasoning workloads |

Qwen's native maximum context is not a requirement to send all available data to the
model. GROOT retrieves a bounded, provenance-carrying evidence set. `make llm-pull`
repackages the received artifact under a local name with a fixed 64K context; it does
not alter or commit the weights. Increase this only after measuring memory,
prompt-processing latency, and evidence fidelity.

Structured TypeQL proposals disable Qwen's thinking mode by default so reasoning
tokens cannot consume the constrained response budget before the JSON answer.
Reasoning-heavy hypothesis work must use a separate evaluated profile with
`GROOT_LLM_REASONING_ENABLED=1` and an appropriate output budget; enabling it is not a
query-safety approval.

## Install and start

Docker Desktop 4.70 or newer is required for the selected Qwen3.5 support. Model
weights remain outside the repository.

```bash
make llm-enable
make llm-pull
make llm-start
make llm-status
```

Copy `.env.example` to `.env` only when local overrides are needed. The application
defaults to:

```text
http://localhost:12434/engines/llama.cpp/v1
```

Code running inside a Docker Desktop container can use the Model Runner networking
address documented by the installed Docker release. Do not set
`GROOT_LLM_ALLOW_REMOTE=1` merely to work around a local networking error.

## Verify

Unit tests use an injected transport and never download or call a model:

```bash
make test
```

The opt-in integration test sends a schema-constrained proposal request to the
installed model but never executes the returned TypeQL:

```bash
make test-llm
```

Measure the actual workstation rather than copying a generic benchmark:

```bash
make llm-bench
```

This target benchmarks the same non-thinking, schema-constrained proposal profile
used by the application. Docker's generic benchmark prompt may enable Qwen thinking
and measures a different workload.

Record at least the model identifier, artifact digest from `docker model inspect`,
Model Runner version, context configuration, prompt contract version, throughput,
and test date with release evidence.

## Validated local baseline

The 2026-08-05 M5 Max smoke run passed the live structured-proposal integration gate.
One warm request processed 118 prompt tokens at 475.92 tokens/second and generated
125 completion tokens at 92.02 tokens/second, with 1.52 seconds wall time. This is one
sample of the governed non-thinking profile, not a statistical throughput or model
quality claim.

Machine-readable provenance and the initial measurement are stored in
[`llm/models/v0.3.0-local.json`](../../llm/models/v0.3.0-local.json) and
[`llm/evaluations/2026-08-05-m5-max.json`](../../llm/evaluations/2026-08-05-m5-max.json).

## Trust and security boundary

- Docker Model Runner is a local development endpoint and does not provide the
  production authorization boundary.
- Never expose its unauthenticated port to an untrusted network.
- Never include API keys in `GROOT_LLM_BASE_URL`; use `GROOT_LLM_API_KEY` for a future
  authenticated endpoint and keep `.env` untracked.
- A valid JSON response is only syntactically valid. It remains an untrusted proposal.
- Generated TypeQL must pass TypeDB parse, schema, read-only, scope, and fixture gates
  from ADR-002 before activation.
- Returned response digests and model names are provenance, not evidence of truth or
  causal proof.

## Model evaluation gates

Before changing the default model or quantization, run a locked comparison covering:

1. JSON Schema and tool-call validity;
2. TypeQL parse and schema success;
3. exact-scope and allowed-evidence fidelity;
4. Korean and English terminology consistency;
5. rejection of write queries and invented evidence;
6. separation of dependency paths, hypotheses, and causal conclusions;
7. latency and throughput at the intended context and concurrency.
