"""Exercise the Codex App Server via stdio with a loopback Responses fixture."""
import json
from pathlib import Path
import re
import subprocess
import threading
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from clients import COMMAND


def response(request, action, seen):
    inputs = request["input"]
    texts = [part.get("text", "") for msg in inputs if msg.get("role") == "user"
             for part in msg.get("content", [])]
    if "$read-codebase " + action not in texts or not any(
            "scripts/host_request.py" in t and "Codex adapter" in t for t in texts):
        raise ValueError("Codex expansion")
    if not seen and any(t.get("name") == "exec_command" for t in request["tools"]):
        seen.add("expanded")
        item = dict(type="function_call", name="exec_command", call_id="call_fixture", id="fc_fixture",
                    arguments=json.dumps(dict(cmd=COMMAND, login=False, yield_time_ms=30000)))
    else:
        outputs = [m["output"] for m in inputs if m.get("type") == "function_call_output"
                   and m.get("call_id") == "call_fixture"]
        if len(outputs) == 1 and "P83_EXECUTED" in outputs[0]:
            seen.add("returned")
        item = dict(id="msg_local", type="message", role="assistant",
                    content=[dict(type="output_text", text="end of fixture")])
    events = [dict(type="response.created", response=dict(id="resp_local")),
              dict(type="response.output_item.done", item=item),
              dict(type="response.completed", response=dict(id="resp_local", output=[item]))]
    return "text/event-stream", "".join(
        "event: " + e["type"] + "\ndata: " + json.dumps(e) + "\n\n" for e in events)


def expected_command(params, cwd):
    # Windows App Server wraps the fixture in a non-login PowerShell command.
    pattern = r'''"[A-Za-z]:\\[^"\r\n]+\\(?:pwsh|powershell)\.exe" -NoProfile -Command ''' + "'" + re.escape(COMMAND) + "'"
    return (params.get("itemId") == "call_fixture" and params.get("kind") == "command"
            and params.get("environmentId") == "local" and Path(params["cwd"]) == cwd
            and not params.get("additionalPermissions") and not params.get("networkApprovalContext")
            and params.get("commandActions") == [dict(type="unknown", command=COMMAND)]
            and re.fullmatch(pattern, params["command"], re.IGNORECASE) is not None)


def run(home, cwd, env, prompt, url, seen):
    (home / ".git").mkdir(exist_ok=True)  # Synthetic project marker only.
    config = ('model_provider="localfixture"\nmodel="gpt-5.4"\n[model_providers.localfixture]\n'
              'name="localfixture"\nbase_url="' + url + '"\nwire_api="responses"\n'
              'request_max_retries=0\nstream_max_retries=0\n[projects.' + json.dumps(str(home)) +
              ']\ntrust_level="trusted"\n')
    (home / ".codex/config.toml").write_text(config, encoding="utf8")
    with subprocess.Popen(["codex", "app-server"], cwd=cwd, env=env, text=True, encoding="utf8",
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as proc:
        timer = threading.Timer(70, proc.kill)
        timer.start()
        approved = False

        def send(**msg):
            proc.stdin.write(json.dumps(msg) + "\n")
            proc.stdin.flush()

        try:
            send(id=1, method="initialize", params={"clientInfo": {"name": "p83", "version": "1"}})
            for line in proc.stdout:
                msg = json.loads(line)
                method = msg.get("method")
                params = msg.get("params", {})
                if "error" in msg:
                    raise RuntimeError("Codex protocol error")
                if method and "id" in msg:
                    if (method != "item/commandExecution/requestApproval" or approved
                            or seen != {"expanded"} or not expected_command(params, cwd)):
                        raise RuntimeError("Unexpected approval request")
                    approved = True
                    send(id=msg["id"], result={"decision": "accept"})
                elif msg.get("id") == 1:
                    send(method="initialized")
                    send(id=2, method="thread/start", params=dict(cwd=str(cwd), sandbox="workspace-write",
                                                                approvalPolicy="on-request", ephemeral=True))
                elif msg.get("id") == 2:
                    send(id=3, method="turn/start", params=dict(threadId=msg["result"]["thread"]["id"],
                                                             input=[dict(type="text", text=prompt)]))
                elif method == "turn/completed":
                    if params["turn"]["status"] == "completed" and seen == {"expanded", "returned"}:
                        return
                    break
            raise RuntimeError(("Codex turn failed", sorted(seen)))
        finally:
            timer.cancel()
            proc.terminate()


if __name__ == "__main__":
    from tempfile import TemporaryDirectory
    from clients import run_client
    from matrix import ROOT, scenario

    with TemporaryDirectory(dir=ROOT, prefix="P83-codex-") as tmp:
        scenario(Path(tmp), ["codex"], run_client)
