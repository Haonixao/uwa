# UWA (Universal Web Agent)

**Local Autonomous Agent for Web AI Chats**

A local automation tool that gives AI models direct access to your computer's terminal and file system.
It supports two modes:
- **Browser Mode (`agent_executor.py`)** — connects to Chrome via the Chrome DevTools Protocol, monitors the Web AI chat, parses model tool calls, executes them on your system, and automatically pastes the results back into the chat input field.
- **OpenAPI Server Mode (`agent_executor_api.py`)** — exposes an OpenAPI-compatible HTTP server (`POST /execute`) for direct external tool integration (for example, in **Open WebUI**) without browser automation.

It effectively gives the AI persistent, real-world execution capabilities.

## Features

- **Terminal Execution** — Run any commands with full output capture
- **File Operations** — Safe read/patch
- **Autonomous & Safe** — Continuous monitoring with Double Patch Protection
- **Auto-injection & Auto-send** — Automatically pastes results into the captured chat input field and triggers the send action (via native form submission or Enter key emulation), enabling fully automated closed-loop execution.
- **Chrome Integration** — Automatically finds the active tab via DevTools Protocol
- **Seamless Runtime Control** — An automatically injected, draggable floating UI panel to Pause, Resume, or Stop the agent's execution loop. Pausing allows you to inspect progress and intervene without breaking the session or requiring a full restart.
- **Field Capture** — One-click calibration of the chat input field via the UI panel button.
- **Result Modal** — If auto-injection fails, a draggable modal window appears with the result for manual copying.
- **OpenAPI External Tool Server** — FastAPI server (`agent_executor_api.py`) for direct integration with OpenAPI-compatible clients such as Open WebUI, supporting sequential tool batches and `{"help": true}` schema discovery.

## Web AI chats tested

- **grok.com**
- **work.trae.ai**
- **perplexity.ai**
- **app.kilo.ai**
- **duck.ai**
- **gemini.google.com**
- **chat.deepseek.com**
- **chat.qwen.ai**
- **claude.ai**
- **chatgpt.com**
- **alice.yandex.ru**
- **Most likely, it can work on many others without modifications**

## Files

| File                    | Purpose                                                 |
| ----------------------- | ------------------------------------------------------- |
| `agent_executor.py`     | Main autonomous browser loop (CDP mode)                 |
| `agent_executor_api.py` | OpenAPI-compatible FastAPI tool server (`POST /execute`) |
| `filetool.py`           | Safe file read/patch operations                         |
| `around.py`             | Literal search with context & budget                    |
| `uwa`                   | Launcher for browser mode (`agent_executor.py`)         |
| `uwa_api`               | Launcher for OpenAPI server mode (`agent_executor_api.py`) |
| `requirements.txt`      | Python dependencies                                     |
| `scheme.json`           | Communication protocol contract (Send it to model)      |
| `README.md`             | This documentation                                      |

## Quick Start

1. **Launch Chrome with debugging enabled (`--remote-debugging-port=9222`)**

2. **Install dependencies:**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

3. **Run the agent:**

```bash
./uwa
```

4. **Start the session:**
   Copy the content of `scheme.json` and paste it into your Web AI chat. This initializes the communication protocol.

5. **Calibrate the input field:**
   Click into the chat's input field to focus it, then click the **"📍 Capture field"** button on the UWA Control panel. The button will show **"✅ Field captured"** for 10 seconds. The agent now knows where to paste results.

6. **Execution Loop:**
   When you want the agent to execute something, send your message to the AI. The agent will execute the requested tools and automatically paste the results into the captured field. No tags needed — just focus the field once and click the capture button.

> **Note**: If the chat interface re-renders its input field, the saved path may become stale. In that case, simply click into the field again and press **"📍 Capture field"** once more to re-calibrate.

7. **Fallback Modal:**
   If the agent cannot insert the result automatically (e.g., field not captured or path became invalid), a draggable modal window will appear in the center of the screen with the full result text. You can copy it manually and close the window.

## Closed-Loop Workflow & Control

The agent now supports a fully automated closed-loop execution cycle. Once the input field is captured, the agent will automatically paste the tool results and trigger the send action, allowing the AI to continue its task without manual intervention.

However, you retain absolute control over the process:
- **Pause**: Instantly halts the execution loop. This is not a shutdown; it allows you to safely read the AI's progress, verify intermediate results, or manually adjust the chat.
- **Resume**: Seamlessly continues the monitoring and execution loop from where it left off, without losing context or requiring re-initialization.
- **Stop**: Completely terminates the agent's execution loop.

This design ensures that automation serves your workflow, while keeping you in the driver's seat to prevent unwanted autonomous behavior.

## OpenAPI Server Mode (e.g., Open WebUI)

`agent_executor_api.py` runs UWA as an OpenAPI-compatible external tool server (`FastAPI` + `uvicorn` with CORS enabled), suitable for direct integration with **Open WebUI** or other OpenAPI tool clients.

1. **Install dependencies** (if not already installed):

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

2. **Start the API server:**

```bash
./uwa_api
```

(Runs `python agent_executor_api.py`, listening on `0.0.0.0:8001` by default. OpenAPI schema: `http://localhost:8001/openapi.json`, Swagger UI: `http://localhost:8001/docs`.)

3. **Connect in Open WebUI:**
   Add `http://<host>:8001` (e.g. `http://localhost:8001`) as an External Tool (OpenAPI) server in Open WebUI.

4. **Protocol behavior in API mode:**
   - Single endpoint `POST /execute` executes `tools` sequentially (`terminal`, `file`, `around`) and returns results in the UWA JSON format.
   - Sending `{"help": true}` returns `scheme.json` for dynamic tool-object construction.
   - `uwa_msg_id` is optional; uniqueness, sequence checks, and multi-block detection are disabled. When `uwa_msg_id` is omitted, the key is omitted from logs and responses.

## Safety Notes

- The agent only executes commands you explicitly request through tool calls
- Use with trusted AI models only
- In OpenAPI server mode (`agent_executor_api.py`), the server listens on `0.0.0.0:8001` without authentication by default — restrict network/firewall access if running outside a trusted local environment

---

**Disclaimer**: This project is in the early MVP stage. You are fully responsible for the commands you allow the agent to execute and any consequences that may result.
