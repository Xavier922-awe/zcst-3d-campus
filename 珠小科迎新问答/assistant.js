(function (root) {
  const knowledge = typeof module === "object" && module.exports
    ? require("./knowledge.js") : root.ZhuxiaokeKnowledge;

  const locations = Array.isArray(knowledge.locations) ? knowledge.locations : [];
  const byId = new Map(knowledge.entries.map(entry => [entry.id, entry]));
  const locationByName = new Map();
  for (const loc of locations) {
    if (loc.name) locationByName.set(loc.name, loc);
    if (loc.relatedLocationId && !locationByName.has(loc.relatedLocationId)) {
      locationByName.set(loc.relatedLocationId, loc);
    }
  }

  const normalize = input => String(input || "").normalize("NFKC").toLowerCase()
    .replace(/报道/g, "报到").replace(/[\s\p{P}\p{S}]/gu, "");

  const index = knowledge.entries.map(entry => ({
    entry,
    aliases: entry.aliases.map(normalize)
  }));
  const locationIndex = locations.map(loc => ({
    loc,
    aliases: [...new Set([loc.name, loc.relatedLocationId, ...(loc.aliases || [])])].filter(Boolean).map(normalize)
  }));

  const includes = (input, candidates) => candidates.some(candidate => input.includes(normalize(candidate)));
  const collegeMatches = (input, group) => includes(input, [...group.names, ...group.aliases]);

  function buildLocationActions(targetNames) {
    const names = Array.isArray(targetNames) ? targetNames : (targetNames ? [targetNames] : []);
    const seen = new Set();
    const actions = [];
    for (const rawName of names) {
      const loc = locationByName.get(rawName);
      if (!loc) continue;
      const navTarget = loc.relatedLocationId || loc.name;
      if (seen.has(navTarget)) continue;
      seen.add(navTarget);
      actions.push({ type: "navigate", targetId: navTarget, label: `地面导航去${navTarget}` });
      actions.push({ type: "teleport", targetId: navTarget, label: `一键传送到${navTarget}` });
      if (actions.length >= 4) break;
    }
    return actions;
  }

  function detectMentionedLocations(input) {
    const hits = [];
    for (const item of locationIndex) {
      let bestLen = 0;
      for (const alias of item.aliases) {
        if (alias && input.includes(alias) && alias.length > bestLen) bestLen = alias.length;
      }
      if (bestLen > 0) hits.push({ loc: item.loc, score: bestLen });
    }
    hits.sort((a, b) => b.score - a.score);
    return hits.map(h => h.loc);
  }

  const brief = (entry, fields = {}, extraTargets = []) => {
    const targets = [];
    if (entry.relatedLocationId) targets.push(entry.relatedLocationId);
    for (const t of extraTargets) if (t) targets.push(t);
    return {
      state: "answer",
      ...entry,
      ...fields,
      relatedLocationId: entry.relatedLocationId || targets[0] || null,
      actions: buildLocationActions(targets)
    };
  };

  const result = (id, state, title, summary, details, sources, relatedLocationId = null, extraTargets = []) => {
    const targets = [];
    if (relatedLocationId) targets.push(relatedLocationId);
    for (const t of extraTargets) if (t) targets.push(t);
    return {
      id,
      state,
      title,
      summary,
      details,
      sources,
      relatedLocationId: relatedLocationId || targets[0] || null,
      actions: buildLocationActions(targets)
    };
  };

  function courseAnswer(input, isTransfer, mentionedNames = []) {
    const entry = byId.get("course-time");
    if (isTransfer) {
      return brief(entry, {
        summary: "教务处的这次通知将该批普通专升本学生列为 2024 级。正式选课为 2026 年 8 月 27 日 09:00 至 8 月 28 日 12:00。",
        details: ["请先核对录取类型及通知中的年级口径。其他批次请查各自通知。"]
      }, mentionedNames);
    }

    const matching = knowledge.departments.filter(group => collegeMatches(input, group));
    const schedule = knowledge.departments.map(group => `${group.day} 12:00–22:00：${group.names.join("、")}。`);
    const pre = "2026 级本科预选于 8 月 22 日 15:00 开放。放入购物车后要在正式选课时手动提交。";
    const changes = "退补选时间为 8 月 25 日 16:00 至 8 月 27 日 16:00。";
    if (includes(input, ["补选", "退选"])) return brief(entry, { summary: changes, details: [] }, mentionedNames);
    if (input.includes("预选")) return brief(entry, { summary: pre, details: ["各学院正式选课分为 8 月 24 日和 25 日两批。"] }, mentionedNames);
    if (matching.length === 1) {
      return brief(entry, {
        summary: `该学院的 2026 级本科正式选课为 ${matching[0].day} 12:00–22:00。`,
        details: [pre, changes]
      }, mentionedNames);
    }
    return brief(entry, {
      summary: "2026 级本科正式选课按学院分两批。可以直接回复你的学院，我会给出对应时间。",
      details: [...schedule, pre, changes]
    }, mentionedNames);
  }

  function respond(question, previousTopic = "", context = {}) {
    const input = normalize(question);
    const mentionedLocs = detectMentionedLocations(input);
    const mentionedNames = mentionedLocs.map(l => l.name);

    const askedYear = [...input.matchAll(/(20\d{2})(?=级|届|新生|本科|专升本|年(?!第))/g)]
      .map(match => match[1]);
    const isTransfer = input.includes("专升本") || (previousTopic === "transfer-admission" && input.length <= 12);
    const relevantYear = year => year === "2026" || (isTransfer && year === "2024");
    if (askedYear.some(year => !relevantYear(year))) {
      return result("year", "partial", "请核对适用年份",
        "当前知识库以 2026 年入学公开资料为主，无法确认你提到的年份或届别。",
        ["请在招生网查看对应年份的入学须知，或联系所属学院。"], [knowledge.enrollment]);
    }
    if (/订.*(?:车票|机票)|订票|代买.*票|帮我买.*票/u.test(input)) {
      return result("outside", "unavailable", "需要通过官方购票渠道",
        "我可以提供来校和报到指引，车票请通过铁路 12306 等官方渠道查询和办理。",
        [], [knowledge.enrollment]);
    }
    if (isTransfer && includes(input, ["选课", "预选", "补选"])) return courseAnswer(input, true, mentionedNames);
    if (isTransfer && !includes(input, ["转专业", "换专业"])) {
      const onlyTiming = !includes(input, ["宿舍", "学费", "材料", "贷款", "军训", "几人间", "怎么报到"]);
      const summary = onlyTiming
        ? "学校迎新报道显示，2026 年普通专升本新生集中报到为 8 月 26 日。学校在这篇报道中称其为 2024 级普通专升本。"
        : "专升本有独立入学须知。请按录取通知书及专升本须知核对所问事项，普通本科的办理口径可能不同。";
      return result("transfer-admission", onlyTiming ? "answer" : "partial", "普通专升本入学",
        summary, ["个人到校时间和办理事项以本人的录取通知书及专升本须知为准。"], [
          { title: "2026 年普通专升本新生入学须知", url: "https://zsb.zcst.edu.cn/2026/0601/c4470a192233/page.htm", detail: "学校招生网 · 专升本专用" },
          { title: "学校 2026 年迎新报道", url: knowledge.schoolNews, detail: "学校官网 · 实际报到日期" }
        ], "迎新报到服务区", mentionedNames);
    }

    const followup = previousTopic === "course-time" &&
      knowledge.departments.some(group => collegeMatches(input, group)) &&
      !includes(input, ["住宿", "宿舍", "新生群", "转专业", "报到", "学费", "招生", "培养"]);

    const matches = index.map(({ entry, aliases }) => {
      const hit = aliases.filter(alias => input.includes(alias));
      return { entry, score: Math.max(0, ...hit.map(alias => alias.length)) * 4 + (hit.length > 1 ? 1 : 0) };
    }).sort((a, b) => b.score - a.score);
    const top = matches[0];

    if (followup || (top.score && top.entry.id === "course-time")) {
      const collegeText = !followup && context.selectedCollege && !knowledge.departments.some(g => collegeMatches(input, g))
        ? `${input} ${normalize(context.selectedCollege)}`
        : input;
      return courseAnswer(collegeText, false, mentionedNames);
    }

    // Prefer explicit campus location queries when location name match is strong or navigation is requested
    const navIntent = includes(input, ["怎么走", "在哪里", "在哪", "怎么去", "带我去", "导航", "传送", "位置", "几层", "是什么"]);
    const foodIntent = includes(input, ["有什么吃的", "有什么好吃的", "好吃的", "档口", "美食", "吃什么", "麦当劳", "塔斯汀", "奶茶", "宵夜", "早餐"]);
    const topLoc = mentionedLocs[0];
    if (topLoc && !(foodIntent && top.score && top.entry.id === "dining") && (navIntent || !top.score || topLoc.name.length * 4 >= top.score)) {
      return result(
        topLoc.id,
        "answer",
        topLoc.name,
        topLoc.summary,
        topLoc.details || [],
        topLoc.sources || [],
        topLoc.relatedLocationId || topLoc.name,
        mentionedLocs.slice(1).map(l => l.relatedLocationId || l.name)
      );
    }

    if (top.score && !(top.entry.id === "motto" && input.includes("校风") && !input.includes("校训"))) {
      const extra = mentionedLocs.map(l => l.relatedLocationId || l.name);
      if (top.entry.id === "dining") {
        if (input.includes("新饭") || input.includes("膳香园")) {
          const diningTargets = ["膳香园（新饭）", "第一饭堂"];
          return brief(top.entry, { relatedLocationId: "膳香园（新饭）" }, diningTargets);
        }
        if (!extra.includes("膳香园（新饭）")) extra.push("膳香园（新饭）");
      }
      if (top.entry.id === "dorm" && input.includes("兰园")) extra.unshift("康园");
      if (top.entry.id === "campus-bus" && !extra.includes("明德楼")) extra.push("明德楼");
      return brief(top.entry, {}, extra);
    }

    return result("outside", "unavailable", "资料暂未覆盖",
      "我在目前收录的迎新资料中没找到可以核对的答案。",
      ["可试着补充你要办理的事项、学院或入学类型。涉及个人安排时，请通过官方通知核实。"],
      [knowledge.enrollment], null, mentionedNames);
  }

  function retrieveContext(question, context = {}) {
    const input = normalize(question);
    const locNorm = normalize(context.currentLocation || "");
    const colNorm = normalize(context.selectedCollege || "");

    const scoredEntries = index.map(({ entry, aliases }) => {
      let score = 0;
      for (const a of aliases) {
        if (a && input.includes(a)) score = Math.max(score, a.length * 4);
      }
      if (entry.title && input.includes(normalize(entry.title))) score += 10;
      if (locNorm && entry.relatedLocationId && locNorm.includes(normalize(entry.relatedLocationId))) score += 4;
      if (entry.id === "course-time" && colNorm && input.includes("选课")) score += 6;
      return { item: entry, score };
    }).sort((a, b) => b.score - a.score);

    const scoredLocations = locationIndex.map(({ loc, aliases }) => {
      let score = 0;
      for (const a of aliases) {
        if (a && input.includes(a)) score = Math.max(score, a.length * 5);
      }
      if (locNorm && locNorm.includes(normalize(loc.name))) score += 6;
      return { item: loc, score };
    }).sort((a, b) => b.score - a.score);

    const topEntries = scoredEntries.filter(x => x.score > 0).slice(0, 4).map(x => x.item);
    if (topEntries.length < 2) {
      for (const e of knowledge.entries) {
        if (!topEntries.includes(e) && ["check-in", "materials", "dorm"].includes(e.id)) {
          topEntries.push(e);
        }
      }
    }

    const topLocations = scoredLocations.filter(x => x.score > 0).slice(0, 3).map(x => x.item);
    if (!topLocations.length && locNorm) {
      const cur = locations.find(l => locNorm.includes(normalize(l.name)));
      if (cur) topLocations.push(cur);
    }

    let collegeBatch = null;
    const collegeTarget = colNorm || input;
    for (const grp of knowledge.departments) {
      if (collegeMatches(collegeTarget, grp)) {
        const matchedName = grp.names.find(n => collegeTarget.includes(normalize(n))) || context.selectedCollege || grp.names[0];
        collegeBatch = { college: matchedName, day: grp.day, time: "12:00–22:00" };
        break;
      }
    }

    return {
      entries: topEntries.slice(0, 4),
      locations: topLocations.slice(0, 3),
      collegeBatch,
      allLocationNames: [...new Set(locations.map(l => l.relatedLocationId || l.name))]
    };
  }

  function getSuggestionsForLocation(currentLocation = "") {
    const loc = String(currentLocation || "");
    if (loc.includes("图书馆")) {
      return ["图书馆在哪、有哪些特征？", "从这里怎么去第一饭堂？", "报到当天要带哪些材料？"];
    }
    if (loc.includes("明德") || loc.includes("博文") || loc.includes("至善") || loc.includes("实验")) {
      return ["选课系统什么时候开放？", "怎么导航去图书馆？", "教务系统怎么查课表？"];
    }
    if (loc.includes("梅园") || loc.includes("兰园")) {
      return ["宿舍是几人间，有没有空调？", "怎么导航去第一饭堂？", "从宿舍怎么去五环体育馆？"];
    }
    if (loc.includes("饭堂") || loc.includes("膳香园")) {
      return ["学校有几个食堂？", "怎么去图书馆？", "宿舍是几人间，有没有空调？"];
    }
    if (loc.includes("体育馆")) {
      return ["军训什么时候开始？", "怎么在教务系统选体育课？", "怎么导航去第一饭堂？"];
    }
    if (loc.includes("国学院")) {
      return ["国学院景观阁在哪里？", "怎么导航去图书馆？", "学校校训是什么？"];
    }
    return ["报到当天要带哪些材料？", "怎么导航去图书馆？", "选课系统什么时候开放？"];
  }

  const api = { respond, retrieveContext, buildLocationActions, getSuggestionsForLocation };
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.ZhuxiaokeAssistant = api;
})(globalThis);
