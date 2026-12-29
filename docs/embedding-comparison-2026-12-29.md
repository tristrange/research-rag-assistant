# Local embedding comparison, 29 December 2026

Keep the current index and retrieval defaults. On 60 inspected questions,
plain EmbeddingGemma 2 ranked the labelled evidence in its first six chunks
more often than plain Nomic. The advantage narrowed after the existing
reranker and page reserve. No answers were generated or graded in this
retrieval comparison. The [project status](status.md) is unchanged.

## Complete evidence coverage

A question counts once when every labelled quote appears on its expected
page in a returned chunk, using the existing `evidence_found` normalization.
The six nearest chunks and the 20 candidates come from pgvector cosine
distance within the target paper. The final six comprise five BGE selections
from the 20 plus the vector reserve, preferring a new page.

| Embedding input | Nearest 6 | Nearest 20 | Final 6 | Reworded nearest 6 | Reworded final 6 | Both wordings, final 6 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Nomic, plain (current) | 49 | 55 | 48 | 48 | 50 | 47 |
| Nomic, prefixed | 50 | 55 | 50 | 51 | 51 | 49 |
| EmbeddingGemma 2, plain | 53 | 55 | 50 | 54 | 49 | 48 |
| EmbeddingGemma 2, QA prefixes | 50 | 55 | 49 | 50 | 49 | 48 |

All columns count questions out of 60. All four top-20 lists also covered
55 on the rewordings. The corpus contains 74 labels, of which 67 matched
at least one indexed chunk. Two labels occur on the right page but cross
chunk boundaries. Five more matched only under a diagnostic comparison
that normalized Unicode and stripped non-alphanumerics. These seven labels
affect five questions. We retained all five in the denominator. The test can
miss equivalent support and cannot establish that an answer is correct.

| Original wording | Label recall, nearest 6 | Label recall, final 6 | First matching quote MRR@6, nearest | MRR@6, final |
| --- | ---: | ---: | ---: | ---: |
| Nomic, plain | 61/74 | 60/74 | .7233 | .7339 |
| Nomic, prefixed | 62/74 | 62/74 | .7567 | .7317 |
| EmbeddingGemma 2, plain | 65/74 | 62/74 | .7719 | .7519 |
| EmbeddingGemma 2, QA prefixes | 62/74 | 61/74 | .7644 | .7492 |

Reciprocal rank uses the first chunk matching any label and zero for a
miss. Complete coverage requires all labels.

## What changed

- Prefixed Nomic and plain EmbeddingGemma 2 both recovered the same two
  original questions after selection, with no losses against the current
  final six. Both gains were on the sample paper. Prefixed Nomic gained one
  reworded case while plain EmbeddingGemma 2 lost one.
- Plain EmbeddingGemma 2 covered the same 53 questions under both wordings
  in its nearest six, plus one more on the rewordings. On original wording,
  final selection lost four of those 53 and recovered one other case.
- Compared directly with the current final six, plain EmbeddingGemma 2's
  nearest six gained six original cases and lost one, the r3 adipose-depot
  question. Inspecting this alternative after seeing the results is exploratory.
  Changing both the embedding and selection rules would require new evidence.
- The six r3 answerable cases showed no gain from plain EmbeddingGemma 2
  after selection. Both it and the current pipeline covered five under the
  strict matcher. The remaining case had unmatchable labels. The historical
  saved-source answer experiments used a different extraction snapshot.

## Design and limits

The sample suite contributed 18 answerable questions and three other paper
suites contributed eight each. The three historical reserved rounds added
six each. All are now development cases. One local GPT-OSS 20B rewording per
question used only the question texts. These variants were frozen across
arms and have no independent semantic review. The collection covers four
known papers and excludes unanswerable controls and cross-paper retrieval.

Every arm rebuilt the index from the same PDF hashes in disposable PostgreSQL
17 with pgvector. The application extracted 1,043 chunks with PyMuPDF 2.3,
500 characters and 100 overlap. All arms matched the same chunk fingerprint
and used 768 dimensions. The local wrapper applied prefixes only at embedding
time. BGE always received the original unprefixed inputs for each wording.
The [Nomic instructions](https://huggingface.co/nomic-ai/nomic-embed-text-v1.5)
use `search_query: ` and `search_document: `. The
[Google QA instructions](https://huggingface.co/google/embeddinggemma-2)
use `task: question answering | query: ` and `title: none | text: `.
No title was inferred. Switching model or prefix policy requires reindexing.
An application change should record the prefix policy in index provenance.

The first attempt failed during vector fingerprint serialization before
scoring. Its replacement reused the frozen questions, hashed the numeric
vector lists and verified each index before and after the searches. A
separate check recomputed all saved quote matches from re-extracted chunks.
Warm-ups and repetitions were excluded from quality counts. This experiment
does not establish an end-to-end performance baseline.

## Local resource observations

| Input | Four-paper indexing | Median retrieval | Ollama model size while loaded |
| --- | ---: | ---: | ---: |
| Nomic, plain | 13.82 s | 315 ms | 324 MB |
| Nomic, prefixed | 13.40 s | 311 ms | 324 MB |
| EmbeddingGemma 2, plain | 14.65 s | 322 ms | 346 MB |
| EmbeddingGemma 2, QA prefixes | 13.42 s | 317 ms | 346 MB |

Indexing sums one pass over the four PDFs after an embedding warm-up.
Retrieval includes query embedding, database ranking and BGE selection.
Each arm used one warm-up and five measured runs for the first question
on each paper. All 20 measured selections per arm matched their respective
warm-ups. The arms ran in table order, with cache and model residency
effects. Ollama reported the individual loaded model size, not peak memory.
Nomic remained loaded during the Gemma arms. Small timing differences
do not establish a speed advantage.

## Provenance

- Application `84d861a930624619a8574291af802bc2f3294a6f`, Ollama 0.40.26,
  sentence-transformers 6.3.0, BAAI/bge-reranker-base revision
  `2cfc18c9415c912f9d8155881c133215df768a70`.
- Nomic `0a109f422b47`, EmbeddingGemma 2 270M `3963be2b1673`,
  GPT-OSS 20B `9ba9cc2b4e02` (Ollama digest prefixes).
- Local ignored directory `evaluation-results/embedding-comparison-20261229T010445Z-TrmMsj/trial2/`.
  The parent retains the failed attempt and rewording calls. The successful
  directory retains scripts, settings, model and vector fingerprints, raw
  observations and the aggregate summary.
- SHA-256 of `samples.jsonl` is
  `e35116ea64968dbee31b2f06c9d3b56ac34e9fec020b2ec2971db44b91cd62b0`.
  SHA-256 of `summary.json` is
  `05af402b8ef4cc51c63ffb9e8e52d3d91c2399e042efad613fe846ad0410412a`.
