"""Deterministic local model fixtures for native tool integration. No account required."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import secrets
import subprocess
import threading
import time

COMMAND = "python -I -B case.py"


def isolate(home):
    env = {k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR", "PATH", "COMSPEC", "PATHEXT",
           "PROGRAMFILES", "PROCESSOR_ARCHITECTURE", "NUMBER_OF_PROCESSORS") if k in os.environ}
    env.update(HOME=str(home), USERPROFILE=str(home), NO_COLOR="1", DO_NOT_TRACK="1",
               PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1", OPENCODE_DISABLE_AUTOUPDATE="1",
               OPENCODE_DISABLE_MODELS_FETCH="1", CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1",
               DISABLE_AUTOUPDATER="1", HTTP_PROXY="http://127.0.0.1:1", HTTPS_PROXY="http://127.0.0.1:1",
               NO_PROXY="localhost,127.0.0.1")
    for k, sub in dict(TMP="tmp", TEMP="tmp", LOCALAPPDATA="local", APPDATA="roaming",
                       XDG_CONFIG_HOME=".config", XDG_DATA_HOME="xdg-data", XDG_CACHE_HOME="cache",
                       XDG_STATE_HOME="state", HERMES_HOME=".hermes", CLAUDE_CONFIG_DIR=".claude",
                       CODEX_HOME=".codex").items():
        (home / sub).mkdir(exist_ok=True)
        env[k] = str(home / sub)
    return env


def agy_response(req, action, seen):
    parts = [part for msg in req["contents"] for part in msg["parts"]]
    invocation = "<USER_REQUEST>\n/read-codebase " + action + "\n</USER_REQUEST>"
    if not any(invocation in p.get("text", "") and "scripts/host_request.py" in p["text"]
               and "explicitly invoked the (read-codebase) skill" in p["text"] for p in parts):
        raise ValueError("Antigravity expansion")
    if not seen:
        seen.add("expanded")
        args = dict(CommandLine=COMMAND, toolSummary="Synthetic test", WaitMsBeforeAsync=10000)
        part = dict(functionCall=dict(name="run_command", args=args))
    else:
        for p in parts:
            result = p.get("functionResponse", {})
            if result.get("name") == "run_command" and "P83_EXECUTED" in result["response"]["output"]:
                seen.add("returned")
        part = dict(text="done")
    answer = dict(candidates=[dict(content=dict(role="model", parts=[part]), finishReason="STOP")],
                  usageMetadata=dict(promptTokenCount=1, candidatesTokenCount=1, totalTokenCount=2))
    return "text/event-stream", "data: " + json.dumps(answer) + "\n\n"


def claude_response(req, action, seen):
    text = [part.get("text", "") for m in req["messages"] if isinstance(m["content"], list)
            for part in m["content"] if isinstance(part, dict)]
    if not any("scripts/host_request.py" in item and item.strip().endswith("ARGUMENTS: " + action)
               for item in text):
        raise ValueError("skill expansion")
    seen.add("expanded")
    result = "P83_EXECUTED" in str(req["messages"][-1])
    if result:
        seen.add("returned")
    content = ({"type": "text", "text": "done"} if result else
               {"type": "tool_use", "id": "toolu_fixture", "name": "Bash", "input": {"command": COMMAND}})
    response = dict(id="msg_fixture", type="message", role="assistant", model=req["model"], content=[content],
                    stop_reason="end_turn" if result else "tool_use", stop_sequence=None,
                    usage=dict(input_tokens=1, output_tokens=1))
    if not req.get("stream"):
        return "application/json", json.dumps(response)
    delta = (dict(type="text_delta", text="done") if result else
             dict(type="input_json_delta", partial_json=json.dumps(content["input"])))
    block = dict(type="text", text="") if result else dict(content, input={})
    items = [
        dict(type="message_start", message=dict(response, content=[], stop_reason=None)),
        dict(type="content_block_start", index=0, content_block=block),
        dict(type="content_block_delta", index=0, delta=delta),
        dict(type="content_block_stop", index=0),
        dict(type="message_delta", delta=dict(stop_reason=response["stop_reason"], stop_sequence=None),
             usage=dict(output_tokens=1)),
        dict(type="message_stop"),
    ]
    return "text/event-stream", "".join("event: " + x["type"] + "\ndata: " + json.dumps(x) + "\n\n" for x in items)


def chat_response(req, action, seen):
    messages = req["messages"]
    tools = {t["function"]["name"] for t in req.get("tools", [])}
    name = None
    if "terminal" in tools and messages[-1]["role"] == "user":
        content = messages[-1]["content"]
        if "scripts/host_request.py" not in content or not content.strip().endswith("skill invocation: " + action):
            raise ValueError("Hermes expansion")
        seen.add("expanded")
        name, args = "terminal", dict(command=COMMAND)
    elif "skill" in tools and messages[-1]["role"] == "user":
        # OpenCode 2.1.4 serializes a single CLI argument as a quoted string.
        value = messages[-1]["content"]
        if value.startswith('"'):
            value = json.loads(value)
        if value != "/read-codebase " + action:
            raise ValueError("invocation")
        name, args = "skill", {"id": "read-codebase"}
    elif messages[-1]["role"] == "tool":
        content = messages[-1]["content"]
        if "scripts/host_request.py" in content and "shell" in tools:
            seen.add("expanded")
            name, args = "shell", dict(command=COMMAND, description="Run fixed synthetic case")
        elif "P83_EXECUTED" in content:
            seen.add("returned")
    delta = dict(role="assistant", content="done")
    if name:
        call = dict(index=0, id="call_" + name, type="function",
                    function=dict(name=name, arguments=json.dumps(args)))
        delta = dict(role="assistant", tool_calls=[call])

    def frame(part, reason):
        data = dict(id="fixture", object="chat.completion.chunk", created=1, model=req["model"],
                    choices=[dict(index=0, delta=part, finish_reason=reason)])
        return "data: " + json.dumps(data) + "\n\n"

    return "text/event-stream", frame(delta, None) + frame({}, "tool_calls" if name else "stop") + "data: [DONE]\n\n"


def run_client(home, key, cwd, action):
    env = isolate(home)
    import codex_probe
    codex = key == "codex"
    agy = key == "antigravity"
    claude = key == "claude-code"
    seen = set()
    nonce = secrets.token_hex(20)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            path = self.path.split("?")[0]
            if codex:
                authorized = path == "/" + nonce + "/responses"
            elif agy:
                authorized = (path.startswith("/v1beta/models/") and path.endswith(":streamGenerateContent")
                              and self.headers.get("x-goog-api-key") == nonce)
            elif claude:
                authorized = path == "/v1/messages" and self.headers.get("X-Api-Key") == nonce
            else:
                authorized = path == "/v1/chat/completions" and self.headers.get("Authorization") == "Bearer " + nonce
            if not authorized:
                self.send_error(403)
                return
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 1024 * 1024:
                self.send_error(413)
                return
            try:
                request = json.loads(self.rfile.read(size))
                handler = {"codex": codex_probe.response, "antigravity": agy_response,
                           "claude-code": claude_response}.get(key, chat_response)
                kind, body = handler(request, action, seen)
            except (ValueError, KeyError, TypeError, IndexError):
                self.send_error(400)
                return
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.end_headers()
            self.wfile.write(body.encode())

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        url = "http://127.0.0.1:" + str(server.server_port)
        query = "/read-codebase " + action
        if agy:
            settings = home / ".gemini/antigravity-cli/settings.json"
            settings.parent.mkdir(exist_ok=True)
            settings.write_text(json.dumps(dict(modelProvider="gemini", autoUpdate=False,
                                                permissions=dict(allow=["command(" + COMMAND + ")"]))), encoding="utf8")
            env.update(GEMINI_API_KEY=nonce, GOOGLE_GEMINI_BASE_URL=url)
            args = ["agy", "-p", query, "--print-timeout", "40s", "--output-format", "stream-json"]
        elif key == "hermes":
            config = home / ".hermes/config.yaml"
            if not config.exists():
                config.write_text("gateway:\n  unmanaged_idle_exit_seconds: 3\n", encoding="utf8")
            env.update(TERMINAL_CWD=str(cwd), OPENAI_API_KEY=nonce, OPENAI_BASE_URL=url + "/v1")
            args = [os.environ["P83_HERMES_PYTHON"], "-I", "-B", "-m", "hermes_cli.main", "chat", "--oneshot",
                    "-Q", "-t", "terminal", "--provider", "custom", "--base-url", url + "/v1", "-m", "test",
                    "--max-turns", "2", "-q", query]
        elif claude:
            env.update(ANTHROPIC_API_KEY=nonce, ANTHROPIC_BASE_URL=url,
                       CLAUDE_CODE_GIT_BASH_PATH=os.environ.get("CLAUDE_CODE_GIT_BASH_PATH",
                                                               r"C:\Program Files\Git\bin\bash.exe"))
            args = [os.environ.get("P83_CLAUDE", "claude"), "-p", query, "--verbose", "--output-format",
                    "stream-json", "--tools", "Bash", "--allowedTools", "Bash(" + COMMAND + ")", "--max-turns", "2"]
        elif key == "opencode":
            provider = dict(npm="@ai-sdk/openai-compatible", name="fixture",
                            options=dict(baseURL=url + "/v1", apiKey=nonce), models={"test": dict(name="test")})
            config = dict(provider={"fixture": provider}, model="fixture/test")
            (home / ".config/opencode/opencode.json").write_text(json.dumps(config), encoding="utf8")
            args = ["opencode", "run", "--standalone", "--format", "json", "--model", "fixture/test", query]
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            if codex:
                return codex_probe.run(home, cwd, env, "$read-codebase " + action, url + "/" + nonce, seen)
            result = subprocess.run(args, cwd=cwd, env=env, stdin=subprocess.DEVNULL, capture_output=True,
                                    timeout=180 if key == "hermes" else 90)
            if result.returncode or seen != {"expanded", "returned"}:
                raise RuntimeError((key, action, result.returncode, sorted(seen)))
        finally:
            server.shutdown()
            if key == "hermes":
                # Each chat uses a new provider URL. Let its own gateway exit on idle.
                pid = home / ".hermes/gateway.pid"
                for _ in range(75):
                    if not pid.exists():
                        break
                    time.sleep(1)
                else:
                    raise RuntimeError("Hermes test gateway did not exit")
