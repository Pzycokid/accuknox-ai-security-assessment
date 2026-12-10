# Assignment 2: LLMs, Chatbot Architecture and Vector Databases

**Candidate:** Likhith H S, AI Security Engineer Trainee applicant

---

## Q1. Self-rating

Scale: **A** = can code independently · **B** = can code under supervision · **C** = little or no understanding

| Area | Rating | Basis |
|---|:---:|---|
| Machine Learning | **B** | Comfortable with the workflow (data prep, train/test split, metrics, over-fitting) and scikit-learn style models. I'd still want a reviewer for feature engineering and model selection on real production data. |
| Deep Learning | **B** | Built and trained an ANN and a CNN for handwritten-digit recognition (MNIST) in Keras, plus a PyTorch version. I know layers, activations, loss and back-propagation, and dropout. I haven't independently designed architectures beyond standard ones. |
| AI (general) | **B** | Understand search, classical ML vs DL vs generative AI, and where each fits. I use AI tooling in security work (log triage, detection logic). |
| LLM | **B** | Understand transformers at a conceptual level, tokens and context windows, embeddings, RAG, prompting, and function calling. Familiar with the OWASP Top 10 for LLM Applications. I can build a RAG chatbot by following documentation, but not yet fine-tune or serve models independently. |

My background is cyber security (SOC, detection engineering, VAPT, cloud forensics). The "AI Security" part of this role is where my two skill sets meet, and that's why I'm applying.

---

## Q2. Key architectural components of an LLM-based chatbot

### The high-level approach

An LLM on its own only knows its training data, can't see your company's documents, and will confidently make things up. A useful production chatbot is therefore an **orchestration system around the model**. It:

1. receives a message,
2. checks it is safe,
3. finds relevant knowledge (**RAG**, Retrieval-Augmented Generation),
4. builds a prompt from instructions, history and that knowledge,
5. calls the LLM (and, if allowed, tools),
6. checks the answer before it reaches the user,
7. logs everything for monitoring and improvement.

### Architecture diagram

```mermaid
flowchart LR
    U["User<br/>(web / Slack / API)"] --> GW["API Gateway<br/>auth · rate limit"]
    GW --> IG["Input guardrails<br/>prompt-injection check<br/>PII redaction"]
    IG --> OR["Orchestrator"]
    OR <--> MEM[("Conversation<br/>memory")]
    OR --> RET["Retriever<br/>hybrid search + re-rank"]
    RET <--> VDB[("Vector DB")]
    OR --> PB["Prompt builder<br/>system prompt + history<br/>+ retrieved context"]
    PB --> LLM["LLM<br/>(hosted or self-hosted)"]
    LLM <--> TOOLS["Tools / function calls<br/>least privilege"]
    LLM --> OG["Output guardrails<br/>grounding · PII · policy"]
    OG --> U
    OR -.-> OBS["Observability & evaluation<br/>traces · cost · feedback"]

    subgraph Ingestion["Offline ingestion pipeline"]
      D["Documents<br/>PDF · wiki · tickets"] --> CH["Clean + chunk"] --> EMB["Embedding model"] --> VDB
    end
```

### Components

| # | Component | What it does | Key design decisions |
|---|---|---|---|
| 1 | **Client / channel** | Chat UI, Slack/Teams bot or API | Streaming responses for perceived speed |
| 2 | **API gateway** | Authentication, authorisation, rate limiting, quotas | Identifies *who* is asking, which later decides *which documents* they may see |
| 3 | **Input guardrails** | Detect prompt injection and jailbreaks, redact PII/secrets, block off-topic abuse | Rules plus a small classifier model; fail closed |
| 4 | **Orchestrator** | The "brain" that runs the steps below (e.g. LangChain, LlamaIndex or plain code) | Keep it deterministic and testable; the LLM is just one step |
| 5 | **Conversation memory** | Recent turns plus a summary of older ones | Context windows are finite and cost money per token, so summarise |
| 6 | **Ingestion pipeline** (offline) | Load documents → clean → **chunk** (e.g. 300–800 tokens with overlap) → **embed** → store with metadata | Chunk size and metadata (source, date, access level) strongly affect answer quality |
| 7 | **Embedding model** | Turns text into vectors whose distance reflects meaning | The same model must be used for documents and queries |
| 8 | **Vector database + retriever** | Finds the top-k chunks most similar to the question | **Hybrid search** (vector + keyword/BM25) handles exact terms like `CVE-2024-3094`; a **re-ranker** improves precision; filter by the user's permissions |
| 9 | **Prompt builder** | Assembles system prompt, rules, retrieved context (with source IDs) and question | Instruct the model to answer only from context and cite sources |
| 10 | **LLM** | Generates the answer | Hosted API (best quality, data leaves your network) vs self-hosted open model (data stays in, more ops). Trade-offs: quality, latency, cost, privacy |
| 11 | **Tools / function calling** | Lets the model call APIs (search tickets, look up an asset) | Least privilege, allow-listed tools, human approval for anything that changes state |
| 12 | **Output guardrails** | Check grounding (is the claim supported by the context?), leak of PII/secrets/system prompt, unsafe content; sanitise before rendering | Never render model output as raw HTML/SQL/shell |
| 13 | **Observability & evaluation** | Traces of every step, token cost, latency, user feedback; offline test set measured on faithfulness, relevance and refusal correctness | Run evals on every prompt or model change, like regression tests |
| 14 | **Caching & cost control** | Cache embeddings and frequent answers; token budgets per user | Prevents runaway cost (a denial-of-wallet risk) |

### Request walk-through

1. *"Which of our servers are affected by the new OpenSSH CVE?"* arrives from an authenticated SOC analyst.
2. The input guard finds no injection or secrets.
3. The retriever runs hybrid search for "OpenSSH CVE", filtered to documents this analyst may read. It returns the advisory plus the asset-inventory runbook.
4. The prompt builder combines the system rules, the last 3 turns, the 5 best chunks and the question.
5. The LLM calls the allow-listed `query_asset_inventory(package="openssh")` tool (read-only), then writes the answer with citations.
6. The output guard checks that every claim maps to a cited chunk or tool result, then returns the answer.
7. The trace is logged. Thumbs up or down feeds the evaluation set.

### Security view (the part I would own as an AI Security Engineer)

The OWASP **Top 10 for LLM Applications (2025)** maps directly onto these components:

| Risk | Where it hits | Control |
|---|---|---|
| LLM01 Prompt injection (direct, and *indirect* via retrieved documents) | Input, retriever | Input classifier, treat retrieved text as data rather than instructions, privilege separation |
| LLM02 Sensitive information disclosure | Retriever, output | Per-user access filters in the vector DB, PII redaction, output scanning |
| LLM05 Improper output handling | Client, tools | Encode/escape output; never `eval` it or pass it to a shell or SQL |
| LLM06 Excessive agency | Tools | Least privilege, read-only by default, human-in-the-loop for actions |
| LLM07 System prompt leakage | Prompt builder | Keep no secrets in prompts; secrets live in the backend |
| LLM08 Vector & embedding weaknesses | Vector DB | Tenant isolation, access control on embeddings, poisoning checks at ingestion |
| LLM10 Unbounded consumption | Gateway | Rate limits, token budgets, timeouts |

---

## Q3. Vector databases

### What is a vector database?

Machine-learning models can turn any piece of content (a sentence, an image, a log line) into an **embedding**: a list of numbers, typically 384–3072 of them. Items with similar *meaning* end up close together in that space. "Reset my password" and "I forgot my login credentials" share almost no words but have nearby vectors.

A **vector database** stores these vectors together with the original data and metadata, and answers one question fast: *"give me the k items nearest to this query vector."*

```mermaid
flowchart LR
    T1["'Brute-force SSH login attempts'"] --> E1["Embedding model"] --> V1["[0.12, -0.80, 0.33, ...]"]
    Q["Query: 'password guessing attack'"] --> E2["Embedding model"] --> V2["[0.10, -0.77, 0.35, ...]"]
    V1 --- S["Cosine similarity = 0.91<br/>→ returned as a match"]
    V2 --- S
```

**Why a normal database is not enough**

| | Relational DB (SQL) | Vector DB |
|---|---|---|
| Query type | Exact match / ranges: `WHERE email = ...` | Similarity: "nearest to this vector" |
| Index | B-tree, hash | ANN indexes: **HNSW** (graph), **IVF** (clusters), **PQ** (compression) |
| Result | Exact | *Approximate*, trading a little recall for very large speed-ups |
| Typical use | Transactions, reports | Semantic search, RAG, recommendations, de-duplication, anomaly detection |

Comparing a query against millions of vectors one by one (brute force) is too slow. **Approximate Nearest Neighbour (ANN)** indexes fix this. HNSW, the most common, builds a multi-layer "small-world" graph: a search starts at a coarse top layer and greedily walks closer to the query on each lower layer. Only a tiny fraction of the vectors gets visited, and recall usually stays above 95%.

**Features that matter in practice:** metadata filtering (`severity = critical AND date > 2025`), hybrid search (dense + keyword), CRUD and real-time updates, persistence and backups, horizontal scaling, multi-tenancy and access control.

### Choosing one for a defined problem

**Hypothetical problem: an AI "SOC copilot" for a security team**

- Knowledge base: about 2 million chunks from threat-intel reports, CVE advisories, internal runbooks and 5 years of past incident tickets. It grows by about 10k chunks a day.
- Analysts ask natural-language questions: "have we seen this TTP before?", "what's the runbook for a Kubernetes pod running a crypto-miner?"
- **Constraints:**
    1. Incident data is sensitive, so it must be **self-hosted** (on-prem or our own cloud VPC); no SaaS.
    2. Queries must **filter by metadata**: customer/tenant, severity, product, date, and the analyst's clearance.
    3. **Exact identifiers** (CVE IDs, hashes, IPs) must match, not just "similar meaning", so we need **hybrid search**.
    4. Latency under about 100 ms for retrieval; a small team to operate it.

**Options compared**

| Option | Type | Self-host | Metadata filtering | Hybrid (sparse + dense) | Ops effort | Fit |
|---|---|---|---|---|---|---|
| **FAISS** | Library (Meta) | Yes, embedded | Very limited | No | Must build persistence, API and filters yourself | Good for research and benchmarks, not a service |
| **Chroma** | Embedded / light server | Yes | Basic | Limited | Very low | Great for prototypes; less proven at multi-million scale |
| **pgvector** | PostgreSQL extension | Yes | Full SQL `WHERE`, joins | Via Postgres full-text search | Low if you already run Postgres | Strong for < ~1–5M vectors when you want one DB |
| **Pinecone** | Managed SaaS | **No** | Yes | Yes | Lowest | Ruled out: data would leave our environment |
| **Milvus** | Distributed DB | Yes | Yes | Yes | **High** (many components) | Built for billions of vectors, overkill here |
| **Weaviate** | DB with modules | Yes | Yes | Yes (BM25 + vector) | Medium | Good alternative |
| **Qdrant** | Rust vector DB | Yes (single binary/Docker, or cluster) | **Rich payload filters applied during search** | Yes (sparse + dense vectors) | Low–medium | **Best fit** |

**My choice: Qdrant**, with pgvector as the runner-up.

1. **Self-hosted and simple to run.** One container for this scale, with a cluster mode if we grow. That meets the data-sovereignty constraint with a small team.
2. **Filtering during search, not after.** Qdrant applies payload filters inside the HNSW search. Post-filtering (search top-k, then drop the forbidden results) can return too few results, or tempt developers to skip the check. For a multi-tenant SOC, **every query is filtered by tenant and clearance**. That's a security control, not just a relevance tweak (it addresses OWASP LLM08).
3. **Hybrid search.** Dense vectors catch "password guessing ≈ brute force"; sparse vectors catch the exact `CVE-2024-3094`.
4. **Security features.** API-key / JWT-based access control, TLS, and snapshots for backup and recovery.
5. **Performance.** HNSW with optional quantisation keeps 2M × 768-dim vectors in a few GB of RAM, so retrieval stays well under the latency budget.

**When I'd pick pgvector instead:** if the team already runs PostgreSQL, the corpus stays under a few million chunks, and they'd rather not add a new system. One database, SQL joins between vectors and incident tables, and existing backup and access-control processes.

**How I would validate the choice before committing:** load a 100k-chunk sample into Qdrant and pgvector, run 200 real analyst questions with known correct answers, and compare recall@10, p95 latency and filtered-query correctness (does a tenant ever see another tenant's data?).

### Assumptions

- Numbers (2M chunks, 10k/day, 100 ms) are illustrative to make the trade-offs concrete.
- Feature descriptions reflect the products' public documentation at the time of writing. Exact capabilities change between versions and should be re-checked before a real deployment.
