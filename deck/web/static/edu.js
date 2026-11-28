/* 教育域共享工具：请求、转义、聊天 SSE、导航。 */
const CME = (() => {
  const $ = (sel, el = document) => el.querySelector(sel);
  const $$ = (sel, el = document) => Array.from(el.querySelectorAll(sel));

  async function api(path, options = {}) {
    const opts = { credentials: "same-origin", ...options };
    opts.headers = { "Content-Type": "application/json", ...(options.headers || {}) };
    if (opts.body && typeof opts.body !== "string") opts.body = JSON.stringify(opts.body);
    const resp = await fetch(path, opts);
    if (resp.status === 401 && !options.noRedirect) {
      location.href = "/login";
      throw new Error("未登录");
    }
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) {
      const msg = data.detail || data.error || data.message || `请求失败（${resp.status}）`;
      const err = new Error(typeof msg === "string" ? msg : JSON.stringify(msg));
      err.status = resp.status;
      throw err;
    }
    return data;
  }

  function md(text) {
    let clean = String(text || "").replace(/<\s*\/?\s*(tool_[a-zA-Z_]+|tool_call|tool_result)[^>]*>/gi, "");
    const math = [];
    clean = clean.replace(/\\\[([\s\S]+?)\\\]|\\\(([\s\S]+?)\\\)|\$\$([\s\S]+?)\$\$/g, (match) => {
      math.push(match);
      return `@@MATH${math.length - 1}@@`;
    });
    const parts = clean.split(/```/);
    let html = "";
    parts.forEach((part, index) => {
      if (index % 2 === 1) {
        const body = part.replace(/^[a-zA-Z0-9_+-]*\n/, "");
        html += `<pre style="white-space:pre-wrap;background:#0f172a;color:#e2e8f0;padding:10px;border-radius:8px">${esc(body)}</pre>`;
      } else {
        let chunk = esc(part);
        chunk = chunk.replace(/`([^`]+)`/g, "<code>$1</code>");
        chunk = chunk.replace(/\*\*([^*]+)\*\*/g, "<b>$1</b>");
        chunk = chunk.replace(/^## (.+)$/gm, "<h3>$1</h3>");
        html += chunk.replace(/\n/g, "<br>");
      }
    });
    return html.replace(/@@MATH(\d+)@@/g, (_, index) => math[Number(index)] || "");
  }

  function mathify(text) {
    let s = String(text == null ? "" : text);
    try {
      // 把 (101101)_2 这类纯文本进制写法包成 MathJax 行内公式
      s = s.replace(/(\([A-Za-z0-9]+\s*\))_\{?(\d+)\}?/g,
        (_, num, base) => `\\(${num}_{${base}}\\)`);
      // 不用 lookbehind，兼容旧浏览器/WebView
      s = s.replace(/(^|[^A-Za-z0-9_])([0-9A-Fa-f]{2,})_\{?(\d+)\}?(?![A-Za-z0-9_])/g,
        (_, prefix, num, base) => `${prefix}\\(${num}_{${base}}\\)`);
    } catch (e) { /* 数学渲染失败时退回原文，不影响整页 */ }
    return s;
  }

  function typeset(el, tries = 0) {
    if (window.MathJax && window.MathJax.typesetPromise) {
      const run = () => {
        try { window.MathJax.typesetPromise(el ? [el] : undefined).catch(() => {}); }
        catch (e) { /* 渲染失败不影响正文 */ }
      };
      const startup = window.MathJax.startup && window.MathJax.startup.promise;
      if (startup) {
        startup.then(run).catch(run);
        // 有些页面在 MathJax 启动完成前就填了 DOM，补一次延迟渲染
        setTimeout(run, 800);
      } else setTimeout(run, 500);
      return;
    }
    if (tries < 40) setTimeout(() => typeset(el, tries + 1), 500);
  }

  function esc(text) {
    return String(text == null ? "" : text)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  function setMsg(el, text, ok = false) {
    el.textContent = text || "";
    el.className = ok ? "muted" : "login-hint";
  }

  async function ensureSession() {
    let sid = sessionStorage.getItem("edu_session");
    if (sid) return sid;
    const data = await api("/api/sessions", { method: "POST", body: {} });
    sid = data.session.id;
    sessionStorage.setItem("edu_session", sid);
    return sid;
  }

  async function chat(message, exerciseId, handlers = {}) {
    const sessionId = await ensureSession();
    const resp = await fetch("/api/chat", {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        session_id: sessionId,
        message,
        edu_role: "tutor",
        edu_context: exerciseId ? { exercise_id: Number(exerciseId) } : {},
      }),
    });
    if (resp.status === 401) { location.href = "/login"; return; }
    if (!resp.ok) {
      const data = await resp.json().catch(() => ({}));
      throw new Error(data.detail || `请求失败（${resp.status}）`);
    }
    const reader = resp.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const blocks = buffer.split("\n\n");
      buffer = blocks.pop();
      for (const block of blocks) {
        for (const line of block.split("\n")) {
          if (!line.startsWith("data: ")) continue;
          try {
            const event = JSON.parse(line.slice(6));
            handlers.onEvent?.(event);
          } catch (err) { /* 忽略半包 */ }
        }
      }
    }
  }

  function toast(message) {
    const el = document.createElement("div");
    el.textContent = message;
    el.style.cssText = "position:fixed;left:50%;bottom:24px;transform:translateX(-50%);" +
      "background:#1f2a37;color:#fff;padding:8px 14px;border-radius:999px;z-index:99;font-size:13px";
    document.body.appendChild(el);
    setTimeout(() => el.remove(), 2600);
  }

  return { $, $$, api, esc, setMsg, chat, toast, ensureSession, md, typeset, mathify };
})();
