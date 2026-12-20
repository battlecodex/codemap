"""Offline checks for P8.3 fixture routing and scoped Codex approvals."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import codex_probe
from clients import COMMAND, agy_response, chat_response, claude_response


class ClientChecks(unittest.TestCase):
    def test_approval_scope(self):
        cwd = Path(__file__).resolve().parent
        shell = "X:" + "\\" + "fixture" + "\\" + "pwsh.exe"
        command = f'"{shell}" -NoProfile -Command \'{COMMAND}\''
        params = dict(itemId="call_fixture", kind="command", environmentId="local",
                      cwd=str(cwd), command=command, commandActions=[dict(type="unknown", command=COMMAND)])
        self.assertTrue(codex_probe.expected_command(params, cwd))
        for key, value in [
            ("cwd", str(cwd.parent)), ("itemId", "other"), ("environmentId", "remote"),
            ("command", command + " extra"), ("command", command.replace("pwsh.exe", "other.exe")),
            ("commandActions", []), ("additionalPermissions", {"network": True}),
            ("networkApprovalContext", {"host": "example.invalid"}),
        ]:
            with self.subTest(key=key, value=value):
                self.assertFalse(codex_probe.expected_command({**params, key: value}, cwd))

    def test_wrong_operation_cannot_start_a_case(self):
        helper = "scripts/host_request.py"
        for responder, request in [
            (codex_probe.response, dict(input=[dict(role="user", content=[
                dict(text="$read-codebase update"), dict(text="Codex adapter " + helper)])])),
            (agy_response, dict(contents=[dict(parts=[dict(text=helper)])])),
            (chat_response, dict(messages=[dict(role="user", content="/read-codebase update")],
                                 tools=[dict(function=dict(name="skill"))])),
            (chat_response, dict(messages=[dict(role="user", content=helper + " skill invocation: update")],
                                 tools=[dict(function=dict(name="terminal"))])),
            (claude_response, dict(messages=[dict(content=[dict(text=helper + " ARGUMENTS: update")])])),
        ]:
            with self.subTest(responder=responder.__name__):
                seen = set()
                with self.assertRaises(ValueError):
                    responder(request, "read", seen)
                self.assertFalse(seen)

    def test_codex_requires_matching_tool_result(self):
        request = dict(input=[dict(role="user", content=[dict(text="$read-codebase read"),
                             dict(text="Codex adapter scripts/host_request.py")])],
                       tools=[dict(name="exec_command")])
        seen = set()
        codex_probe.response(request, "read", seen)
        self.assertEqual(seen, {"expanded"})
        request["input"].append(dict(type="function_call_output", call_id="other", output="P83_EXECUTED"))
        codex_probe.response(request, "read", seen)
        self.assertEqual(seen, {"expanded"})
        request["input"][-1]["call_id"] = "call_fixture"
        codex_probe.response(request, "read", seen)
        self.assertEqual(seen, {"expanded", "returned"})


if __name__ == "__main__":
    unittest.main()
