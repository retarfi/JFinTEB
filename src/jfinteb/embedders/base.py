from __future__ import annotations

import hashlib
import json
import os
from abc import ABC
from os import PathLike
from pathlib import Path

import numpy as np
import torch
import tqdm
from loguru import logger

# Embedding cache format (version 1): `<cache_path>` holds the raw C-order array (no header, readable with np.memmap),
# and `<cache_path>.meta.json` records format version, shape, on-disk dtype, the requested dtype and a fingerprint of
# (texts, prefix, encode kwargs). The metadata file is written last and doubles as the completion marker.
# Earlier versions wrote np.memmap files for numpy-output embedders but torch.save (zip) files for tensor-output
# embedders, and always read caches back as np.memmap, so reused tensor caches were silently wrong.
CACHE_FORMAT_VERSION = 1
_TORCH_ZIP_MAGIC = b"PK\x03\x04"


class TextEmbedder(ABC):
    """
    The base class of text embedder.
    """

    convert_to_tensor: bool
    convert_to_numpy: bool
    _chunk_size: int = 262144  # 2^18

    def encode(self, text: str | list[str], prefix: str | None = None, **kwargs) -> np.ndarray | torch.Tensor:
        """Convert a text string or a list of texts to embedding.

        Args:
            text (str | list[str]): text string, or a list of texts.
            prefix (str, optional): the prefix to use for encoding. Default to None.
            **kwargs: some more settings that may be necessary for specific models.
        """
        raise NotImplementedError

    def get_output_dim(self) -> int:
        """Get the dimensionality of output embedding

        Returns:
            int: dimensionality of output embedding
        """
        raise NotImplementedError

    def _batch_encode_and_save_on_disk(
        self,
        text_list: list[str],
        save_path: str | PathLike[str],
        prefix: str | None = None,
        batch_size: int = 262144,
        dtype: str = "float32",
        **kwargs,
    ) -> np.memmap | torch.Tensor:
        """
        Encode a list of texts and save the embeddings on disk as a raw array (cache format above).

        Both output modes write the same on-disk format; the data file is written to a temporary file and renamed,
        so `save_path` never holds a partially written array.

        Args:
            text_list (list[str]): list of texts
            save_path (str): path to save the embeddings
            prefix (str, optional): the prefix to use for encoding. Default to None.
            dtype (str, optional): data type. Defaults to "float32".
            batch_size (int): batch size. Defaults to 64.
        """

        num_samples = len(text_list)
        output_dim = self.get_output_dim()
        save_path = Path(save_path)
        disk_dtype = self._numpy_dtype(dtype)
        tmp_path = save_path.with_name(f"{save_path.name}.tmp{os.getpid()}")
        if self.convert_to_numpy:
            embeddings = np.memmap(tmp_path, dtype=disk_dtype, mode="w+", shape=(num_samples, output_dim))
        else:
            embeddings = torch.empty((num_samples, output_dim), dtype=self._torch_dtype_parser(dtype))

        with tqdm.tqdm(total=num_samples, desc="Encoding") as pbar:
            for i in range(0, num_samples, batch_size):
                batch = text_list[i : i + batch_size]
                batch_embeddings: np.ndarray | torch.Tensor = self.encode(batch, prefix=prefix, **kwargs)
                if isinstance(batch_embeddings, np.ndarray) and self.convert_to_tensor:
                    batch_embeddings = torch.from_numpy(batch_embeddings)
                embeddings[i : i + batch_size] = batch_embeddings
                pbar.update(len(batch))

        if self.convert_to_numpy:
            embeddings.flush()
            del embeddings
            os.replace(tmp_path, save_path)
            return np.memmap(save_path, dtype=disk_dtype, mode="r", shape=(num_samples, output_dim))
        else:
            # bfloat16 has no numpy dtype: stored as float32 (exact) and cast back on load
            np.ascontiguousarray(embeddings.to(self._torch_dtype_parser(str(disk_dtype))).numpy()).tofile(tmp_path)
            os.replace(tmp_path, save_path)
            return embeddings

    def batch_encode_with_cache(
        self,
        text_list: list[str],
        prefix: str | None = None,
        cache_path: str | PathLike[str] | None = None,
        overwrite_cache: bool = False,
        dtype: str = "float32",
        **kwargs,
    ) -> np.ndarray | torch.Tensor:
        """
        Encode a list of texts and save the embeddings on disk if cache_path is provided.

        An existing cache is reused only if its metadata matches the texts, prefix, encode kwargs, shape and dtype;
        otherwise it is re-encoded. A cache written by an older version (no metadata file) is read according to its
        actual format (raw array or torch.save) after a size/shape check, and an error is raised if it cannot be
        verified. The returned type follows the current output mode (torch.Tensor if `convert_to_tensor`, else a
        read-only np.memmap), whether the embeddings were just computed or read from the cache.

        Args:
            text_list (list[str]): list of texts
            prefix (str, optional): the prefix to use for encoding. Default to None.
            cache_path (str, optional): path to save the embeddings. Defaults to None.
            overwrite_cache (bool, optional): whether to overwrite the cache. Defaults to False.
            dtype (str, optional): data type. Defaults to "float32".
        """

        logger.warning(f"{kwargs=}")
        if cache_path is None:
            logger.info("Encoding embeddings")
            return self.encode(text_list, prefix=prefix, **kwargs)

        cache_path = Path(cache_path)
        meta_path = self._cache_meta_path(cache_path)
        meta = {
            "format_version": CACHE_FORMAT_VERSION,
            "shape": [len(text_list), self.get_output_dim()],
            "disk_dtype": str(self._numpy_dtype(dtype)),
            "dtype": str(dtype).replace("torch.", ""),
            "fingerprint": self._cache_fingerprint(text_list, prefix, kwargs),
        }

        if cache_path.exists() and not overwrite_cache:
            cached = self._load_cache(cache_path, meta)
            if cached is not None:
                return cached

        logger.info(f"Encoding and saving embeddings to {cache_path}")
        meta_path.unlink(missing_ok=True)
        cache_path.unlink(missing_ok=True)
        embeddings = self._batch_encode_and_save_on_disk(
            text_list, cache_path, prefix=prefix, batch_size=self._chunk_size, dtype=dtype, **kwargs
        )
        tmp_meta = meta_path.with_name(f"{meta_path.name}.tmp{os.getpid()}")
        tmp_meta.write_text(json.dumps(meta, indent=1))
        os.replace(tmp_meta, meta_path)
        return embeddings

    def _load_cache(self, cache_path: Path, meta: dict) -> np.memmap | torch.Tensor | None:
        """Load a cache written by `batch_encode_with_cache`. Returns None if it must be re-encoded."""
        shape = tuple(meta["shape"])
        meta_path = self._cache_meta_path(cache_path)
        if not meta_path.exists():
            return self._load_legacy_cache(cache_path, shape, meta["dtype"])

        stored = json.loads(meta_path.read_text())
        mismatch = [k for k in meta if stored.get(k) != meta[k]]
        if mismatch:
            logger.warning(
                f"Cache {cache_path} does not match the current inputs ({', '.join(mismatch)}); re-encoding"
            )
            return None
        disk_dtype = np.dtype(meta["disk_dtype"])
        expected = int(np.prod(shape)) * disk_dtype.itemsize
        if cache_path.stat().st_size != expected:
            raise ValueError(
                f"Corrupted embedding cache {cache_path}: {cache_path.stat().st_size} bytes, expected {expected}. "
                "Delete it or run with overwrite_cache=True."
            )
        logger.info(f"Loading embeddings from {cache_path}")
        array = np.memmap(cache_path, dtype=disk_dtype, mode="r", shape=shape)
        return self._as_output(array, meta["dtype"])

    def _load_legacy_cache(self, cache_path: Path, shape: tuple[int, int], dtype: str) -> np.memmap | torch.Tensor:
        """Read a cache written before the metadata file existed, or fail loudly."""
        hint = "Delete it or run with overwrite_cache=True to re-encode."
        with open(cache_path, "rb") as f:
            head = f.read(4)
        if head == _TORCH_ZIP_MAGIC:
            loaded = torch.load(cache_path, map_location="cpu", weights_only=True)
            if not isinstance(loaded, torch.Tensor) or tuple(loaded.shape) != shape:
                got = tuple(loaded.shape) if isinstance(loaded, torch.Tensor) else type(loaded).__name__
                raise ValueError(f"Legacy torch.save cache {cache_path} has shape {got}, expected {shape}. {hint}")
            array = loaded
        else:
            disk_dtype = self._numpy_dtype(dtype)
            expected = int(np.prod(shape)) * disk_dtype.itemsize
            if cache_path.stat().st_size != expected:
                raise ValueError(
                    f"Legacy embedding cache {cache_path} has {cache_path.stat().st_size} bytes, expected {expected} "
                    f"for shape {shape} and dtype {disk_dtype}. {hint}"
                )
            array = np.memmap(cache_path, dtype=disk_dtype, mode="r", shape=shape)
            if shape[0] and not np.asarray(array).any(axis=1).all():
                raise ValueError(f"Legacy embedding cache {cache_path} has all-zero rows (incomplete write?). {hint}")
        logger.warning(
            f"Loading legacy embedding cache {cache_path} (no metadata): the texts and prefix it was computed with "
            "cannot be verified. Run with overwrite_cache=True to re-encode."
        )
        return self._as_output(array, dtype)

    def _as_output(self, array: np.ndarray | torch.Tensor, dtype: str) -> np.memmap | torch.Tensor:
        if self.convert_to_tensor:
            tensor = array if isinstance(array, torch.Tensor) else torch.from_numpy(np.array(array))
            return tensor.to(self._torch_dtype_parser(dtype))
        if isinstance(array, torch.Tensor):
            return array.to(self._torch_dtype_parser(str(self._numpy_dtype(dtype)))).numpy()
        return array

    @staticmethod
    def _cache_meta_path(cache_path: str | PathLike[str]) -> Path:
        return Path(f"{cache_path}.meta.json")

    @staticmethod
    def _cache_fingerprint(text_list: list[str], prefix: str | None, kwargs: dict) -> str:
        h = hashlib.sha256()
        h.update(json.dumps({"prefix": prefix, "kwargs": repr(sorted(kwargs.items()))}, ensure_ascii=False).encode())
        for text in text_list:
            h.update(b"\x00" + text.encode("utf-8", "surrogatepass"))
        return h.hexdigest()

    @staticmethod
    def _numpy_dtype(dtype: str | torch.dtype) -> np.dtype:
        """On-disk numpy dtype for a requested dtype (bfloat16, which numpy lacks, is stored as float32)."""
        name = str(dtype).replace("torch.", "")
        try:
            return np.dtype(name)
        except TypeError:
            if name == "bfloat16":
                return np.dtype("float32")
            raise

    @staticmethod
    def _torch_dtype_parser(dtype: str | torch.dtype) -> torch.dtype | str:
        if dtype == "auto":
            return dtype
        elif isinstance(dtype, str):
            dtype = dtype.replace("torch.", "")
            if hasattr(torch, dtype):
                dtype = getattr(torch, dtype)
                if isinstance(dtype, torch.dtype):
                    return dtype
            raise ValueError(f"Invalid torch dtype: {dtype}")
        elif isinstance(dtype, torch.dtype):
            return dtype
        else:
            raise ValueError(f"Expected `dtype` as `str` or `torch.dtype`, but got {type(dtype)}!")

    def _model_kwargs_parser(self, model_kwargs: dict | None) -> dict:
        if not model_kwargs:
            return {}

        if "torch_dtype" in model_kwargs:
            model_kwargs["torch_dtype"] = self._torch_dtype_parser(model_kwargs["torch_dtype"])
        return model_kwargs

    def set_output_tensor(self):
        self.convert_to_numpy = False
        self.convert_to_tensor = True

    def set_output_numpy(self):
        self.convert_to_numpy = True
        self.convert_to_tensor = False
