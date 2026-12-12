# VoxCPM2_MLX

本项目在 Apple Silicon Mac 上运行 VoxCPM2 8bit MLX 权重，并通过局域网 HTTP API 提供语音合成。项目版本：**v1.01**。

8bit 权重是 MLX 社区转换版，基于 OpenBMB VoxCPM2。模型仓库约 3.23 GB；本项目不把模型权重提交到 GitHub，首次运行时需要单独下载。[模型卡](https://huggingface.co/mlx-community/VoxCPM2-8bit) · [OpenBMB VoxCPM](https://github.com/OpenBMB/VoxCPM)

## 系统要求

- Apple Silicon Mac（M 系列芯片），macOS
- Python 3.12（项目使用 `uv` 管理 Python 和依赖）
- `uv`、`aria2c`
- 模型文件约 3.23 GB；建议预留至少 6 GB 磁盘空间

安装工具（如果本机尚未安装）：

```bash
brew install uv aria2
```

## 安装依赖

```bash
git clone https://github.com/zhangfanxp/VoxCPM2_MLX.git
cd VoxCPM2_MLX
uv sync --python 3.12
```

`uv sync` 会根据 `uv.lock` 安装固定版本的依赖。也提供 `requirements.txt`，可用于已有 Python 虚拟环境：

```bash
uv venv --python 3.12
source .venv/bin/activate
uv pip install -r requirements.txt
```

## 下载模型

推荐执行脚本。它会用 aria2 续传 ModelScope 上的同名权重镜像，再通过 Hugging Face 镜像站补齐 tokenizer 和配置文件：

```bash
./download-model.sh
```

### 使用 Hugging Face 镜像下载

若你希望整个模型都从 Hugging Face 镜像站下载：

```bash
export HF_ENDPOINT=https://hf-mirror.com
uv run --python 3.12 hf download mlx-community/VoxCPM2-8bit \
  --local-dir models/VoxCPM2-8bit
```

### aria2 手动下载权重

如果需要单独下载 3.2 GB 的 `model.safetensors`：

```bash
mkdir -p models/VoxCPM2-8bit
aria2c -c -x 8 -s 8 -k 1M \
  'https://modelscope.cn/models/mlx-community/VoxCPM2-8bit/resolve/master/model.safetensors' \
  -d models/VoxCPM2-8bit -o model.safetensors
```

再补齐配置文件：

```bash
export HF_ENDPOINT=https://hf-mirror.com
uv run --python 3.12 hf download mlx-community/VoxCPM2-8bit \
  config.json tokenizer.json tokenizer_config.json special_tokens_map.json \
  --local-dir models/VoxCPM2-8bit
```

也可以直接把模型仓库地址交给 aria2：

```bash
aria2c -c -x 8 -s 8 -k 1M \
  'https://hf-mirror.com/mlx-community/VoxCPM2-8bit/resolve/main/model.safetensors' \
  -d models/VoxCPM2-8bit -o model.safetensors
```

如果下载中断，重复执行同一条 aria2 命令即可续传。需要代理时，可加 `--all-proxy=http://127.0.0.1:7890`，并替换为本机代理地址。

## 启动 API 服务

```bash
./start-server.sh
```

服务启动时会把模型载入内存，默认绑定 `0.0.0.0:6001`，因此局域网内的其他设备可以访问。可用下面的命令查询 Mac 的 Wi-Fi 局域网 IP：

```bash
ipconfig getifaddr en0
```

默认情况下，服务地址为 `http://<Mac局域网IP>:6001`：

- `GET /health`：健康状态
- `GET /docs`：交互式 API 文档
- `GET /v1/models`：模型信息
- `POST /v1/audio/speech`：语音合成

可通过 `PORT` 环境变量更换端口，例如：

```bash
PORT=6002 ./start-server.sh
```

## 调用示例

在服务所在 Mac 上测试：

```bash
curl -X POST http://127.0.0.1:6001/v1/audio/speech \
  -H 'Content-Type: application/json' \
  -d '{
    "input": "你好，这是 VoxCPM2 局域网语音合成测试。",
    "instruct": "自然、清晰的普通话女声，语气亲切",
    "response_format": "wav"
  }' \
  --output speech.wav
```

局域网内其他程序把 `127.0.0.1` 换成 Mac 的局域网 IP，例如 `http://192.168.31.69:6001/v1/audio/speech`。请求中的 `model` 字段可以省略，服务固定使用本机的 VoxCPM2 8bit 模型。

### 请求字段

| 字段 | 用途 |
| --- | --- |
| `input` | 必填，待合成文本，最多 5000 字符 |
| `instruct` | 可选，音色、口音、语气或情绪描述 |
| `voice` | 可选，兼容 OpenAI TTS 客户端；作为 `instruct` 的备用值 |
| `ref_audio` | 可选，服务 Mac 上可读取的参考音频文件路径 |
| `ref_text` | 可选，参考音频对应文本；需同时提供 `ref_audio` |
| `response_format` | 可选：`wav`、`mp3`、`flac`、`ogg` 或 `opus`；默认 `wav` |
| `inference_timesteps` | 可选，推理步数；默认 `7` |
| `cfg_value` | 可选，引导强度；默认 `2.0`，最小值 `2.0` |
| `seed` | 可选，随机种子 |

除 WAV 外的格式需要安装 ffmpeg：`brew install ffmpeg`。推理请求按顺序执行，以适配单台 Apple Silicon Mac 的 MLX 运行时。

## 常见问题

- **模型文件缺失**：运行 `./download-model.sh`；若网络不通，可使用上方 Hugging Face 镜像或 aria2 命令。
- **端口已占用**：用 `PORT=6002 ./start-server.sh` 启动到其他端口。
- **局域网无法连接**：确认 Mac 与客户端在同一个局域网，并在 macOS 防火墙提示时允许 Python 接收入站连接。
- **连接被拒绝**：确认服务进程仍在运行，且客户端访问的是 Mac 当前的局域网 IP。

该 API 默认不启用身份验证，请仅在可信局域网使用，不要配置公网端口转发。
