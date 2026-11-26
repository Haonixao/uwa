import json
import os
import subprocess
import sys
import threading
from typing import Any, Dict, List, Optional, Union

import uvicorn
from fastapi import Body, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

# Настройка окружения для корректной работы UTF-8
os.environ["PYTHONIOENCODING"] = "utf-8"

app = FastAPI(
    title="UWA Executor API",
    version="0.1.0",
    description=(
        "OpenAPI-compatible external tool server for UWA (terminal, file, around). "
        "Provides a single POST /execute endpoint accepting a list of sequential tool calls "
        'or a help request ({"help": true}) to retrieve the full request protocol schema (scheme.json).'
    ),
)

origins = ["*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

patched_files: Dict[str, bool] = {}  # path -> True (для защиты от двойного патча)
patched_files_lock = threading.Lock()


def execute_command(cmd: str, timeout: int = 180) -> str:
    """Выполняет команду в терминале кроссплатформенно"""
    print(f"  > Executing Terminal: {cmd}")
    try:
        script_dir = os.path.dirname(os.path.abspath(__file__))
        result = subprocess.run(
            cmd,
            shell=True,
            cwd=script_dir,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
        output = result.stdout if result.stdout else ""
        if result.stderr:
            output += "\nError:\n" + result.stderr
        return output.strip()
    except Exception as e:
        return f"Execution Error: {e!s}"


def execute_file_tool(tool_data: Dict[str, Any]) -> str:
    """Выполняет файловые операции через filetool.py на основе JSON данных"""
    print(
        f"  > Executing File Tool: {tool_data.get('path')} ({tool_data.get('action')})"
    )

    try:
        data = {
            "path": tool_data.get("path"),
            "action": tool_data.get("action"),
            "start": tool_data.get("start"),
            "end": tool_data.get("end"),
            "old_text": tool_data.get("old_text"),
            "new_text": tool_data.get("new_text"),
            "replace_all": tool_data.get("replace_all"),
        }
        data = {k: v for k, v in data.items() if v is not None}

        action = data.get("action")
        path = data.get("path")

        if action == "patch" and data.get("new_text") is None:
            return "Error: action == patch, but new_text is missing."

        script_dir = os.path.dirname(os.path.abspath(__file__))
        filetool_path = os.path.join(script_dir, "filetool.py")

        with patched_files_lock:
            # === Защита от двойного патча (только для start-end режима) ===
            if action == "patch" and data.get("old_text") is None:
                if path in patched_files:
                    return (
                        f"Error: Double patch with strings range detected for {path} without read in between. "
                        "This can lead to incorrect changes. Do read and then patch with strings range again. "
                        "Or use patch with old_text + new_text (no double patch problem in this case)"
                    )
                patched_files[path] = True
            elif action in ["read"]:
                patched_files.pop(path, None)

            process = subprocess.Popen(
                [sys.executable, filetool_path],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
            )
            stdout, stderr = process.communicate(input=json.dumps(data))

        output = stdout.strip()
        if stderr:
            output += "\nError:\n" + stderr

        print(f"    [+] File Tool Output: {output[:50]}...")
        return output

    except Exception as e:
        return f"File Tool Error: {e!s}"


def execute_around_tool(tool_data: Dict[str, Any]) -> str:
    """Выполняет around-поиск через around.py: контекст вокруг needle"""
    p = tool_data.get("path")
    n = tool_data.get("needle")
    print(f"  > Executing Around Tool: {p} (needle: {n})")
    try:
        data = {
            "path": p,
            "needle": n,
            "before": tool_data.get("before"),
            "after": tool_data.get("after"),
            "max_matches": tool_data.get("max_matches"),
            "include": tool_data.get("include"),
            "exclude": tool_data.get("exclude"),
        }
        data = {k: v for k, v in data.items() if v is not None}

        if not data.get("path"):
            return "Error: path is required for around tool."
        if not data.get("needle"):
            return "Error: needle is required for around tool."

        script_dir = os.path.dirname(os.path.abspath(__file__))
        around_path = os.path.join(script_dir, "around.py")

        process = subprocess.Popen(
            [sys.executable, around_path],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        )
        stdout, stderr = process.communicate(input=json.dumps(data))
        output = stdout.strip()
        if stderr:
            output += "\nError:\n" + stderr
        return output
    except Exception as e:
        return f"Around Tool Error: {e!s}"


class ExecuteRequest(BaseModel):
    uwa_msg_id: Optional[str] = Field(
        default=None,
        min_length=1,
        description=(
            "Optional tracking ID. If provided, it is echoed in the response and printed in server logs; "
            "if omitted, the key is omitted from both logs and response. "
            "Uniqueness and ordering are not enforced in API mode."
        ),
    )
    tools: Optional[List[Dict[str, Any]]] = Field(
        default=None,
        min_length=1,
        description=(
            "Non-empty list of UWA tool objects executed strictly sequentially, top to bottom. "
            "Mutually exclusive with 'help'. "
            "Supported 'type' values: 'terminal', 'file' (action 'read' or 'patch'), 'around'. "
            'Call with {"help": true} first to obtain the exact JSON Schema (scheme.json) for each tool.'
        ),
    )
    help: Optional[bool] = Field(
        default=None,
        description=(
            "Set to true to retrieve the full UWA tool request schema (scheme.json). "
            'Exact request body to fetch the schema: {"help": true}. '
            "Mutually exclusive with 'tools'."
        ),
    )


class HelpResponse(BaseModel):
    uwa_msg_id: Optional[str] = Field(
        default=None,
        description="Echoed tracking ID (omitted if not provided in the request).",
    )
    help: str = Field(
        ...,
        description="Full content of scheme.json defining all UWA tool object schemas.",
    )


class ToolsResponse(BaseModel):
    uwa_msg_id: Optional[str] = Field(
        default=None,
        description="Echoed tracking ID (omitted if not provided in the request).",
    )
    tools: List[Dict[str, Any]] = Field(
        ...,
        description=(
            "Tool objects in execution order with 'result' attached. "
            "Long input fields ('command', 'old_text', 'new_text') over 15 chars are truncated in the echo."
        ),
    )


@app.post(
    "/execute",
    response_model=Union[ToolsResponse, HelpResponse],
    response_model_exclude_unset=True,
    summary="Execute UWA tools or retrieve protocol schema",
)
def execute(request: ExecuteRequest = Body(...)):
    """
    Execute a sequential batch of UWA tools (`terminal`, `file`, `around`) or retrieve `scheme.json`.

    ### 1. Retrieve the full tool schema (`help`)
    Before constructing tool objects dynamically, send the exact request body:
    ```json
    {"help": true}
    ```
    This returns `{"help": "<full content of scheme.json>"}` (plus `uwa_msg_id` if provided).

    ### 2. Execute tools (`tools`)
    Send a JSON body with a non-empty `tools` array (and optional `uwa_msg_id` for tracking):
    ```json
    {
      "tools": [
        {"type": "file", "action": "read", "path": "/path/to/file"},
        {"type": "around", "path": "/path/to/dir", "needle": "search_text"},
        {"type": "terminal", "command": "ls -la"}
      ]
    }
    ```

    ### Rules
    - `tools` and `help` are mutually exclusive; provide either `tools` (non-empty array) or `"help": true`.
    - Tools in `tools` execute strictly sequentially, top to bottom.
    - `uwa_msg_id` is optional in API mode; if omitted, it is omitted from logs and the response.
    - Detailed field names, types, defaults, and constraints for every tool are defined in `scheme.json` returned by `{"help": true}`.
    """
    if request.help is not None and request.help is not True:
        raise HTTPException(
            status_code=400,
            detail="'help' must be true when provided. Exact body for schema: {\"help\": true}",
        )

    if request.help is True and request.tools is not None:
        raise HTTPException(
            status_code=400,
            detail="'tools' and 'help' are mutually exclusive.",
        )

    if request.help is not True and request.tools is None:
        raise HTTPException(
            status_code=400,
            detail="Either 'tools' (non-empty list) or 'help': true must be provided.",
        )

    if request.uwa_msg_id is not None:
        print(f"\n[!] New API request received (ID: {request.uwa_msg_id})")
    else:
        print("\n[!] New API request received")

    if request.help is True:
        script_dir = os.path.dirname(os.path.abspath(__file__))
        scheme_path = os.path.join(script_dir, "scheme.json")
        try:
            with open(scheme_path, "r", encoding="utf-8") as f:
                scheme_content = f.read()
        except Exception as e:
            raise HTTPException(
                status_code=500,
                detail=f"Error reading scheme.json: {e}",
            )

        print("  > Help requested: returning scheme.json")
        if request.uwa_msg_id is not None:
            return HelpResponse(uwa_msg_id=request.uwa_msg_id, help=scheme_content)
        return HelpResponse(help=scheme_content)

    tools = request.tools or []
    print(f"  > Processing {len(tools)} tool(s)...")
    results: List[Dict[str, Any]] = []

    for tool in tools:
        tool_type = tool.get("type")
        result_item = tool.copy()

        if tool_type == "terminal":
            command = tool.get("command")
            if command:
                timeout = tool.get("timeout", 180)
                try:
                    timeout = int(timeout)
                except (TypeError, ValueError):
                    timeout = 180
                res = execute_command(command, timeout)
                result_item["result"] = res
                for field in ["command"]:
                    if (
                        field in result_item
                        and isinstance(result_item[field], str)
                        and len(result_item[field]) > 15
                    ):
                        result_item[field] = result_item[field][:15] + "..."
            else:
                result_item["result"] = "Error: Missing command for terminal tool."

        elif tool_type == "file":
            res = execute_file_tool(tool)
            result_item["result"] = res
            for field in ["new_text", "old_text"]:
                if (
                    field in result_item
                    and isinstance(result_item[field], str)
                    and len(result_item[field]) > 15
                ):
                    result_item[field] = result_item[field][:15] + "..."

        elif tool_type == "around":
            res = execute_around_tool(tool)
            result_item["result"] = res

        else:
            result_item["result"] = f"Error: Unknown tool type '{tool_type}'."

        results.append(result_item)

    if request.uwa_msg_id is not None:
        return ToolsResponse(uwa_msg_id=request.uwa_msg_id, tools=results)
    return ToolsResponse(tools=results)


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8001)
