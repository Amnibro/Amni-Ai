const http = require("http");
const fs = require("fs");
const log = process.env.SPINE_LLM_LOG;
const steps = [
  "[1 What is the person saying to me] They want the config file parsed and the port reported.",
  "[2 Who is talking to me] Loaded the speaker profile from atex; relationship coworker, role engineer; wants details.",
  "[3 What is the context of this conversation] A repo with config.toml and a failing start script.",
  "[4 What is this probably related to] The start script reads the port from config.toml.",
  "[5 Okay what's the problem they need my help with] The port is missing after the last edit.",
  "[6 OK what kind of help do they need] A fix to config.toml plus a check that the script starts.",
  "[7 Alright let's breakdown the problem into what is known] config.toml has [server] but no port key.",
  "FINDING 8: a port key under [server] is the likely fix; watch for a duplicate key.",
  "CHANGED: added port = 8080 under [server] in config.toml",
  "REMAINING: run the start script and confirm it binds 8080",
];
let n = 0;
let spineCalls = 0;
let revised = false;
const scen = process.env.SPINE_SCENARIO;
const s = http.createServer((q, r) => {
  let b = "";
  q.on("data", d => b += d);
  q.on("end", () => {
    let body = {};
    try { body = JSON.parse(b); } catch (e) {}
    const msgs = body.messages || [];
    if (!msgs.length) { r.writeHead(404, { "Content-Type": "application/json" }); r.end("{}"); return; }
    const sys =msgs.filter(m => m.role === "system").map(m => m.content).join("\n");
    const all = JSON.stringify(msgs);
    const side = sys.includes("You run the reasoning spine") || sys.includes("directly corrects the assistant") || sys.includes("running summary") || sys.includes("compile an agent's recorded findings") || sys.includes("review a game plan");
    if (!side) n++;
    const users = msgs.filter(m => m.role === "user");
    if (!side && msgs.length === 2 && users.length === 1 && !String(users[0].content).includes("Execute it now")) n = 1;
    fs.appendFileSync(log, JSON.stringify({ n, sys, all }) + "\n");
    let content;
    const send = (c, tool) => { r.writeHead(200, { "Content-Type": "application/json" }); r.end(JSON.stringify({ choices: [{ message: { role: "assistant", content: c, ...(tool ? { tool_calls: tool } : {}) } }] })); };
    if (sys.includes("You run the reasoning spine")) {
      const u = String((users[users.length - 1] || {}).content || "");
      const ask = u.slice(u.indexOf("Work through these steps"));
      const ns = [...ask.matchAll(/^\[(\d+) /gm)].map(m => Number(m[1]));
      spineCalls++;
      const wantsVerdict = ask.includes("VERDICT");
      const revise = wantsVerdict && scen === "revise" && !revised;
      if (revise) revised = true;
      return send((spineCalls === 1 ? ns.slice(0, -1) : ns).map(k => "**FINDING " + k + ":** driven finding " + k).join("\n") + "\nCONFIDENCE: 0.8 | fixture evidence" + (wantsVerdict ? (revise ? "\nVERDICT: REVISE name the port number" : "\nVERDICT: SHIP") : ""));
    }
    if (scen === "drive" || scen === "revise") return send(n === 1 ? "Checking skills." : all.includes("[spine review]") ? "FINAL: port 8080 fixed and verified" : "FINAL: port fixed and verified", n === 1 ? [{ id: "call_1", type: "function", function: { name: "skills_list", arguments: "{}" } }] : undefined);
    if (sys.includes("directly corrects the assistant")) content = /wrong|not what i asked|incorrect/i.test(String((users[users.length - 1] || {}).content || "")) ? "CORRECTION: YES" : "CORRECTION: NO";
    else if (sys.includes("compile an agent's recorded findings")) content = "GAME PLAN:\n1. Confirm port = 8080 under [server] in config.toml.\n2. Run the start script and confirm it binds 8080.";
    else if (sys.includes("review a game plan")) content = "REVIEW: OK";
    else if (all.includes("executing") || all.includes("Execute it now")) content = "FINAL: port fixed and verified";
    else if (sys.includes("running summary")) content = "summary: earlier steps are recorded in the spine journal";
    else if (n <= steps.length) content = "<think>\n" + steps[n - 1] + "\n</think>\nWorking on step " + n + ".";
    else content = "Draft answer: the port is set.";
    const filler = n <= steps.length ? "\n" + "padding ".repeat(60) : "";
    r.writeHead(200, { "Content-Type": "application/json" });
    const tool = n <= steps.length ? [{ id: "call_" + n, type: "function", function: { name: "skills_list", arguments: "{}" } }] : undefined;
    r.end(JSON.stringify({ choices: [{ message: { role: "assistant", content: content + filler, ...(tool ? { tool_calls: tool } : {}) } }] }));
  });
});
s.listen(0, "127.0.0.1", () => fs.writeFileSync(process.env.AMNI_FAKE_LLM_PORTFILE, String(s.address().port)));
