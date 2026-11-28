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
   `~/.jetbrains/acp.json`. Merge these entries into `agent_servers` (absolute paths; keep the key out of acp.json):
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
   must print one JSON line with `"agentInfo": {"name": "elwind"...`.

`MCP` stays off: Elwind only edits files in its shadow copy, IDE tools would bypass the sanitizer.

## Options

- `VG_DOWNSTREAM`: any CLI agent; the masked prompt is passed as its last argument and it runs inside the shadow copy.
- Without it: built-in chat with Mellum2 (`MELLUM_KEY`). We use Mellum2 behind the agent too, so the demo needs one key (only the gateway is limited to Mellum2 by the rules).
- `VG_OFFLINE=1`: rules + routing only, no Mellum2 calls in the sanitizer (saves the team budget during rehearsals).
- Logs go to stderr. Each turn shows three tool calls in Air: sanitize (how many values masked), downstream agent, restore
  (plus a "Hold on" notice when your message contained a secret).

## Policy (`.elwind.toml`, optional, per repo)

Template: [`elwind.example.toml`](elwind.example.toml). Copy it to the repo root.

- `prompt.guard`: `notify` (default) masks secrets in your message and says so; `confirm` asks in Air
  (*Send masked* / *Don't send*, ACP `session/request_permission`; no answer = not sent); `off` masks silently.
  A secret in the message is always masked: the guard only decides how much you are told or asked.
- `send.never`: files that never leave the laptop, not even masked. Key files and `.env*` are always held back.
- `audit.enabled`: `.elwind/audit.jsonl`, one line per turn: values masked, files held back, guard decision,
  characters sent and the egress check (real values in what was sent; always 0). Never a value.

Every turn checks what actually left: all vault values are searched in the outgoing request, and the count is
shown in Air. The vault (placeholder -> real value) stays in memory for the session; temp copies and the
mapping file are deleted after every turn and at exit.

## Move to .env (`elwind_envfix.py`)

Masking protects the LLM call; this fixes the cause. `python3 acp/elwind_envfix.py --project DIR` lists hardcoded
secrets in Python assignments (values shown only by their first characters). `--apply` asks y/N per secret, then
writes the value to `.env`, replaces the literal with `os.environ["NAME"]`, adds `import os` and git-ignores `.env`.
Logs are never edited (listed as a warning), other file types are listed for a manual move, and a value already
in git history gets "rotate this key". No value ever goes on a command line.

## Compatibility check

`tools/acp_sdk/check.py` drives the agent with the official ACP TypeScript SDK (`@agentclientprotocol/sdk`,
strict schema) against a fake LLM: initialize, session/new, a prompt with a typed password, then checks that
nothing real reached the LLM and the edit landed in the workspace. See the header of that file to run it.

## Elwind Vault on your own project

```bash
python3 acp/elwind_vault.py ~/code/my-app                       # what Elwind hides: placeholder, kind, file:line, first characters
python3 acp/elwind_vault.py ~/code/my-app --reveal '<DB_PASSWORD_1>'   # Touch ID, then 10 s on this terminal line
python3 acp/elwind_vault.py ~/code/my-app --copy '<DB_PASSWORD_1>'     # Touch ID, then concealed clipboard, cleared after 30 s
```

Same path as the agent's first turn (gateway, typed placeholders, `.elwind.toml` exclusions), offline, no tokens.
Reveal and copy ask the Mac owner every time and have no fallback, so an agent with a shell cannot read a value
on its own. Reveal refuses pipes and files. Values are never logged and never passed on a command line.

## Pre-commit hook

```bash
cd ~/code/my-app && python3 /path/to/Elwind/acp/elwind_precommit.py --install
```

Every `git commit` then checks the staged content with the same detector (offline, no tokens). Staged key or
env files (`.env`, `*.pem`, `id_rsa`, ...) and files with values Elwind would mask stop the commit; the output
shows placeholders and first characters only. `.env.example` is scanned, not blocked. Override:
`git commit --no-verify`. A secret that was already pushed has to be rotated.

## Restore guard: the way back in

Masking protects what leaves. Restoring blindly can leak on the way back: if the AI adds
`print("key:", <STRIPE_KEY_1>)` or writes a placeholder into a comment or a README, a plain restore writes the real
key there. Elwind checks every line the AI changed. A placeholder that lands somewhere new and risky (a print or log
call, a comment, a docs or log file) is not expanded blindly. `[restore] guard` in `.elwind.toml`:
`confirm` (default) asks "Keep placeholders there / Restore real values", and no answer keeps them; `keep` never
asks; `off` restores everywhere. Lines the AI did not touch are always restored. Test: `tools/tests/test_acp_restore_guard.py`.

## Vault inside Air: /vault and /copy

Type these into the Air chat. The agent answers them itself; they are never sanitized, sent or logged with a value.
- `/vault`: what is hidden from the AI in this session, first characters only
- `/copy <DB_PASSWORD_1>`: Touch ID (or login password), then the real value goes to the clipboard, concealed from
  clipboard history and cleared after 30 s. The value never appears in the chat. No Touch ID, no copy.

Useful when the AI's answer mentions a placeholder and you need the real value. Test: `tools/tests/test_acp_vault_cmd.py`.
