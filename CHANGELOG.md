# Changelog

## 1.0.1

### Fixed: embedding cache reuse returned wrong embeddings

With `--save_dir`, embeddings are cached under `<save_dir>/cache/<task>/` and reused when `--overwrite_cache` is
false. In 1.0.0, caches of tensor-output embedders were written with `torch.save` but always read back as raw
`float32` arrays (`np.memmap`). The file header was therefore read as embedding values and every row was shifted.
Tensor-output embedders are `SentenceBertEmbedder`/`DataParallelSentenceBertEmbedder`/`TransformersEmbedder` with any
`torch_dtype` in `model_kwargs`, and every embedder (including `OpenAIEmbedder`) once a retrieval or reranking task
has run in the same process. Caches were also not keyed on the input texts, the prefix or the encode options. A cache
computed with another prefix or other data was therefore reused without any warning.

Caches are now written in one raw format with a `<cache>.meta.json` file. The file records the shape, the dtype and a
hash of the texts, the prefix and the encode options. A cache whose metadata does not match is re-encoded. A corrupted
cache raises an error. Caches written by 1.0.0 (no metadata file) are read according to their actual format after a
shape check, or rejected with an error, and a warning says that their inputs cannot be verified. Run with
`--overwrite_cache true` or delete such caches. Only `src/jfinteb/embedders/base.py` changes (tests:
`tests/embedders/test_cache.py`). Tasks, evaluators, classifiers, configs and defaults are unchanged.

**Who is affected:** anyone who ran a second or resumed evaluation into an existing `save_dir` with
`--overwrite_cache false`. All examples in `docs/examples/` use this setting. A first run into a new `save_dir` is not
affected. In such a reused run, a task either failed (`Input contains infinity` / `NaN`) or was scored silently on
shifted embeddings. Which of the two happened depended on the model and the task.

### Leaderboard re-measured

All 14 models in `docs/results/` were evaluated again with the fixed code, each into a new `save_dir`. The 1.0.0 values
are kept next to each file as `summary_v1.0.0.json`, and `leaderboard.md` was regenerated with `make_leaderboard.py`
(it reads only `summary.json`). The configuration is the one in `docs/examples/sentencebert_1gpu.sh` and
`openai_embedder.sh`. For local models this is `SentenceBertEmbedder` with `model_kwargs {"torch_dtype":
"torch.float16"}`, device `cuda`, no prefixes, the model's default maximum length and the default batch size (32). For
the two OpenAI models it is `OpenAIEmbedder` with its defaults. The suite is `src/jfinteb/configs/jfinteb.jsonnet` (11
tasks, 1.0.0 classifiers). Libraries: torch 2.13.0, transformers 4.57.6, sentence-transformers 4.1.0,
scikit-learn 1.9.0, datasets 3.5.0. Notes:

- **ruri-v3-130m** runs in float32 (no `torch_dtype`, as in the README's basic command). In float16 at its default
  maximum length (8,192), 9 `industry17` inputs give non-finite embeddings, and the logistic regression fails. The
  other ruri-v3 models do not give non-finite values. For reference, bfloat16 gives an average of 79.08 (float32: 79.12).
- **bert-base-japanese** is loaded as `tohoku-nlp/bert-base-japanese`, the current name of `cl-tohoku/bert-base-japanese`.
- **jina-embeddings-v3** uses the plain `SentenceBertEmbedder` (no task adapter) and needs `einops` installed.
- **chABSA:** the original location of `chABSA-dataset.zip` (Amazon S3) returns HTTP 404. The `retarfi/JFinTEB` dataset
  now hosts an unmodified copy of the original archive (CC BY 4.0, SHA-256 `713d50e1…f67a`, from the Internet Archive
  capture of 2020-12-26), and its loader downloads it from there. The splits are the same as in 1.0.0 (train 1,558 /
  validation 222 / test 447): 7 of the 14 models give exactly their 1.0.0 chABSA score. Repackaged copies of chABSA (for
  example a single combined JSON file) give different splits after the loader's shuffle.
- **Clustering is not deterministic:** `ClusteringEvaluator` uses `random_seed=None`. On identical embeddings
  (multilingual-e5-small), `economy_watchers_survey_reason` ranged from 26.29 to 28.06 over 8 runs. This is about
  ±0.1 pt on the overall average. This behaviour is unchanged in 1.0.1.
- Some 1.0.0 files also contained `industry33` and `multifin_ja`. These tasks are not in the suite and were not
  re-measured. They remain in `summary_v1.0.0.json` only.
- Reusing the caches in a second run with the fixed code gave identical scores on all tasks except the clustering task
  (checked for multilingual-e5-small and text-embedding-3-small).

Average over the 11 tasks (×100) and the largest per-task difference:

| Model | Avg. 1.0.0 | Avg. 1.0.1 | Δ Avg. | max \|Δ\| (task) |
|:--|--:|--:|--:|:--|
| sarashina-embedding-v1-1b | 80.95 | 80.89 | -0.05 | 2.12 (Wikinews classification) |
| ruri-v3-310m | 79.39 | 79.33 | -0.06 | 2.22 (Industry17) |
| ruri-v3-130m | 79.07 | 79.12 | +0.05 | 0.88 (Reason) |
| text-embedding-3-large | 78.98 | 78.92 | -0.06 | 0.78 (Wikinews classification) |
| GLuCoSE-base-ja-v2 | 78.55 | 78.70 | +0.15 | 3.70 (PFMT) |
| ruri-v3-30m | 77.98 | 77.98 | +0.00 | 0.87 (Wikinews classification) |
| ruri-v3-70m | 77.68 | 77.97 | +0.29 | 1.65 (Reason) |
| jina-embeddings-v3 | 79.02 | 77.96 | -1.07 | 15.00 (Industry17) |
| multilingual-e5-large | 79.28 | 77.19 | -2.10 | 28.49 (Industry17) |
| multilingual-e5-small | 75.18 | 75.09 | -0.09 | 17.60 (Industry17) |
| multilingual-e5-base | 76.18 | 74.71 | -1.47 | 18.03 (Industry17) |
| text-embedding-3-small | 74.32 | 74.63 | +0.31 | 3.16 (Wikinews classification) |
| bert-base-japanese-fin-additional | 59.34 | 59.27 | -0.07 | 0.56 (Wikinews classification) |
| bert-base-japanese | 57.24 | 56.84 | -0.40 | 3.20 (Industry17) |

Not every difference comes from the cache bug. Scoring the new embeddings through an emulated 1.0.0 cache reuse
reproduces the 1.0.0 retrieval values of several models (multilingual-e5-base/-large, jina-embeddings-v3, both OpenAI
models; PFMT of GLuCoSE-base-ja-v2). The large Industry17 drops of multilingual-e5 and jina-embeddings-v3 (−15 to
−28 pt) are not caused by the cache bug. The 1.0.0 classifiers are sensitive to embedding normalization: on these
models' L2-normalized embeddings the default logistic regression does not converge well and k-NN is selected on
validation, while the 1.0.0 values are close to scores on un-normalized embeddings. 1.0.1 keeps the 1.0.0 classifiers
unchanged; this sensitivity is fixed in JFinTEB v2.
