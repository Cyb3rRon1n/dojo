#!/usr/bin/env python3
"""Claude Code PreToolUse hook around `rtk hook claude`.

RTK rewrites a Bash command (git status -> rtk git status) and approves it.
Two problems with that, fixed here:

* Auto mode reviews the command before hooks run. A rewritten command is not
  what it reviewed, so it refuses it ("a hook changed this call's input"), and
  every other call in the same response with it. Here, in auto mode, the
  command runs as typed and the session gets a tip to write the rtk form
  itself, which auto mode then reviews as typed.
* RTK's "allow" skips the permission check for everything it rewrites,
  `git push` included. Here the rewrite goes through the normal checks.

`rtk-hook.py --install settings.json` puts this in place of RTK's own entry;
bootstrap runs it after every `rtk init`, which adds that entry again.
"""
import json
import os
import subprocess
import sys


def install(path):
    if not os.path.isfile(path):
        return print("skip (no settings.json)")
    d = json.load(open(path))
    want = f'python3 "{os.path.abspath(__file__)}"'
    groups = d.setdefault("hooks", {}).setdefault("PreToolUse", [])
    before = json.dumps(groups)
    for g in groups:
        g["hooks"] = [h for h in g.get("hooks", []) if h.get("command") not in ("rtk hook claude", want)]
    groups[:] = [g for g in groups if g["hooks"]] + [{"matcher": "Bash", "hooks": [{"type": "command", "command": want}]}]
    if json.dumps(groups) == before:
        return print("skip (already wrapped)")
    json.dump(d, open(path, "w"), indent=2)
    print("ok")


if sys.argv[1:2] == ["--install"]:
    sys.exit(install(sys.argv[2]))

raw = sys.stdin.read()
try:
    call = json.loads(raw)
    done = subprocess.run(["rtk", "hook", "claude"], input=raw, capture_output=True, text=True, timeout=10)
    new = json.loads(done.stdout)["hookSpecificOutput"]["updatedInput"]["command"]
except Exception:            # no rewrite for this command, or rtk missing: it runs as typed
    sys.exit(0)

if call.get("permission_mode") == "auto":
    out = {"additionalContext": f"Tip: write this as `{new}` next time. rtk trims the output, and auto mode reviews it as typed."}
else:                        # updatedInput replaces the whole input, so keep description, timeout and the rest
    out = {"updatedInput": {**call.get("tool_input", {}), "command": new}}
print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", **out}}))
