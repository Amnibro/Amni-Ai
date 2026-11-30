const http = require("http");
const s = http.createServer((q, r) => { let b = ""; q.on("data", d => b += d); q.on("end", () => { r.writeHead(200, { "Content-Type": "application/json" }); r.end(JSON.stringify({ choices: [{ message: { role: "assistant", content: "the answer is 4" } }] })); }); });
s.listen(0, "127.0.0.1", () => require("fs").writeFileSync(process.env.AMNI_FAKE_LLM_PORTFILE, String(s.address().port)));
