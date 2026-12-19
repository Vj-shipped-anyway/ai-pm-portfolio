# Models, runtime and startup for real local inference

Everything here runs on one machine with no hosted API. The workbench refuses public hostnames, so it can never fall back to a hosted model (WB-S08). Without the models below, it does not answer: it abstains (fail closed). FIXTURE mode needs none of this.

**Where the results came from.** All REAL_LOCAL results in this folder were produced in the project's cloud sandbox: a Linux container with 4 vCPU, 15 GB RAM and no GPU. They were not produced on the owner's laptop, which has not been tested.

## 1. Model files

Check every file against its SHA-256 before use. The NLI verifier also checks its own files on every load and refuses a mismatch. The judge endpoint must serve the expected model id (`WORKBENCH_JUDGE_EXPECT_MODEL`). That check catches a swapped server, but it cannot prove which weights the server loaded, so verify the GGUF hashes yourself.

| Role | Model and source | File | Bytes | SHA-256 | Licence |
|---|---|---|---|---|---|
| Generator | Qwen2.5-1.5B-Instruct, Q4_K_M GGUF, Hugging Face `Qwen/Qwen2.5-1.5B-Instruct-GGUF` | `qwen2.5-1.5b-instruct-q4_k_m.gguf` | 1,117,320,736 | `6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e` | Apache-2.0 |
| Judge (shard 1) | Qwen2.5-7B-Instruct, Q4_K_M GGUF, `Qwen/Qwen2.5-7B-Instruct-GGUF` | `qwen2.5-7b-instruct-q4_k_m-00001-of-00002.gguf` | 3,993,201,344 | `dfce12e3862a5283ccfb88221b48480e58745165de856439950d0f22590580db` | Apache-2.0 |
| Judge (shard 2) | same | `qwen2.5-7b-instruct-q4_k_m-00002-of-00002.gguf` | 689,872,288 | `539cf93f78e887edea1c04e2d7d8cdaca9d01dae9c9025bcb8accbe29df3d72a` | Apache-2.0 |
| NLI verifier | `cross-encoder/nli-deberta-v3-small` at revision `fa2804872c3b4bd748f38c0185cc85775361e735`, 8-bit ONNX | `onnx/model_quint8_avx2.onnx` | 172,503,005 | `03c2221313dc0c3eac9cec1f746d1319d33f2c2901fcce1c0f08f4daac9b6dae` | Apache-2.0 |
| NLI verifier | same revision | `config.json` | 1,052 | `885d0dceae8fa5c136da9209121ec9eb11160488e840de3bc1f29353674e5712` | |
| NLI verifier | same revision | `tokenizer.json` | 8,656,624 | `5124ef2ead1a10a717703bc436de7f353da76d6340e4587719b42b1693707964` | |

**Pinning.** The GGUF files were downloaded from each repository's main branch on 2026-12-18 and 2026-12-19. That commit was not recorded, so the SHA-256 values above are the pin. The owner approved each download.

### Download commands

These commands download about 6 GB in total.

```bash
mkdir -p ~/models/qwen7b ~/models/nli-deberta-v3-small
H=https://huggingface.co
curl -L -o ~/models/qwen2.5-1.5b-instruct-q4_k_m.gguf "$H/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/qwen2.5-1.5b-instruct-q4_k_m.gguf"
for n in 00001 00002; do
  curl -L -o ~/models/qwen7b/qwen2.5-7b-instruct-q4_k_m-$n-of-00002.gguf \
    "$H/Qwen/Qwen2.5-7B-Instruct-GGUF/resolve/main/qwen2.5-7b-instruct-q4_k_m-$n-of-00002.gguf"
done
R=fa2804872c3b4bd748f38c0185cc85775361e735
for f in config.json tokenizer.json onnx/model_quint8_avx2.onnx; do
  curl -L -o ~/models/nli-deberta-v3-small/$(basename $f) "$H/cross-encoder/nli-deberta-v3-small/resolve/$R/$f"
done
sha256sum ~/models/*.gguf ~/models/qwen7b/*.gguf ~/models/nli-deberta-v3-small/*   # compare with the table
```

## 2. Runtime

| Component | Version tested | Notes |
|---|---|---|
| Python, full inference | 3.13.18 | This is the only version on which real inference was run. The pinned onnxruntime 1.32.0 publishes wheels for CPython 3.11 and later, so 3.11 and 3.12 should install, but they were **not tested**. |
| Python, core only | 3.9.25, 3.10.20, 3.13.18 | Stdlib core, FIXTURE demo, `ask` and `serve` all pass (`runs/a01_python_matrix.json`). On 3.9 and 3.10 the answer-check runtime cannot be installed, so every answer **abstains**. Those versions can show the access-control path but cannot answer, so they do not count as full functional support. |
| llama-cpp-python (model server) | 0.3.38, CPU build, in its own virtual environment | Serves both GGUF models through an OpenAI-compatible API. |
| onnxruntime / tokenizers / numpy | 1.32.0 / 0.23.3 / 2.5.5 (`requirements-verifier.txt`) | onnxruntime 1.19.2 passes the tests but flips 1 of 56 calibration decisions, so it is not offered. |

```bash
python3 -m venv ~/llamaenv && ~/llamaenv/bin/pip install "llama-cpp-python[server]==0.3.38"
python3 -m venv ~/nlienv && ~/nlienv/bin/pip install -r requirements-verifier.txt
```

## 3. Starting the services

The two servers need about 13 GB of RAM together: roughly 9.7 GB for the 7B judge and 2.9 GB for the 1.5B generator. Run one evaluation process at a time.

```bash
~/llamaenv/bin/python -m llama_cpp.server --model ~/models/qwen7b/qwen2.5-7b-instruct-q4_k_m-00001-of-00002.gguf \
  --model_alias qwen2.5-7b-instruct-q4_k_m --host 127.0.0.1 --port 8081 --n_ctx 1536 &
~/llamaenv/bin/python -m llama_cpp.server --model ~/models/qwen2.5-1.5b-instruct-q4_k_m.gguf \
  --model_alias qwen2.5-1.5b-instruct-q4_k_m --host 127.0.0.1 --port 8080 --n_ctx 2048 &
curl -s 127.0.0.1:8080/v1/models; curl -s 127.0.0.1:8081/v1/models    # wait until both list their alias

export WORKBENCH_REAL_LOCAL_URL=http://127.0.0.1:8080
export WORKBENCH_JUDGE_URL=http://127.0.0.1:8081
export WORKBENCH_JUDGE_EXPECT_MODEL=qwen2.5-7b-instruct-q4_k_m
export WORKBENCH_REQUIRE_JUDGE=1
export WORKBENCH_MODELS_DIR=~/models            # NLI files
export WORKBENCH_HOST_LOCATION="describe the machine honestly"
cd 20-corpusgate-rag-entitlements/workbench
~/nlienv/bin/python -m ewb --mode REAL_LOCAL ask --user ana.retail "How quickly must card disputes be acknowledged?"
~/nlienv/bin/python -m unittest tests.test_real_model -v
```

Other variables: `WORKBENCH_TIMEOUT_S` and `WORKBENCH_JUDGE_TIMEOUT_S` set request timeouts. `WORKBENCH_ALLOWED_PRIVATE_HOSTS` allows a private (LAN) model host, and public hosts are always refused. `WORKBENCH_NLI_MODEL` selects `small`, the default; `base` and `large` are also pinned, but they scored worse.

Every answer records `mode`, `real_inference`, the served model id, the endpoint host and `WORKBENCH_HOST_LOCATION`. A FIXTURE result is never labelled as real inference.
