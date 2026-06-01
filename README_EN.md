# llm-sniff

An HTTPS proxy tool that captures communication between Claude Code / OpenCode / Trae and LLM APIs. Built on mitmproxy, supporting Anthropic, OpenAI API, and DeepSeek (Trae CN default model).

## Installation

```bash
pip install mitmproxy
```

## First Use: Trust the CA Certificate

The proxy uses a TLS man-in-the-middle approach to decrypt HTTPS traffic, which requires trusting mitmproxy's CA certificate.

```bash
# Run mitmdump once to generate the certificate (then Ctrl+C to exit)
mitmdump
```

The generated certificate is located at `~/.mitmproxy/mitmproxy-ca-cert.pem`.

**Trust the certificate on macOS:**

```bash
sudo security add-trusted-cert -d -r trustRoot \
  -k /Library/Keychains/System.keychain \
  ~/.mitmproxy/mitmproxy-ca-cert.pem
```

Or open "Keychain Access", double-click the certificate, and set it to "Always Trust".

**Trust the certificate on Windows (PowerShell as Administrator):**

```powershell
certutil -addstore Root "$env:USERPROFILE\.mitmproxy\mitmproxy-ca-cert.pem"
```

Or double-click `~/.mitmproxy/mitmproxy-ca-cert.pem` → Install Certificate → Select "Local Machine" for store location → Place in "Trusted Root Certification Authorities".

## Usage

**1. Start the capture proxy:**

First, navigate to the project directory:

```bash
cd /path/to/agent_tools
```

Then start the proxy:

```bash
python3 -m llm_sniff.run
```

> **Note:** If your system's `python` command already points to Python 3, you can use `python -m llm_sniff.run` instead. Run `python --version` first to confirm the version is 3.x.

Once started, a `capture_*.jsonl` file will be automatically created in the current directory to store captured data. **Do not close the terminal window running the proxy — closing it will stop the capture.**

By default, it listens on `localhost:9999` and outputs JSONL files to the current directory.

Optional arguments:

```bash
python3 -m llm_sniff.run -p 8888 -o ./captures
```

- `-p` / `--port`: Proxy port, default 9999
- `-o` / `--output`: Output directory, default current directory

**2. Open a new terminal window and launch Claude Code through the proxy:**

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

**3. Open a new terminal window and launch OpenCode through the proxy:**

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

**4. Open a new terminal window and launch Trae CN through the proxy:**

First, completely kill any running Trae instance (the process must be fully exited — otherwise the new process will pass its arguments to the old one and exit, and the old process won't use the proxy):

```bash
# macOS / Linux
pkill -f "Trae CN" || true
```

```powershell
# Windows PowerShell
Stop-Process -Name "Trae CN" -Force -ErrorAction SilentlyContinue
```

Then launch it through the proxy:

```bash
# macOS
HTTPS_PROXY=http://localhost:9999 HTTP_PROXY=http://localhost:9999 NODE_TLS_REJECT_UNAUTHORIZED=0 "/Applications/Trae CN.app/Contents/MacOS/Electron"
```

```powershell
# Windows PowerShell (adjust the path to your actual Trae CN installation)
$env:HTTPS_PROXY="http://localhost:9999"
$env:HTTP_PROXY="http://localhost:9999"
$env:NODE_TLS_REJECT_UNAUTHORIZED="0"
& "C:\Program Files\Trae CN\Trae CN.exe"
```

```cmd
# Windows CMD (adjust the path to your actual Trae CN installation)
set HTTPS_PROXY=http://localhost:9999
set HTTP_PROXY=http://localhost:9999
set NODE_TLS_REJECT_UNAUTHORIZED=0
"C:\Program Files\Trae CN\Trae CN.exe"
```

> **Notes:**
> - Trae's built-in model service cannot be captured currently. Only custom API key models (e.g., custom DeepSeek, Alibaba Cloud) are supported.
> - Custom models must be **configured in a normally launched Trae beforehand**. Do not add custom models after launching through the proxy, as this may cause network errors. Correct workflow: launch Trae normally → configure custom model → close Trae → relaunch through the proxy.

**5. Use normally.** Chat with the LLM as usual. Each conversation turn is automatically appended as a new record to the `capture_*.jsonl` file in real time.

**6. When done, press Ctrl+C in the proxy terminal to stop the proxy.**

## Output Format

Each record is a JSON object containing complete request and response information:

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

- API keys are automatically masked
- SSE streaming responses are reconstructed into full content, with original `stream_events` preserved
- `duration_ms` is the request duration

## Export to JSON

JSONL files contain one record per line. Use `jq` to expand into a readable JSON array:

```bash
# macOS / Linux (requires jq)
jq -s '.' capture_*.jsonl > capture.json
```

```powershell
# Windows PowerShell (no additional tools needed)
python -c "import json,sys,glob;json.dump([json.loads(l) for f in glob.glob('capture_*.jsonl') for l in open(f)],open('capture.json','w'),ensure_ascii=False,indent=2)"
```

## Viewing Capture Results

```bash
# macOS / Linux (requires jq)

# View a summary of all records
cat capture_*.jsonl | jq '{provider: .api_provider, model: .metadata.model, tokens: .metadata.input_tokens, duration: .duration_ms}'

# Filter Anthropic requests only
cat capture_*.jsonl | jq 'select(.api_provider == "anthropic")'

# View the full prompt of a specific request
cat capture_*.jsonl | jq 'select(.id == "some-uuid") | .request.body.messages'
```

```powershell
# Windows PowerShell

# View a summary of all records
Get-Content capture_*.jsonl | ForEach-Object { $_ | ConvertFrom-Json | Select-Object @{N='provider';E={$_.api_provider}}, @{N='model';E={$_.metadata.model}}, @{N='tokens';E={$_.metadata.input_tokens}}, @{N='duration';E={$_.duration_ms}} }

# Filter Anthropic requests only
Get-Content capture_*.jsonl | Where-Object { ($_ | ConvertFrom-Json).api_provider -eq 'anthropic' }
```
