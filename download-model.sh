#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"
mkdir -p models
model_dir="$PWD/models/VoxCPM2-8bit"
proxy_url="${HTTPS_PROXY:-${https_proxy:-${ALL_PROXY:-${all_proxy:-}}}}"
proxy_args=()
if [[ -n "$proxy_url" ]]; then
  proxy_args+=(--all-proxy="$proxy_url")
fi

aria2c "${proxy_args[@]}" -c -x 8 -s 8 -k 1M --file-allocation=none \
  --retry-wait=5 --max-tries=0 --timeout=60 \
  'https://modelscope.cn/models/mlx-community/VoxCPM2-8bit/resolve/master/model.safetensors' \
  -d "$model_dir" -o model.safetensors

export HF_ENDPOINT="${HF_ENDPOINT:-https://hf-mirror.com}"
uv run --python 3.12 hf download mlx-community/VoxCPM2-8bit \
  config.json tokenizer.json tokenizer_config.json special_tokens_map.json \
  --local-dir "$model_dir" --max-workers 4
