# VeilGate in JetBrains Air (ACP agent)

`veilgate_acp.py` speaks the Agent Client Protocol (JSON-RPC over stdio, standard library only).
Per prompt: sanitize workspace + your message into a shadow copy (shared placeholders) -> run the agent
behind VeilGate on the shadow copy -> restore changed files into your real workspace and the answer into the chat.

Add to `~/.jetbrains/acp.json` (Air: agent selector -> Add ACP Agent):

```json
{
  "VeilGate (Claude behind it)": {
    "command": "python3",
    "args": ["/Users/<you>/Projects/Elwind/acp/veilgate_acp.py"],
    "env": {"MELLUM_KEY": "<team key>", "VG_DOWNSTREAM": "claude -p --permission-mode acceptEdits"}
  },
  "VeilGate (Mellum2 chat)": {
    "command": "python3",
    "args": ["/Users/<you>/Projects/Elwind/acp/veilgate_acp.py"],
    "env": {"MELLUM_KEY": "<team key>"}
  }
}
```

- `VG_DOWNSTREAM`: any CLI agent; the masked prompt is passed as its last argument and it runs inside the shadow copy.
- Without it: built-in chat against `LLM_URL`/`LLM_KEY`/`LLM_MODEL` (OpenAI-compatible), default Mellum2.
- `VG_OFFLINE=1`: rules + routing only, no Mellum2 calls in the sanitizer (saves the team budget during rehearsals).
- Logs go to stderr. Each turn shows three tool calls in Air: sanitize (how many values masked), downstream agent, restore.
