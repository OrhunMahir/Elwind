// Drive acp/elwind-acp with the official ACP TypeScript SDK client (strict schema validation).
import { spawn } from "node:child_process";
import { Readable, Writable } from "node:stream";
import * as acp from "@agentclientprotocol/sdk";
const [agentPy, ws] = process.argv.slice(2);
const child = spawn(agentPy, ["--offline"], { stdio: ["pipe", "pipe", "inherit"] });
const stream = acp.ndJsonStream(Writable.toWeb(child.stdin), Readable.toWeb(child.stdout));
const app = acp.client()
  .onRequest("session/request_permission", async (ctx) => { console.log("PERMISSION", JSON.stringify(ctx.params ?? ctx).slice(0,200)); return { outcome: { outcome: "cancelled" } }; });
try {
  await app.connectWith(stream, async (cx) => {
    const init = await cx.request("initialize", { protocolVersion: acp.PROTOCOL_VERSION,
      clientCapabilities: { fs: { readTextFile: true, writeTextFile: true }, terminal: false },
      clientInfo: { name: "sdk-check", version: "0" } });
    console.log("INIT", JSON.stringify(init));
    await cx.buildSession(ws).withSession(async (s) => {
      console.log("SESSION", s.sessionId);
      const done = s.prompt("Raise TIMEOUT in app/config.py to 30. The new db password is Zt8kq2Lmv0pQ.");
      for (;;) {
        const m = await s.nextUpdate();
        if (m.kind === "stop") { console.log("STOP", m.stopReason); break; }
        const u = m.update;
        console.log("UPDATE", u.sessionUpdate, JSON.stringify(u).slice(0, 220));
      }
      await done;
    });
  });
  console.log("SDK CLIENT OK");
} catch (e) { console.log("SDK CLIENT ERROR", e?.message ?? e, JSON.stringify(e?.data ?? "").slice(0, 800)); process.exitCode = 1; }
child.kill();
