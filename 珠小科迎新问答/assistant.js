(function (root) {
  const knowledge = typeof module === "object" && module.exports
    ? require("./knowledge.js") : root.ZhuxiaokeKnowledge;

  const byId = new Map(knowledge.entries.map(entry => [entry.id, entry]));
  const normalize = input => String(input).normalize("NFKC").toLowerCase()
    .replace(/报道/g, "报到").replace(/[\s\p{P}\p{S}]/gu, "");
  const index = knowledge.entries.map(entry => ({
    entry,
    aliases: entry.aliases.map(normalize)
  }));
  const includes = (input, candidates) => candidates.some(candidate => input.includes(normalize(candidate)));
  const collegeMatches = (input, group) => includes(input, [...group.names, ...group.aliases]);
  const brief = (entry, fields = {}) => ({ state: "answer", ...entry, ...fields });
  const result = (id, state, title, summary, details, sources) => ({ id, state, title, summary, details, sources });

  function courseAnswer(input, isTransfer) {
    const entry = byId.get("course-time");
    if (isTransfer) {
      return brief(entry, {
        summary: "教务处的这次通知将该批普通专升本学生列为 2024 级。正式选课为 2026 年 8 月 27 日 09:00 至 8 月 28 日 12:00。",
        details: ["请先核对录取类型及通知中的年级口径。其他批次请查各自通知。"]
      });
    }

    const matching = knowledge.departments.filter(group => collegeMatches(input, group));
    const schedule = knowledge.departments.map(group => `${group.day} 12:00–22:00：${group.names.join("、")}。`);
    const pre = "2026 级本科预选于 8 月 22 日 15:00 开放。放入购物车后要在正式选课时手动提交。";
    const changes = "退补选时间为 8 月 25 日 16:00 至 8 月 27 日 16:00。";
    if (includes(input, ["补选", "退选"])) return brief(entry, { summary: changes, details: [] });
    if (input.includes("预选")) return brief(entry, { summary: pre, details: ["各学院正式选课分为 8 月 24 日和 25 日两批。"] });
    if (matching.length === 1) {
      return brief(entry, {
        summary: `该学院的 2026 级本科正式选课为 ${matching[0].day} 12:00–22:00。`,
        details: [pre, changes]
      });
    }
    return brief(entry, {
      summary: "2026 级本科正式选课按学院分两批。可以直接回复你的学院，我会给出对应时间。",
      details: [...schedule, pre, changes]
    });
  }

  function respond(question, previousTopic = "") {
    const input = normalize(question);
    const askedYear = [...input.matchAll(/(20\d{2})(?=级|届|新生|本科|专升本|年(?!第))/g)]
      .map(match => match[1]);
    const isTransfer = input.includes("专升本") || (previousTopic === "transfer-admission" && input.length <= 12);
    const relevantYear = year => year === "2026" || (isTransfer && year === "2024");
    if (askedYear.some(year => !relevantYear(year))) {
      return result("year", "partial", "请核对适用年份",
        "当前知识库以 2026 年入学公开资料为主，无法确认你提到的年份或届别。",
        ["请在招生网查看对应年份的入学须知，或联系所属学院。"], [knowledge.enrollment]);
    }
    if (/订.*(?:车票|机票)|订票|代买.*票|帮我买票/u.test(input)) {
      return result("outside", "unavailable", "需要通过官方购票渠道",
        "我可以提供来校和报到指引，车票请通过铁路 12306 等官方渠道查询和办理。",
        [], [knowledge.enrollment]);
    }
    if (isTransfer && includes(input, ["选课", "预选", "补选"])) return courseAnswer(input, true);
    if (isTransfer && !includes(input, ["转专业", "换专业"])) {
      const onlyTiming = !includes(input, ["宿舍", "学费", "材料", "贷款", "军训", "几人间", "怎么报到"]);
      const summary = onlyTiming
        ? "学校迎新报道显示，2026 年普通专升本新生集中报到为 8 月 26 日。学校在这篇报道中称其为 2024 级普通专升本。"
        : "专升本有独立入学须知。请按录取通知书及专升本须知核对所问事项，普通本科的办理口径可能不同。";
      return result("transfer-admission", onlyTiming ? "answer" : "partial", "普通专升本入学",
        summary, ["个人到校时间和办理事项以本人的录取通知书及专升本须知为准。"], [
          { title: "2026 年普通专升本新生入学须知", url: "https://zsb.zcst.edu.cn/2026/0601/c4470a192233/page.htm", detail: "学校招生网 · 专升本专用" },
          { title: "学校 2026 年迎新报道", url: knowledge.schoolNews, detail: "学校官网 · 实际报到日期" }
        ]);
    }

    const followup = previousTopic === "course-time" &&
      knowledge.departments.some(group => collegeMatches(input, group)) &&
      !includes(input, ["住宿", "宿舍", "新生群", "转专业", "报到", "学费", "招生", "培养"]);
    const matches = index.map(({ entry, aliases }) => {
      const hit = aliases.filter(alias => input.includes(alias));
      return { entry, score: Math.max(0, ...hit.map(alias => alias.length)) * 4 +
        (hit.length > 1 ? 1 : 0) };
    }).sort((a, b) => b.score - a.score);
    const top = matches[0];
    if (followup || (top.score && top.entry.id === "course-time")) return courseAnswer(input, false);
    if (top.score && !(top.entry.id === "motto" && input.includes("校风") && !input.includes("校训"))) {
      return brief(top.entry);
    }
    return result("outside", "unavailable", "资料暂未覆盖",
      "我在目前收录的迎新资料中没找到可以核对的答案。",
      ["可试着补充你要办理的事项、学院或入学类型。涉及个人安排时，请通过官方通知核实。"],
      [knowledge.enrollment]);
  }

  const api = { respond };
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.ZhuxiaokeAssistant = api;
})(globalThis);


