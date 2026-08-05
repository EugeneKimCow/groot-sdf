# ADR-004 — Local LLM Serving and Proposal Boundary

- **Status:** Accepted for the v0.3 foundation
- **Date:** 2026-08-05

## Context

The v0.3 S&OP RCA slice needs an LLM for bounded hypothesis and analytical-query
proposals. The development workstation is an Apple M5 Max MacBook Pro with a 40-core
GPU, Metal 4, and 128 GB unified memory. GROOT already uses Docker Compose for its
data services, but ordinary Linux containers on Docker Desktop are not the trusted or
efficient place to access the Mac's Metal accelerator.

The model is not an authority. It must not approve its own scope, evidence, query, or
causal claim, and the application must not become coupled to one local serving
product.

## Decision

1. Local development uses Docker Model Runner with its host-side `llama.cpp` engine
   and Metal acceleration. The service is consumed through an OpenAI-compatible API.
2. The default model is the Apache-2.0 Qwen3.5-35B-A3B checkpoint, converted to GGUF
   by `unsloth/Qwen3.5-35B-A3B-GGUF` and selected as `Q5_K_M`. The received artifact
   is repackaged without changing its weights as
   `groot/qwen3.5-35b-a3b:q5-k-m-64k`, with a fixed 65,536-token context. Model
   artifacts are installed locally and are never committed to this repository.
3. `gpt-oss-120b` is a deferred, on-demand independent reasoning/judge candidate. It
   is not required for the v0.3 foundation and must pass the same fixture evaluation
   before adoption.
4. Application code talks to a provider-neutral OpenAI-compatible interface. The
   base URL, model name, timeout, output limit, and sampling temperature are
   configuration, not business logic.
5. Endpoints are local-only by default. A non-local endpoint is rejected unless the
   operator explicitly sets `GROOT_LLM_ALLOW_REMOTE=1`; credentials must not appear
   in endpoint URLs.
6. Structured proposals are constrained by JSON Schema and validated again after
   receipt. The application rejects changed scope identifiers and evidence locators
   that were not supplied to the model.
7. Structured query proposals disable Qwen thinking by default because reasoning
   tokens share the output budget and can prevent the required JSON answer. A
   reasoning-enabled profile must be selected explicitly for hypothesis work and
   evaluated with a larger output budget.
8. Model-generated TypeQL is represented as `UntrustedTypeQLProposal`. The LLM client
   has no query execution or activation method. Parse, schema, read-only, scope, and
   fixture gates from ADR-002 remain mandatory and external to the model.
9. Model responses retain both the requested model reference and the server-reported
   model name, then receive a canonical SHA-256 digest for replay provenance. A
   digest identifies the received response; it does not make its content true.
10. A graph path may be described only as supporting context. The LLM response schema
   permits no causal assertion stronger than `hypothesis`; reviewed evidence and a
   counterfactual test remain necessary for a causal conclusion.

## Consequences

- The M5 Max can provide private, interactive local inference without adding model
  weights to Git or forcing the GROOT services into an architecture-specific image.
- The same application interface can later target an authenticated vLLM or hosted
  endpoint after explicit configuration and evaluation.
- Docker Model Runner's local API is not a production authentication boundary. A
  remote deployment requires TLS, authentication, authorization, rate limits, and
  request/response retention policy outside the LLM.
- Quantization, context size, prompt contract, and model artifact digest must be
  recorded with evaluation results because a model family name alone is insufficient
  for replay.
- Generic model benchmarks do not authorize a release. GROOT must measure TypeQL
  parse/schema/scope/fixture success, evidence fidelity, Korean-language fidelity,
  structured-output validity, latency, and counterfactual reasoning on locked
  scenarios.

## Alternatives considered

- **Ollama:** suitable and OpenAI-compatible, but Docker Model Runner better matches
  the existing local lifecycle and OCI-oriented model management.
- **MLX-LM directly:** useful for Apple-specific experiments and fine-tuning, but the
  initial slice benefits more from the mature `llama.cpp` API and GGUF tooling.
- **vLLM-Metal:** promising for higher concurrency, but it is a separate community
  hardware plugin and is unnecessary for the first single-user vertical slice.
- **A model inside `compose.yaml`:** rejected because it would obscure the host Metal
  execution boundary and make the service stack less portable.
