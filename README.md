# JFinTEB: Japanese Financial Text Embedding Benchmark

<h4 align="center">
    <p>
        <b>README</b> |
        <a href="./leaderboard.md">leaderboard</a> |
        <a href="./submission.md">submission guideline</a>
    </p>
</h4>

JFinTEB is a financial benchmark for evaluating Japanese text embedding models.

This is an easy-to-use evaluation script designed for JFinTEB evaluation.

JFinTEB leaderboard is [here](leaderboard.md). If you would like to submit your model, please refer to the [submission guideline](submission.md).
The leaderboard was re-measured in 1.0.1 after an embedding-cache fix; see [CHANGELOG.md](CHANGELOG.md).

## Quick start

```bash
git clone git@github.com:retarfi/JFinTEB
cd JFinTEB
poetry install
poetry run pytest tests
```

The following command evaluate the specified model on the all the tasks in JFinTEB.

```bash
poetry run python -m jfinteb \
  --embedder SentenceBertEmbedder \
  --embedder.model_name_or_path "<model_name_or_path>" \
  --save_dir "output/<model_name_or_path>"
```

> [!NOTE]
> In order to gurantee the robustness of evaluation, a validation dataset is mandatorily required for hyperparameter tuning.
> For a dataset that doesn't have a validation set, we set the validation set the same as the test set.

By default, the evaluation tasks are read from `src/jfinteb/configs/jfinteb.jsonnet`.
If you want to evaluate the model on a specific task, you can specify the task via `--evaluators` option with the task config.

```bash
poetry run python -m jfinteb \
  --evaluators "src/configs/tasks/jsts.jsonnet" \
  --embedder SentenceBertEmbedder \
  --embedder.model_name_or_path "<model_name_or_path>" \
  --save_dir "output/<model_name_or_path>"
```

> [!NOTE]
> If you want to exclude some tasks, use `--eval_exclude "`. Similarly, you can also use `--eval_include` to include only evaluation datasets you want.

> [!NOTE]
> If you want to log model predictions to further analyze the performance of your model, you may want to use `--log_predictions true` to enable all evaluators to log predictions. It is also available to set whether to log in the config of evaluators.

> [!NOTE]
> **Embedding caches.** With `--save_dir`, embeddings are cached under `<save_dir>/cache/<task>/` and reused when `--overwrite_cache` is false. Up to 1.0.0, caches of tensor-output embedders (any `torch_dtype` in `model_kwargs`, and every embedder once a retrieval task has run) were written with `torch.save` but read back as raw arrays. A second run in the same `save_dir` therefore failed or silently used wrong embeddings. A first run was not affected. Since 1.0.1, caches carry a `.meta.json` file (shape, dtype and a hash of the texts, prefix and encode options), and a cache that does not match is re-encoded. See [CHANGELOG.md](CHANGELOG.md).

## Multi-GPU support

There are two ways to enable multi-GPU evaluation.

* New class `DataParallelSentenceBertEmbedder` ([here](src/jfinteb/embedders/data_parallel_sbert_embedder.py)).

```bash
poetry run python -m jfinteb \
  --evaluators "src/configs/tasks/jsts.jsonnet" \
  --embedder DataParallelSentenceBertEmbedder \
  --embedder.model_name_or_path "<model_name_or_path>" \
  --save_dir "output/<model_name_or_path>"
```

* With `torchrun`, multi-GPU in [`TransformersEmbedder`](src/jfinteb/embedders/transformers_embedder.py) is available. For example,

```bash
MODEL_NAME=<model_name_or_path>
MODEL_KWARGS="\{\'torch_dtype\':\'torch.bfloat16\'\}"
torchrun \
    --nproc_per_node=$GPUS_PER_NODE --nnodes=1 \
    src/jfinteb/__main__.py --embedder TransformersEmbedder \
    --embedder.model_name_or_path ${MODEL_NAME} \
    --embedder.pooling_mode cls \
    --embedder.batch_size 4096 \
    --embedder.model_kwargs ${MODEL_KWARGS} \
    --embedder.max_seq_length 512 \
    --save_dir "output/${MODEL_NAME}" \
    --evaluators src/jfinteb/configs/jfinteb.jsonnet
```

Note that the batch size here is global batch size (`per_device_batch_size` × `n_gpu`).

## Docker

A Dockerfile is provided for GPU environments. It uses CUDA 12.4 with Python 3.10 on Ubuntu 22.04.

```bash
docker build -t jfinteb .
docker run --gpus all -v $(pwd)/output:/app/output jfinteb \
  poetry run python -m jfinteb \
  --embedder SentenceBertEmbedder \
  --embedder.model_name_or_path "<model_name_or_path>" \
  --save_dir "output/<model_name_or_path>"
```

## Acknowledgements

This project is based on [JMTEB (Japanese Massive Text Embedding Benchmark)](https://github.com/sbintuitions/JMTEB) by [SB Intuitions](https://github.com/sbintuitions). We gratefully acknowledge their foundational work in Japanese text embedding evaluation.

The original JMTEB project is licensed under [CC-BY-SA-4.0](https://creativecommons.org/licenses/by-sa/4.0/), and this project follows the same license terms.

If you use JMTEB or this benchmark, please cite the original benchmark:

```
@inproceedings{li2026jmteb,
    author = {Li, Shengzhe and Ohagi, Masaya and Ri, Ryokan and Fukuchi, Akihiko and Shibata, Tomohide and Kawahara, Daisuke},
    title = {{JMTEB and JMTEB-lite: Japanese Massive Text Embedding Benchmark and Its Lightweight Version}},
    booktitle = "Proceedings of the Fifteenth Language Resources and Evaluation Conference",
    month = may,
    year = "2026",
    address = "Palma, Mallorca, Spain",
    publisher = "European Language Resources Association",
    note = "to appear",
}
```

## Citation

```
@inproceedings{suzuki2026jfinteb,
    title={{JFinTEB: Japanese Financial Text Embedding Benchmark}},
    author={Masahiro Suzuki and Hiroki Sakaji},
    year={2026},
    booktitle = {Proceedings of the 49th International ACM SIGIR Conference on Research and Development in Information Retrieval},
    pages = {3413–3417},
    url = {https://doi.org/10.1145/3805712.3808595},
    doi = {10.1145/3805712.3808595}
}
```
