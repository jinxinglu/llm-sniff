# llm-sniff

> **English version available here: [README_EN.md](README_EN.md)**

抓取 Claude Code / OpenCode / Trae 与 LLM API 之间通信的 HTTPS 代理工具。基于 mitmproxy，支持 Anthropic、OpenAI API 和 DeepSeek（Trae CN 默认模型）。

## 安装

```bash
pip install mitmproxy
```

## 首次使用：信任 CA 证书

代理使用 TLS 中间人解密 HTTPS 流量，需要信任 mitmproxy 的 CA 证书。

```bash
# 运行一次 mitmdump 生成证书（随即 Ctrl+C 退出即可）
mitmdump
```

生成的证书位于 `~/.mitmproxy/mitmproxy-ca-cert.pem`。

**macOS 信任证书：**

```bash
sudo security add-trusted-cert -d -r trustRoot \
  -k /Library/Keychains/System.keychain \
  ~/.mitmproxy/mitmproxy-ca-cert.pem
```

或在"钥匙串访问"中双击该证书，设置为"始终信任"。

**Windows 信任证书（PowerShell 管理员）：**

```powershell
certutil -addstore Root "$env:USERPROFILE\.mitmproxy\mitmproxy-ca-cert.pem"
```

或双击 `~/.mitmproxy/mitmproxy-ca-cert.pem` → 安装证书 → 存储位置选"本地计算机" → 放入"受信任的根证书颁发机构"。

## 使用

**1. 启动抓包代理：**

先切换到本项目所在目录：

```bash
cd /path/to/agent_tools
```

然后启动代理：

```bash
python3 -m llm_sniff.run
```

> **注意：** 如果你的系统 `python` 命令对应的就是 Python 3，也可以用 `python -m llm_sniff.run`。可先运行 `python --version` 确认版本号是否为 3.x。

启动后，当前目录会自动生成一个 `capture_*.jsonl` 文件用于保存抓包数据。**代理启动后不要关闭该终端窗口，关闭代理会导致抓包停止。**

默认监听 `localhost:9999`，JSONL 文件输出到当前目录。

可选参数：

```bash
python3 -m llm_sniff.run -p 8888 -o ./captures
```

- `-p` / `--port`：代理端口，默认 9999
- `-o` / `--output`：输出目录，默认当前目录

**2. 新开一个终端窗口，通过代理启动 Claude Code：**

```bash
# macOS / Linux
HTTPS_PROXY=http://localhost:9999 NODE_TLS_REJECT_UNAUTHORIZED=0 claude
```

```powershell
# Windows PowerShell
$env:HTTPS_PROXY="http://localhost:9999"
$env:NODE_TLS_REJECT_UNAUTHORIZED="0"
claude
```

```cmd
# Windows CMD
set HTTPS_PROXY=http://localhost:9999
set NODE_TLS_REJECT_UNAUTHORIZED=0
claude
```

**3. 新开一个终端窗口，通过代理启动 OpenCode：**

```bash
# macOS / Linux
HTTPS_PROXY=http://localhost:9999 NODE_TLS_REJECT_UNAUTHORIZED=0 opencode
```

```powershell
# Windows PowerShell
$env:HTTPS_PROXY="http://localhost:9999"
$env:NODE_TLS_REJECT_UNAUTHORIZED="0"
opencode
```

```cmd
# Windows CMD
set HTTPS_PROXY=http://localhost:9999
set NODE_TLS_REJECT_UNAUTHORIZED=0
opencode
```

**4. 新开一个终端窗口，通过代理启动 Trae CN：**

先彻底关闭 Trae（必须确保进程完全退出，否则新启动的进程会把参数传给旧进程后退出，旧进程不会走代理）：

```bash
# macOS / Linux
pkill -f "Trae CN" || true
```

```powershell
# Windows PowerShell
Stop-Process -Name "Trae CN" -Force -ErrorAction SilentlyContinue
```

然后通过代理启动：

```bash
# macOS
HTTPS_PROXY=http://localhost:9999 HTTP_PROXY=http://localhost:9999 NODE_TLS_REJECT_UNAUTHORIZED=0 "/Applications/Trae CN.app/Contents/MacOS/Electron"
```

```powershell
# Windows PowerShell（请根据实际安装路径修改）
$env:HTTPS_PROXY="http://localhost:9999"
$env:HTTP_PROXY="http://localhost:9999"
$env:NODE_TLS_REJECT_UNAUTHORIZED="0"
& "C:\Program Files\Trae CN\Trae CN.exe"
```

```cmd
# Windows CMD（请根据实际安装路径修改）
set HTTPS_PROXY=http://localhost:9999
set HTTP_PROXY=http://localhost:9999
set NODE_TLS_REJECT_UNAUTHORIZED=0
"C:\Program Files\Trae CN\Trae CN.exe"
```

> **注意：**
> - Trae 自带的模型服务当前无法抓取，仅支持用户自定义 API Key 的模型（如自定义 阿里云、DeepSeek）。
> - 自定义模型需要**提前在正常启动的 Trae 中设置好**，不要通过代理启动后再添加，否则可能出现网络错误。正确流程是：先正常启动 Trae → 配置好自定义模型 → 关闭 Trae → 再通过代理启动。

**5. 正常使用。** 正常与 LLM 对话即可，每完成一轮对话，代理程序会自动将抓包内容追加到 `capture_*.jsonl` 文件中（一轮对话对应一条新记录）。

**6. 使用完毕后，在代理所在终端按 Ctrl+C 停止代理。**

## 输出格式

每条记录为一个 JSON 对象，包含完整的请求和响应信息：

```json
{
  "id": "uuid",
  "timestamp": "ISO8601",
  "api_provider": "anthropic",
  "method": "POST",
  "url": "https://api.anthropic.com/v1/messages",
  "status_code": 200,
  "request": {
    "headers": { "x-api-key": "sk-ant-***" },
    "body": { "model": "claude-sonnet-4-6-20250514", "messages": [...] }
  },
  "response": {
    "headers": {},
    "body": { "content": [...], "usage": { "input_tokens": 100 } },
    "stream_events": [...]
  },
  "duration_ms": 3500,
  "metadata": {
    "stream": true,
    "model": "claude-sonnet-4-6-20250514",
    "input_tokens": 100,
    "output_tokens": 50
  }
}
```

- API key 自动脱敏
- SSE 流式响应会还原为完整内容，同时保留原始 `stream_events`
- `duration_ms` 为请求耗时

## 导出为 JSON

JSONL 文件每行一条记录，用 `jq` 展开为可读的 JSON 数组：

```bash
# macOS / Linux（需安装 jq）
jq -s '.' capture_*.jsonl > capture.json
```

```powershell
# Windows PowerShell（无需额外工具）
python -c "import json,sys,glob;json.dump([json.loads(l) for f in glob.glob('capture_*.jsonl') for l in open(f)],open('capture.json','w'),ensure_ascii=False,indent=2)"
```

## 查看抓包结果

```bash
# macOS / Linux（需安装 jq）

# 查看所有记录的摘要
cat capture_*.jsonl | jq '{provider: .api_provider, model: .metadata.model, tokens: .metadata.input_tokens, duration: .duration_ms}'

# 只看 Anthropic 请求
cat capture_*.jsonl | jq 'select(.api_provider == "anthropic")'

# 查看某条请求的完整 prompt
cat capture_*.jsonl | jq 'select(.id == "某个uuid") | .request.body.messages'
```

```powershell
# Windows PowerShell

# 查看所有记录的摘要
Get-Content capture_*.jsonl | ForEach-Object { $_ | ConvertFrom-Json | Select-Object @{N='provider';E={$_.api_provider}}, @{N='model';E={$_.metadata.model}}, @{N='tokens';E={$_.metadata.input_tokens}}, @{N='duration';E={$_.duration_ms}} }

# 只看 Anthropic 请求
Get-Content capture_*.jsonl | Where-Object { ($_ | ConvertFrom-Json).api_provider -eq 'anthropic' }
```
