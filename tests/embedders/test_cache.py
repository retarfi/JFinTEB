"""Embedding cache: write -> reuse must give the same embeddings for every embedder / output-mode path.

Before the fix, tensor-output embedders (any `torch_dtype` in model_kwargs, and every embedder after a
Retrieval/Reranking evaluator called `set_output_tensor()`) wrote caches with torch.save but read them back as a raw
np.memmap, so reused embeddings were silently wrong.
"""
from __future__ import annotations

import json
from types import SimpleNamespace

import numpy as np
import pytest
import torch

from jfinteb.embedders.base import TextEmbedder

TEXTS = [f"テスト文 {i} 金利と為替の動き" + "あ" * i for i in range(9)]
TINY = "prajjwal1/bert-tiny"


class StubEmbedder(TextEmbedder):
    """Deterministic embedder returning numpy (like OpenAIEmbedder) or tensors."""

    def __init__(self, tensor: bool = False, dtype: torch.dtype = torch.float32) -> None:
        self.calls = 0
        self.dtype = dtype
        self.set_output_tensor() if tensor else self.set_output_numpy()

    def get_output_dim(self) -> int:
        return 6

    def encode(self, text, prefix=None, **kwargs):
        self.calls += 1
        out = np.stack([np.arange(6, dtype=np.float32) * 0.1 + len(t) + (0.5 if prefix else 0.0) for t in text])
        if self.convert_to_tensor:
            return torch.from_numpy(out).to(self.dtype)
        return out


def as_np(x) -> np.ndarray:
    if isinstance(x, torch.Tensor):
        return x.float().numpy()
    return np.asarray(x, dtype=np.float32)


def write_then_reuse(emb: TextEmbedder, path, prefix=None, **kw):
    first = emb.batch_encode_with_cache(TEXTS, prefix=prefix, cache_path=path, overwrite_cache=False, **kw)
    first = first.clone() if isinstance(first, torch.Tensor) else np.array(first)
    second = emb.batch_encode_with_cache(TEXTS, prefix=prefix, cache_path=path, overwrite_cache=False, **kw)
    return first, second


def assert_same(first, second, emb: TextEmbedder):
    assert type(first) is type(second) or (isinstance(first, np.ndarray) and isinstance(second, np.ndarray))
    if emb.convert_to_tensor:
        assert isinstance(second, torch.Tensor) and second.dtype == first.dtype
    else:
        assert isinstance(second, np.ndarray)
    np.testing.assert_array_equal(as_np(first), as_np(second))


@pytest.mark.parametrize("tensor", [False, True])
@pytest.mark.parametrize("dtype", ["float32", "float16", "bfloat16"])
def test_stub_write_reuse_equal(tmp_path, tensor, dtype):
    if dtype == "bfloat16" and not tensor:
        pytest.skip("numpy output has no bfloat16")
    emb = StubEmbedder(tensor=tensor)
    path = tmp_path / "x.bin"
    first, second = write_then_reuse(emb, path, dtype=dtype)
    assert emb.calls == 1  # the second call was served from the cache
    assert_same(first, second, emb)
    meta = json.loads((tmp_path / "x.bin.meta.json").read_text())
    disk = np.dtype("float32" if dtype == "bfloat16" else dtype)
    assert meta["shape"] == [len(TEXTS), 6] and meta["disk_dtype"] == str(disk)
    assert path.stat().st_size == len(TEXTS) * 6 * disk.itemsize  # raw array, no header
    np.testing.assert_array_equal(np.fromfile(path, dtype=disk).reshape(len(TEXTS), 6), as_np(first))


def test_cache_written_in_numpy_mode_reused_in_tensor_mode(tmp_path):
    """Classification evaluators run in numpy mode, retrieval evaluators switch the embedder to tensor mode."""
    emb = StubEmbedder(tensor=False)
    path = tmp_path / "x.bin"
    first = np.array(emb.batch_encode_with_cache(TEXTS, cache_path=path))
    emb.set_output_tensor()
    second = emb.batch_encode_with_cache(TEXTS, cache_path=path)
    assert isinstance(second, torch.Tensor) and emb.calls == 1
    np.testing.assert_array_equal(first, second.numpy())


@pytest.mark.parametrize("change", ["prefix", "texts", "kwargs"])
def test_stale_cache_is_reencoded(tmp_path, change):
    emb = StubEmbedder()
    path = tmp_path / "x.bin"
    emb.batch_encode_with_cache(TEXTS, cache_path=path)
    texts, prefix, kw = list(TEXTS), None, {}
    if change == "prefix":
        prefix = "query: "
    elif change == "texts":
        texts[3] = "別の文"
    else:
        kw = {"foo": 1}
    out = emb.batch_encode_with_cache(texts, prefix=prefix, cache_path=path, **kw)
    assert emb.calls == 2
    np.testing.assert_array_equal(as_np(out), emb.encode(texts, prefix=prefix))


def test_overwrite_cache_reencodes(tmp_path):
    emb = StubEmbedder()
    path = tmp_path / "x.bin"
    emb.batch_encode_with_cache(TEXTS, cache_path=path)
    emb.batch_encode_with_cache(TEXTS, cache_path=path, overwrite_cache=True)
    assert emb.calls == 2


def test_corrupted_cache_fails_loudly(tmp_path):
    emb = StubEmbedder()
    path = tmp_path / "x.bin"
    emb.batch_encode_with_cache(TEXTS, cache_path=path)
    with open(path, "ab") as f:
        f.write(b"\0" * 8)
    with pytest.raises(ValueError, match="Corrupted"):
        emb.batch_encode_with_cache(TEXTS, cache_path=path)


@pytest.mark.parametrize("tensor", [False, True])
def test_legacy_torch_save_cache_is_read_correctly(tmp_path, tensor):
    emb = StubEmbedder(tensor=tensor)
    path = tmp_path / "x.bin"
    expected = torch.from_numpy(emb.encode(TEXTS) if not tensor else emb.encode(TEXTS).numpy())
    torch.save(expected, path)  # what the old code wrote for tensor-output embedders
    out = emb.batch_encode_with_cache(TEXTS, cache_path=path)
    np.testing.assert_array_equal(as_np(out), expected.numpy())
    assert isinstance(out, torch.Tensor) == tensor


def test_legacy_torch_save_cache_wrong_shape_fails(tmp_path):
    emb = StubEmbedder(tensor=True)
    path = tmp_path / "x.bin"
    torch.save(torch.zeros(len(TEXTS) + 1, 6), path)
    with pytest.raises(ValueError, match="Legacy torch.save cache"):
        emb.batch_encode_with_cache(TEXTS, cache_path=path)


def test_legacy_memmap_cache(tmp_path):
    emb = StubEmbedder()
    path = tmp_path / "x.bin"
    expected = emb.encode(TEXTS)
    expected.astype(np.float32).tofile(path)  # what the old code wrote for numpy-output embedders
    np.testing.assert_array_equal(as_np(emb.batch_encode_with_cache(TEXTS, cache_path=path)), expected)

    np.zeros((len(TEXTS) + 2, 6), dtype=np.float32).tofile(path)  # wrong size: old code read the first rows silently
    with pytest.raises(ValueError, match="bytes, expected"):
        emb.batch_encode_with_cache(TEXTS, cache_path=path)

    partial = expected.copy()
    partial[5:] = 0  # memmap preallocated by an interrupted run
    partial.tofile(path)
    with pytest.raises(ValueError, match="all-zero rows"):
        emb.batch_encode_with_cache(TEXTS, cache_path=path)


def test_evaluator_reuse_gives_same_scores(tmp_path):
    """End to end: classification then retrieval (which calls set_output_tensor), run twice on the same cache."""
    from evaluator.test_classification_evaluator import DummyClassificationDataset
    from evaluator.test_retrieval_evaluator import DummyDocDataset, DummyQueryDataset

    from jfinteb.evaluators import ClassificationEvaluator, RetrievalEvaluator

    class HashEmbedder(StubEmbedder):
        def encode(self, text, prefix=None, **kwargs):
            self.calls += 1
            rng = [np.random.default_rng(abs(hash((prefix, t))) % 2**32) for t in text]
            out = np.stack([r.standard_normal(6).astype(np.float32) for r in rng])
            return torch.from_numpy(out) if self.convert_to_tensor else out

    def run(emb):
        cls = ClassificationEvaluator(DummyClassificationDataset(), DummyClassificationDataset(),
                                      DummyClassificationDataset(), prefix="p: ")
        ret = RetrievalEvaluator(DummyQueryDataset(), DummyQueryDataset(), DummyDocDataset(), query_prefix="q: ")
        return [ev(emb, cache_dir=tmp_path / name).details for name, ev in (("cls", cls), ("ret", ret))]

    emb = HashEmbedder()
    first = run(emb)
    n_calls = emb.calls
    emb.set_output_numpy()  # a fresh embedder starts in numpy mode
    second = run(emb)
    assert emb.calls == n_calls  # everything came from the cache
    assert json.dumps(first, sort_keys=True, default=str) == json.dumps(second, sort_keys=True, default=str)


# Real embedder classes (tiny model from the HF cache; CPU).
@pytest.mark.parametrize("model_kwargs", [None, {"torch_dtype": "float16"}, {"torch_dtype": "bfloat16"}])
@pytest.mark.parametrize("cls_name", ["SentenceBertEmbedder", "TransformersEmbedder"])
def test_real_embedders_write_reuse_equal(tmp_path, cls_name, model_kwargs):
    from jfinteb.embedders.sbert_embedder import SentenceBertEmbedder
    from jfinteb.embedders.transformers_embedder import TransformersEmbedder

    cls = {"SentenceBertEmbedder": SentenceBertEmbedder, "TransformersEmbedder": TransformersEmbedder}[cls_name]
    kw = {"device": "cpu"} if cls is not TransformersEmbedder else {}
    emb = cls(TINY, model_kwargs=dict(model_kwargs) if model_kwargs else None, **kw)
    for tensor_mode in ([False, True] if model_kwargs is None else [True]):
        if tensor_mode:
            emb.set_output_tensor()  # as RetrievalEvaluator does
        first, second = write_then_reuse(emb, tmp_path / f"{tensor_mode}.bin")
        assert_same(first, second, emb)


def test_dp_sbert_write_reuse_equal(tmp_path):
    from jfinteb.embedders.data_parallel_sbert_embedder import DataParallelSentenceBertEmbedder

    emb = DataParallelSentenceBertEmbedder(TINY, model_kwargs={"torch_dtype": "float16"})
    first, second = write_then_reuse(emb, tmp_path / "x.bin")
    assert_same(first, second, emb)


@pytest.mark.parametrize("tensor", [False, True])
def test_openai_write_reuse_equal(tmp_path, mocker, tensor):
    mocker.patch("jfinteb.embedders.openai_embedder.OpenAI")
    from jfinteb.embedders import OpenAIEmbedder

    emb = OpenAIEmbedder(model="text-embedding-3-small", dim=8)

    def create(input, model, **kwargs):
        return SimpleNamespace(data=[SimpleNamespace(embedding=[len(t) * 0.01 + j for j in range(8)]) for t in input])

    emb.client = SimpleNamespace(embeddings=SimpleNamespace(create=create))
    if tensor:
        emb.set_output_tensor()
    first, second = write_then_reuse(emb, tmp_path / "x.bin")
    assert_same(first, second, emb)

