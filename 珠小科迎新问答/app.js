"use strict";

const log = document.querySelector("#content");
const conversation = document.querySelector("#conversation");
const question = document.querySelector("#question");
const composer = document.querySelector("#composer");
const suggestions = document.querySelector("#suggestions");
const reset = document.querySelector("#reset");
let previousTopic = "";

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function message(role, text) {
  const article = element("article", null, "message " + role);
  article.append(element("p", role === "human" ? "你" : "珠小科", "speaker"));
  const bubble = element("div", null, "bubble");
  bubble.append(element("p", text));
  article.append(bubble);
  log.append(article);
  return { article, bubble };
}

function start() {
  log.replaceChildren();
  previousTopic = "";
  reset.disabled = true;
  suggestions.hidden = false;
  message("assistant", "你好，我是珠小科。报到、宿舍、军训、选课和奖助贷，都可以问我。");
  conversation.scrollTop = 0;
}

function send(value) {
  const text = value.trim();
  if (!text) return;
  message("human", text);
  const reply = ZhuxiaokeAssistant.respond(text, previousTopic);
  previousTopic = reply.id;
  const { article, bubble } = message("assistant", reply.summary);
  if (reply.state !== "answer") {
    bubble.prepend(element("p", reply.state === "partial" ? "部分信息待核实" : "资料范围外", "notice"));
  }
  if (reply.details.length) {
    const list = element("ul");
    for (const line of reply.details) list.append(element("li", line));
    bubble.append(list);
  }
  if (reply.sources.length) {
    const sources = element("div", null, "answer-sources");
    sources.append(element("p", "资料出处"));
    for (const source of reply.sources) {
      const link = element("a", source.title);
      link.href = source.url;
      link.target = "_blank";
      link.rel = "noopener";
      link.append(element("small", source.detail));
      sources.append(link);
    }
    bubble.append(sources);
  }
  question.value = "";
  suggestions.hidden = true;
  reset.disabled = false;
  if (conversation.scrollHeight > conversation.clientHeight) {
    conversation.scrollTop = Math.min(article.offsetTop - 12, conversation.scrollHeight - conversation.clientHeight);
  } else {
    article.scrollIntoView({ block: "nearest" });
  }
}

composer.addEventListener("submit", event => {
  event.preventDefault();
  send(question.value);
});
for (const button of suggestions.querySelectorAll("button")) {
  button.addEventListener("click", () => send(button.textContent));
}
reset.addEventListener("click", () => {
  question.value = "";
  start();
  question.focus();
});

start();


const linkedTopics = {
  materials: "报到当天要带哪些材料？",
  dorm: "宿舍是几人间，有没有空调？",
  course: "选课系统什么时候开放？"
};
const topic = new URLSearchParams(location.search).get("topic");
if (Object.hasOwn(linkedTopics, topic)) send(linkedTopics[topic]);

