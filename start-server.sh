#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"
MODEL_DIR="${VOXCPM_MODEL_DIR:-$PWD/models/VoxCPM2-8bit}"
if [[ ! -f "$MODEL_DIR/config.json" ]]; then
  echo "模型文件未找到：$MODEL_DIR/config.json" >&2
  echo "先运行 ./download-model.sh 下载模型。" >&2
  exit 1
fi

export VOXCPM_MODEL_DIR="$MODEL_DIR"
export HF_HOME="${HF_HOME:-$PWD/.cache/huggingface}"
exec uv run --python 3.12 uvicorn server:app --host 0.0.0.0 --port "${PORT:-6001}"
