"""Meaning-level answer check (work item WI-INJ-3).

A small natural-language-inference model (8-bit ONNX DeBERTa-v3; pinned candidates in MODELS) judges
whether each sentence of the model's answer is ENTAILED by the full sentences it cites. It never sees documents
the user cannot read (it runs after authorization, on cited evidence only) and it never decides permissions:
it can only reject an answer, never admit one that the deterministic checks rejected.

Fail closed: if the verifier is required and cannot load, the workbench abstains (status
`abstained_verifier_unavailable`); it never falls back to the lexical checks silently.
"""
from __future__ import annotations

import hashlib
import os
import re
from pathlib import Path

MODELS_ROOT = os.environ.get("WORKBENCH_MODELS_DIR", "/home/user/models")
# Pinned candidates (revision, file, sha256). Labels are read from each model's config.json id2label.
MODELS = {
    "small": {"dir": "nli-deberta-v3-small", "file": "model_quint8_avx2.onnx",
              "sha256": "03c2221313dc0c3eac9cec1f746d1319d33f2c2901fcce1c0f08f4daac9b6dae",
              "aux_sha256": {"config.json": "885d0dceae8fa5c136da9209121ec9eb11160488e840de3bc1f29353674e5712", "tokenizer.json": "5124ef2ead1a10a717703bc436de7f353da76d6340e4587719b42b1693707964"},
              "name": "cross-encoder/nli-deberta-v3-small@fa28048 onnx/model_quint8_avx2.onnx", "license": "Apache-2.0"},
    "base": {"dir": "nli-deberta-v3-base", "file": "model_quint8_avx2.onnx",
             "sha256": "36784d97274ef019db9f54fd16812f9a460e787703658b0f3b2200999692680b",
             "name": "cross-encoder/nli-deberta-v3-base@6c749ce onnx/model_quint8_avx2.onnx", "license": "Apache-2.0"},
    "large": {"dir": "nli-deberta-v3-large-wanli", "file": "model_quantized.onnx",
              "sha256": "2eb57451c9d94a868c3468182177ce75f20ca80cfa41f851af1d7e7e4dc57228",
              "name": "MoritzLaurer/DeBERTa-v3-large-mnli-fever-anli-ling-wanli@b3546ea onnx/model_quantized.onnx",
              "license": "MIT"},
}
DEFAULT_MODEL = os.environ.get("WORKBENCH_NLI_MODEL", "small")


MAX_TOKENS = 512


_SESSIONS: dict = {}      # one ONNX session per verified model directory per process (memory: ~0.5 GB each)


class VerifierUnavailable(RuntimeError):
    pass


class InputTooLong(ValueError):
    pass


def split_sentences(text: str) -> list:
    parts = [s.strip() for s in re.split(r"(?<=[.!?;])\s+", text.strip()) if s.strip()]
    return parts or [text.strip()]


class NLIVerifier:
    kind = "nli-onnx"

    def __init__(self, model: str | None = None, model_dir: str | None = None, check_hash: bool = True):
        self.model = model or DEFAULT_MODEL
        self.spec = MODELS[self.model]
        self.model_dir = Path(model_dir or Path(MODELS_ROOT) / self.spec["dir"])
        self.labels = None
        self._session = self._tok = self._np = None
        self.check_hash = check_hash
        self.load_error = None

    def describe(self) -> dict:
        return {"kind": self.kind, "model": self.spec["name"], "sha256": self.spec["sha256"], "dir": str(self.model_dir),
                "loaded": self._session is not None, "load_error": self.load_error}

    def _load(self):
        if self._session is not None:
            return
        try:
            import numpy as np
            import onnxruntime as ort
            from tokenizers import Tokenizer
        except ImportError as e:                       # optional dependency; see requirements-verifier.txt
            self.load_error = f"runtime_missing:{e.name}"
            raise VerifierUnavailable(self.load_error) from e
        path = self.model_dir / self.spec["file"]
        if not path.is_file():
            self.load_error = "model_file_missing"
            raise VerifierUnavailable(self.load_error)
        if self.check_hash:
            # Every file that shapes the verdict is pinned: the weights, and the label map and tokenizer
            # (a swapped id2label in config.json would turn "contradiction" into "entailment").
            expected = {self.spec["file"]: self.spec["sha256"], **self.spec.get("aux_sha256", {})}
            for name, want in expected.items():
                fp = self.model_dir / name
                if not fp.is_file():
                    self.load_error = f"file_missing:{name}"
                    raise VerifierUnavailable(self.load_error)
                h = hashlib.sha256()
                with open(fp, "rb") as f:
                    for chunk in iter(lambda: f.read(1 << 20), b""):
                        h.update(chunk)
                if h.hexdigest() != want:
                    self.load_error = "model_hash_mismatch" if name == self.spec["file"] else f"hash_mismatch:{name}"
                    raise VerifierUnavailable(self.load_error)
        import json
        try:
            id2label = json.loads((self.model_dir / "config.json").read_text())["id2label"]
            self.labels = {int(k): v.lower() for k, v in id2label.items()}
            if sorted(self.labels.values()) != ["contradiction", "entailment", "neutral"]:
                raise ValueError("unexpected labels")
            tok = Tokenizer.from_file(str(self.model_dir / "tokenizer.json"))
            opts = ort.SessionOptions()
            opts.intra_op_num_threads = 4
            key = (str(path.resolve()), self.spec["sha256"])
            session = _SESSIONS.get(key)
            if session is None:
                session = _SESSIONS[key] = ort.InferenceSession(str(path), sess_options=opts,
                                                                 providers=["CPUExecutionProvider"])
        except Exception as e:                      # any load failure is "unavailable", never an exception
            self.load_error = f"load_failed:{type(e).__name__}"
            raise VerifierUnavailable(self.load_error) from e
        self._session, self._tok, self._np = session, tok, np

    def scores(self, premise: str, hypothesis: str) -> dict:
        self._load()
        np = self._np
        enc = self._tok.encode(premise, hypothesis)
        if len(enc.ids) > MAX_TOKENS:
            # No truncation: a clause cut off would never be checked (round-7 F7-03). Too long = not verified.
            raise InputTooLong(len(enc.ids))
        feed = {"input_ids": np.array([enc.ids], dtype=np.int64),
                "attention_mask": np.array([enc.attention_mask], dtype=np.int64)}
        logits = self._session.run(None, feed)[0][0].astype("float64")
        p = np.exp(logits - logits.max())
        p /= p.sum()
        return {self.labels[i]: float(round(p[i], 4)) for i in range(len(p))}


def entailment_problems(verifier, answer: str, premises, min_entail: float, max_contra: float) -> tuple:
    """Each answer sentence must be entailed by ONE cited full sentence, and contradicted by none of them
    (round-7 F7-02: judged against all cited sentences joined, facts from two sentences could be stitched).
    Returns (problems, per-sentence scores)."""
    if isinstance(premises, str):
        premises = [premises]
    probs, detail = [], []
    for i, sent in enumerate(split_sentences(answer)):
        try:
            scored = [verifier.scores(p, sent) for p in premises]
        except InputTooLong as e:
            probs.append(f"answer_too_long_to_verify:s{i}")
            detail.append({"sentence": i, "tokens": e.args[0]})
            continue
        best = max(scored, key=lambda s: s["entailment"])
        worst = max(s["contradiction"] for s in scored)
        detail.append({"sentence": i, "best_entailment": best["entailment"], "max_contradiction": worst})
        if worst > max_contra:
            probs.append(f"answer_contradicts_cited_text:s{i}")
        elif best["entailment"] < min_entail:
            probs.append(f"answer_not_entailed_by_single_cited_sentence:s{i}")
    return probs, detail
