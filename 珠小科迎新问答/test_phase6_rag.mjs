import assert from "node:assert/strict";
import http from "node:http";
import { createRequire } from "node:module";
import { createDevServer } from "./dev-server.mjs";

const require = createRequire(import.meta.url);
const knowledge = require("./knowledge.js");
const assistant = require("./assistant.js");

let passed = 0;
function check(name, fn) {
  fn();
  passed++;
  console.log(`PASS: ${name}`);
}

// 1. Core freshman QA regression tests (from 问答测试记录.md)
check("Q1: 本科新生几号报到？", () => {
  const r = assistant.respond("本科新生几号报到？");
  assert.equal(r.id, "check-in");
  assert.equal(r.state, "answer");
  assert.ok(r.summary.includes("8 月 22 日至 23 日"));
  assert.ok(r.actions.some(a => a.type === "navigate" && a.targetId === "迎新报到服务区"));
});

check("Q2: 报到当天要带哪些材料？", () => {
  const r = assistant.respond("报到当天要带哪些材料？");
  assert.equal(r.id, "materials");
  assert.equal(r.state, "answer");
  assert.ok(r.summary.includes("录取通知书") && r.summary.includes("白底彩照"));
  assert.ok(r.actions.some(a => a.type === "navigate" && a.targetId === "东门地球仪"));
});

check("Q3: 宿舍是几人间，有没有空调？", () => {
  const r = assistant.respond("宿舍是几人间，有没有空调？");
  assert.equal(r.id, "dorm");
  assert.equal(r.state, "answer");
  assert.ok(r.summary.includes("空调四人间") && r.summary.includes("3000 元"));
  assert.ok(r.actions.some(a => a.targetId === "梅园宿舍区"));
});

check("Q4: 军训服装在哪里领？", () => {
  const r = assistant.respond("军训服装在哪里领？");
  assert.equal(r.id, "military-clothes");
  assert.equal(r.state, "answer");
});

check("Q5 & Q6: 选课系统什么时候开放？ + 旅游与公共管理学院追问", () => {
  const r1 = assistant.respond("选课系统什么时候开放？");
  assert.equal(r1.id, "course-time");
  assert.equal(r1.state, "answer");
  const r2 = assistant.respond("旅游与公共管理学院呢？", r1.id);
  assert.equal(r2.id, "course-time");
  assert.ok(r2.summary.includes("8 月 25 日"));
});

check("Q7: 商学院几号选课？", () => {
  const r = assistant.respond("商学院几号选课？");
  assert.equal(r.id, "course-time");
  assert.ok(r.summary.includes("8 月 24 日"));
});

check("Q8: 助学贷款怎么申请？", () => {
  const r = assistant.respond("助学贷款怎么申请？");
  assert.equal(r.id, "loan");
  assert.equal(r.state, "answer");
  assert.ok(r.summary.includes("8 月 20 日"));
});

check("Q9: 校园卡丢了怎么办？", () => {
  const r = assistant.respond("校园卡丢了怎么办？");
  assert.equal(r.id, "campus-card");
  assert.equal(r.state, "answer");
});

check("Q10: 学校有几个食堂？(answer + actions)", () => {
  const r = assistant.respond("学校有几个食堂？");
  assert.equal(r.id, "dining");
  assert.equal(r.state, "answer");
  assert.ok(r.actions.some(a => a.targetId === "第一饭堂"));
});

check("Q11: 转专业 & 专升本 & 年份 & 购票边界", () => {
  assert.equal(assistant.respond("可以转专业吗？").id, "transfer");
  assert.ok(assistant.respond("专升本几号报到？").summary.includes("8 月 26 日"));
  assert.equal(assistant.respond("2025级新生什么时候报到？").state, "partial");
  assert.equal(assistant.respond("帮我买高铁票").state, "unavailable");
});

// 2. All 36 3D landmarks coverage & actions
check("All 36 3D campus locations present in knowledge.js & local actions", () => {
  assert.equal(knowledge.locations.length, 36);
  for (const loc of knowledge.locations) {
    const r = assistant.respond(`${loc.name}在哪里，怎么走？`);
    assert.ok(r.actions.some(a => a.type === "navigate" && a.targetId === (loc.relatedLocationId || loc.name)), `Missing navigate for ${loc.name}`);
    assert.ok(r.actions.some(a => a.type === "teleport" && a.targetId === (loc.relatedLocationId || loc.name)), `Missing teleport for ${loc.name}`);
  }
});

for (const [query, id, target] of [
  ["知味园在哪","canteen-1","第一饭堂"], ["快递在哪","express-and-services","南二门"],
  ["图书馆几点关门","library-guide","图书馆"], ["田径场在哪","track-grandstand","田径场看台"],
  ["宿舍报修","dorm-utilities-repair","竹园"], ["电费","dorm-utilities-repair","竹园"],
  ["校医院医保","campus-clinic-insurance","桂园"], ["校园卡挂失","campus-card","迎新报到服务区"]
]) check(query, () => {
  const answer = assistant.respond(query);
  assert.equal(answer.id, id);
  for (const type of ["navigate", "teleport"]) {
    assert.ok(answer.actions.some(a => a.type === type && a.targetId === target));
  }
});

// 3. RAG context retrieval
check("retrieveContext injects relevant entries, locations, and college batch", () => {
  const ctx = assistant.retrieveContext("图书馆怎么走，计算机学院什么时候选课？", {
    currentLocation: "珠科校园 · 东门",
    selectedCollege: "计算机学院"
  });
  assert.ok(ctx.locations.some(l => l.name === "图书馆"));
  assert.ok(ctx.collegeBatch && ctx.collegeBatch.day === "8 月 25 日");
});

// 4. End-to-end /api/chat with Mock OpenAI Server & No-Key Fallback
const mockOpenAI = http.createServer(async (req, res) => {
  const chunks = [];
  for await (const c of req) chunks.push(c);
  const body = JSON.parse(Buffer.concat(chunks).toString("utf8"));
  assert.equal(req.headers.authorization, "Bearer test-secret-key-999");
  assert.ok(body.messages[0].content.includes("图书馆"));
  const userQ = body.messages[body.messages.length - 1].content;

  if (userQ.includes("触发错误")) {
    res.writeHead(500);
    res.end("upstream error");
    return;
  }

  res.writeHead(200, { "Content-Type": "application/json" });
  res.end(JSON.stringify({
    choices: [{
      message: {
        content: JSON.stringify({
          reply: "图书馆主体为地上 8 层红砖与玻璃幕墙中庭结构，点击下方按钮可直接地面导航或传送前往。",
          citations: [
            { title: "学校官网 · 校园风光", url: "https://www.zcst.edu.cn/xyfg_4603/list.htm", detail: "校园建筑与风光" }
          ],
          actions: [
            { type: "navigate", targetId: "图书馆", label: "地面导航去图书馆" },
            { type: "teleport", targetId: "图书馆", label: "一键传送到图书馆" },
            { type: "navigate", targetId: "不存在的虚假楼栋", label: "应被过滤" }
          ]
        })
      }
    }]
  }));
});

await new Promise(resolve => mockOpenAI.listen(0, "127.0.0.1", resolve));
const mockPort = mockOpenAI.address().port;

const devWithLlm = createDevServer({
  LLM_API_BASE: `http://127.0.0.1:${mockPort}/v1`,
  LLM_API_KEY: "test-secret-key-999",
  LLM_MODEL: "mock-gpt"
});
await new Promise(resolve => devWithLlm.listen(0, "127.0.0.1", resolve));
const llmPort = devWithLlm.address().port;

const devNoKey = createDevServer({
  LLM_API_BASE: "",
  LLM_API_KEY: ""
});
await new Promise(resolve => devNoKey.listen(0, "127.0.0.1", resolve));
const noKeyPort = devNoKey.address().port;

try {
  // Mock LLM success + invalid targetId filtered + API key not leaked
  const res1 = await fetch(`http://127.0.0.1:${llmPort}/api/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question: "图书馆怎么走？", currentLocation: "珠科校园 · 东门", selectedCollege: "计算机学院" })
  });
  assert.equal(res1.status, 200);
  const d1 = await res1.json();
  assert.equal(d1.ok, true);
  assert.equal(d1.mode, "llm");
  assert.ok(d1.reply.includes("图书馆"));
  assert.equal(d1.actions.length, 2);
  assert.ok(!JSON.stringify(d1).includes("test-secret-key-999"));
  passed++;
  console.log("PASS: Mock LLM /api/chat structured JSON & invalid-target filtering");

  // Upstream 500 -> clean fallback signal
  const resErr = await fetch(`http://127.0.0.1:${llmPort}/api/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question: "触发错误" })
  });
  assert.equal(resErr.status, 502);
  const dErr = await resErr.json();
  assert.equal(dErr.fallback, true);
  passed++;
  console.log("PASS: Upstream error returns clean fallback signal");

  // Too long question -> 400
  const resLong = await fetch(`http://127.0.0.1:${llmPort}/api/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question: "测".repeat(305) })
  });
  assert.equal(resLong.status, 400);
  passed++;
  console.log("PASS: Input length > 300 rejected with 400");

  // No API Key -> 200 clean fallback signal (keeps browser Console 0 Error)
  const resNoKey = await fetch(`http://127.0.0.1:${noKeyPort}/api/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question: "图书馆怎么走？" })
  });
  assert.equal(resNoKey.status, 200);
  const dNoKey = await resNoKey.json();
  assert.equal(dNoKey.ok, false);
  assert.equal(dNoKey.fallback, true);
  assert.equal(dNoKey.reason, "no_api_key");
  passed++;
  console.log("PASS: Missing API Key returns clean 200 fallback signal");

  console.log(`\nALL ${passed} PHASE 6 AUTOMATED TESTS PASSED!`);
} finally {
  mockOpenAI.close();
  devWithLlm.close();
  devNoKey.close();
}
