import knowledgeMod from "../../knowledge.js";
import assistantMod from "../../assistant.js";

const RATE_WINDOW_MS = 60_000;
const RATE_MAX_REQ = 15;
const rateBuckets = new Map();

function isAllowedOrigin(request) {
  let reqUrl;
  try {
    reqUrl = new URL(request.url);
  } catch {
    return true;
  }
  const host = reqUrl.hostname;
  if (host === "127.0.0.1" || host === "localhost") return true;
  const origin = request.headers.get("origin");
  if (origin) return origin === reqUrl.origin;
  const referer = request.headers.get("referer");
  if (referer) {
    try {
      return new URL(referer).origin === reqUrl.origin;
    } catch {
      return false;
    }
  }
  return false;
}

function getKnowledge() {
  return knowledgeMod?.entries ? knowledgeMod : globalThis.ZhuxiaokeKnowledge;
}

function getAssistant() {
  return assistantMod?.retrieveContext ? assistantMod : globalThis.ZhuxiaokeAssistant;
}

function jsonResponse(payload, status = 200) {
  return new Response(JSON.stringify(payload), {
    status,
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      "Cache-Control": "no-store"
    }
  });
}

function checkRateLimit(ip) {
  const now = Date.now();
  const key = ip || "local";
  const prev = rateBuckets.get(key) || [];
  const active = prev.filter(ts => now - ts < RATE_WINDOW_MS);
  if (active.length >= RATE_MAX_REQ) {
    rateBuckets.set(key, active);
    return false;
  }
  active.push(now);
  rateBuckets.set(key, active);
  if (rateBuckets.size > 1000) {
    for (const [k, list] of rateBuckets) {
      if (!list.length || now - list[list.length - 1] >= RATE_WINDOW_MS) rateBuckets.delete(k);
    }
  }
  return true;
}

function buildSystemPrompt(rag, currentLocation, selectedCollege) {
  const facts = [];
  for (const e of rag.entries) {
    facts.push({
      type: "policy_entry",
      id: e.id,
      title: e.title,
      state: e.state || "answer",
      summary: e.summary || "",
      details: e.details || [],
      relatedLocationId: e.relatedLocationId || null,
      sources: e.sources || []
    });
  }
  for (const loc of rag.locations) {
    facts.push({
      type: "campus_location",
      id: loc.id,
      name: loc.name,
      targetId: loc.relatedLocationId || loc.name,
      category: loc.category,
      summary: loc.summary,
      details: loc.details || [],
      sources: loc.sources || []
    });
  }

  return [
    "你是珠海科技学院 2026 级新生迎新 3D 校园导览助手「珠小科」。",
    "请严格遵守以下规则：",
    "1. 仅依据下方提供的【校园知识库检索片段】与【当前上下文】回答，严禁编造校方政策、日期、费用或未核实信息；未核实或当年可能变动的内容必须提示「以学校官方及学院通知为准」。",
    `2. 当前玩家位置：${currentLocation || "珠科校园"}；当前所选学院：${selectedCollege || "未选择"}${rag.collegeBatch ? `（${rag.collegeBatch.college} 正式选课：${rag.collegeBatch.day} ${rag.collegeBatch.time}）` : ""}。`,
    `3. 合法 3D 地标 targetId 仅限以下 ${rag.allLocationNames.length} 个名称：${rag.allLocationNames.join("、")}。`,
    "4. 必须仅输出合法 JSON 对象，不要输出 Markdown 代码块，格式严格如下：",
    '{"reply":"简洁自然的中文回答（150字内为宜）","citations":[{"title":"出处标题","url":"https://...","detail":"补充说明"}],"actions":[{"type":"navigate","targetId":"合法地标名","label":"地面导航去..."},{"type":"teleport","targetId":"合法地标名","label":"一键传送到..."}]}',
    "5. 当问题涉及具体校园地点、去某栋楼、报到/住宿/就餐/运动地点时，请在 actions 中给出最相关的 navigate 与 teleport 动作（最多 4 个）；若不涉及地点可返回空数组 []。",
    "",
    "【校园知识库检索片段】",
    JSON.stringify(facts)
  ].join("\n");
}

function sanitizeLLMResult(rawObj, validNamesSet) {
  const reply = typeof rawObj?.reply === "string" ? rawObj.reply.trim() : "";
  if (!reply) return null;

  const citations = [];
  if (Array.isArray(rawObj.citations)) {
    for (const c of rawObj.citations.slice(0, 5)) {
      if (c && typeof c.title === "string" && typeof c.url === "string" && /^https?:\/\//i.test(c.url)) {
        citations.push({
          title: c.title.slice(0, 100),
          url: c.url.slice(0, 300),
          detail: typeof c.detail === "string" ? c.detail.slice(0, 120) : ""
        });
      }
    }
  }

  const actions = [];
  const seenAction = new Set();
  if (Array.isArray(rawObj.actions)) {
    for (const a of rawObj.actions) {
      if (!a || (a.type !== "navigate" && a.type !== "teleport")) continue;
      if (typeof a.targetId !== "string" || !validNamesSet.has(a.targetId)) continue;
      const key = `${a.type}:${a.targetId}`;
      if (seenAction.has(key)) continue;
      seenAction.add(key);
      actions.push({
        type: a.type,
        targetId: a.targetId,
        label: typeof a.label === "string" && a.label.trim()
          ? a.label.trim().slice(0, 40)
          : (a.type === "navigate" ? `地面导航去${a.targetId}` : `一键传送到${a.targetId}`)
      });
      if (actions.length >= 4) break;
    }
  }

  return { reply, citations, actions };
}

export async function onRequestOptions(context) {
  const reqOrigin = context?.request ? (() => { try { return new URL(context.request.url).origin; } catch { return ""; } })() : "";
  return new Response(null, {
    status: 204,
    headers: {
      ...(reqOrigin ? { "Access-Control-Allow-Origin": reqOrigin } : {}),
      "Access-Control-Allow-Methods": "POST, OPTIONS",
      "Access-Control-Allow-Headers": "Content-Type"
    }
  });
}

export async function onRequestPost(context) {
  const { request, env = {} } = context;

  if (!isAllowedOrigin(request)) {
    return jsonResponse({ ok: false, fallback: true, reason: "forbidden_origin" }, 403);
  }

  const clientIp = request.headers.get("cf-connecting-ip")
    || request.headers.get("x-forwarded-for")?.split(",")[0]?.trim()
    || "local";
  if (!checkRateLimit(clientIp)) {
    return jsonResponse({ ok: false, fallback: true, reason: "rate_limited" }, 429);
  }

  let body;
  try {
    body = await request.json();
  } catch {
    return jsonResponse({ ok: false, fallback: true, reason: "invalid_json" }, 400);
  }

  const question = typeof body?.question === "string" ? body.question.trim() : "";
  if (!question) {
    return jsonResponse({ ok: false, fallback: true, reason: "empty_question" }, 400);
  }
  if (question.length > 300) {
    return jsonResponse({ ok: false, fallback: true, reason: "question_too_long" }, 400);
  }

  const currentLocation = typeof body?.currentLocation === "string" ? body.currentLocation.trim().slice(0, 80) : "";
  const selectedCollege = typeof body?.selectedCollege === "string" ? body.selectedCollege.trim().slice(0, 60) : "";

  const apiBase = String(env.LLM_API_BASE || "").trim().replace(/\/+$/, "");
  const apiKey = String(env.LLM_API_KEY || "").trim();
  const model = String(env.LLM_MODEL || "gpt-4o-mini").trim();

  if (!apiBase || !apiKey) {
    return jsonResponse({ ok: false, fallback: true, reason: "no_api_key" }, 200);
  }

  const knowledge = getKnowledge();
  const assistant = getAssistant();
  const rag = assistant.retrieveContext(question, { currentLocation, selectedCollege });
  const validNamesSet = new Set(rag.allLocationNames);
  const systemPrompt = buildSystemPrompt(rag, currentLocation, selectedCollege);

  const messages = [{ role: "system", content: systemPrompt }];
  if (Array.isArray(body?.history)) {
    for (const h of body.history.slice(-4)) {
      if (h && (h.role === "user" || h.role === "assistant") && typeof h.content === "string" && h.content.trim()) {
        messages.push({ role: h.role, content: h.content.trim().slice(0, 300) });
      }
    }
  }
  messages.push({ role: "user", content: question });

  try {
    const endpoint = apiBase.endsWith("/chat/completions") ? apiBase : `${apiBase}/chat/completions`;
    const upstream = await fetch(endpoint, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "Authorization": `Bearer ${apiKey}`
      },
      body: JSON.stringify({
        model,
        temperature: 0.2,
        max_tokens: 450,
        response_format: { type: "json_object" },
        messages
      }),
      signal: AbortSignal.timeout(12_000)
    });

    if (!upstream.ok) {
      return jsonResponse({ ok: false, fallback: true, reason: `upstream_http_${upstream.status}` }, 502);
    }

    const data = await upstream.json();
    const content = data?.choices?.[0]?.message?.content;
    if (typeof content !== "string" || !content.trim()) {
      return jsonResponse({ ok: false, fallback: true, reason: "empty_llm_output" }, 502);
    }

    const cleanedText = content.trim().replace(/^```(?:json)?\s*/i, "").replace(/\s*```$/, "");
    const parsed = JSON.parse(cleanedText);
    const sanitized = sanitizeLLMResult(parsed, validNamesSet);
    if (!sanitized) {
      return jsonResponse({ ok: false, fallback: true, reason: "invalid_llm_schema" }, 502);
    }

    return jsonResponse({
      ok: true,
      mode: "llm",
      ...sanitized
    }, 200);
  } catch (err) {
    const reason = err?.name === "TimeoutError" ? "upstream_timeout" : "upstream_error";
    return jsonResponse({ ok: false, fallback: true, reason }, 502);
  }
}
