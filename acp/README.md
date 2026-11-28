# Elwind in JetBrains Air (ACP agent)

`elwind_acp.py` speaks the Agent Client Protocol (JSON-RPC over stdio, standard library only).
Per prompt: sanitize workspace + your message into a shadow copy (shared placeholders) -> run the agent
behind Elwind on the shadow copy -> restore changed files into your real workspace and the answer into the chat.

## Set up in JetBrains Air

1. Settings once, outside the repo (the key never goes into `acp.json`):
   ```sh
   mkdir -p ~/.elwind && printf 'MELLUM_KEY=...\n' > ~/.elwind/acp.env && chmod 600 ~/.elwind/acp.env
   ```
   Without this file the launcher falls back to the repo's `.env`.
2. Agents page (chevron next to the agent widget -> Manage Agents) -> **Edit acp.json**, which is
   `~/.jetbrains/acp.json`. Merge these entries into `agent_servers` (absolute paths, `acp.json` has no `env`):
   ```json
   {
     "agent_servers": {
       "Elwind": {
         "command": "/Users/<you>/Projects/Elwind/acp/elwind-acp",
         "args": [],
         "use_idea_mcp": false,
         "use_custom_mcp": false
       },
       "Elwind (offline rehearsal)": {
         "command": "/Users/<you>/Projects/Elwind/acp/elwind-acp",
         "args": ["--offline"],
         "use_idea_mcp": false,
         "use_custom_mcp": false
       }
     }
   }
   ```
   A CLI agent behind Elwind: `"args": ["--downstream", "aider", "--yes", "--message"]`.
3. Save, restart the IDE, pick **Elwind** in the agent widget, start a session in the project.
4. Check it from a terminal first (Air does not check that the command exists):
   `printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":1}}' | acp/elwind-acp --offline`
   must print one JSON line with `"agentInfo":{"name":"elwind"...`.

`MCP` stays off: Elwind only edits files in its shadow copy, IDE tools would bypass the sanitizer.

## Options

- `VG_DOWNSTREAM`: any CLI agent; the masked prompt is passed as its last argument and it runs inside the shadow copy.
- Without it: built-in chat with Mellum2 (`MELLUM_KEY`). No other model can be configured: the challenge allows Mellum2 only.
- `VG_OFFLINE=1`: rules + routing only, no Mellum2 calls in the sanitizer (saves the team budget during rehearsals).
- Logs go to stderr. Each turn shows three tool calls in Air: sanitize (how many values masked), downstream agent, restore.

## Compatibility check

`tools/acp_sdk/check.py` drives the agent with the official ACP TypeScript SDK (`@agentclientprotocol/sdk`,
strict schema) against a fake LLM: initialize, session/new, a prompt with a typed password, then checks that
nothing real reached the LLM and the edit landed in the workspace. See the header of that file to run it.
