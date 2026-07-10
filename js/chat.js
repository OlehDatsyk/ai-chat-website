/**
 * chat.js
 * =======
 * Main application controller: conversation state, REST calls, SSE
 * streaming consumption, and all DOM/event wiring for the chat UI.
 *
 * Organized as a single IIFE with a small internal `state` object rather
 * than a framework — this is intentionally dependency-free vanilla JS.
 */
(function () {
  "use strict";

  const CONFIG = window.__APP_CONFIG__ || { apiBase: "/api" };
  const API_BASE = CONFIG.apiBase || "/api";

  // ---------------------------------------------------------------------
  // DOM references
  // ---------------------------------------------------------------------
  const el = {
    app: document.getElementById("app"),
    sidebar: document.getElementById("sidebar"),
    newChatBtn: document.getElementById("newChatBtn"),
    sidebarToggleBtn: document.getElementById("sidebarToggleBtn"),
    mobileSidebarToggle: document.getElementById("mobileSidebarToggle"),
    mobileSidebarBackdrop: document.getElementById("mobileSidebarBackdrop"),
    conversationSearch: document.getElementById("conversationSearch"),
    conversationList: document.getElementById("conversationList"),
    conversationListEmpty: document.getElementById("conversationListEmpty"),
    themeToggleBtn: document.getElementById("themeToggleBtn"),
    keyboardShortcutsBtn: document.getElementById("keyboardShortcutsBtn"),

    conversationTitle: document.getElementById("conversationTitle"),
    renameBtn: document.getElementById("renameBtn"),
    modelSelect: document.getElementById("modelSelect"),
    temperatureSlider: document.getElementById("temperatureSlider"),
    temperatureValue: document.getElementById("temperatureValue"),
    clearBtn: document.getElementById("clearBtn"),

    messageList: document.getElementById("messageList"),
    emptyState: document.getElementById("emptyState"),
    scrollToBottomBtn: document.getElementById("scrollToBottomBtn"),

    stopGenerationRow: document.getElementById("stopGenerationRow"),
    stopGenerationBtn: document.getElementById("stopGenerationBtn"),
    messageInput: document.getElementById("messageInput"),
    sendBtn: document.getElementById("sendBtn"),
    charCount: document.getElementById("charCount"),

    messageTemplate: document.getElementById("messageTemplate"),
    toastContainer: document.getElementById("toastContainer"),
    loadingOverlay: document.getElementById("loadingOverlay"),

    renameModal: document.getElementById("renameModal"),
    renameInput: document.getElementById("renameInput"),
    renameCancelBtn: document.getElementById("renameCancelBtn"),
    renameConfirmBtn: document.getElementById("renameConfirmBtn"),

    deleteModal: document.getElementById("deleteModal"),
    deleteCancelBtn: document.getElementById("deleteCancelBtn"),
    deleteConfirmBtn: document.getElementById("deleteConfirmBtn"),

    clearModal: document.getElementById("clearModal"),
    clearCancelBtn: document.getElementById("clearCancelBtn"),
    clearConfirmBtn: document.getElementById("clearConfirmBtn"),

    shortcutsModal: document.getElementById("shortcutsModal"),
    shortcutsCloseBtn: document.getElementById("shortcutsCloseBtn"),
  };

  // ---------------------------------------------------------------------
  // State
  // ---------------------------------------------------------------------
  const state = {
    conversations: [],
    currentConversationId: null,
    currentStreamId: null,
    isStreaming: false,
    pendingDeleteId: null,
    abortController: null,
  };

  // ---------------------------------------------------------------------
  // Toasts
  // ---------------------------------------------------------------------
  function showToast(message, type = "info", timeout = 4500) {
    const toast = document.createElement("div");
    toast.className = `toast toast-${type}`;
    toast.innerHTML = `<span>${MarkdownRenderer.escapeHtml(message)}</span><button class="toast-close" aria-label="Dismiss">&times;</button>`;
    toast.querySelector(".toast-close").addEventListener("click", () => toast.remove());
    el.toastContainer.appendChild(toast);
    if (timeout) setTimeout(() => toast.remove(), timeout);
  }

  // ---------------------------------------------------------------------
  // API helpers
  // ---------------------------------------------------------------------
  async function apiFetch(path, options = {}) {
    const res = await fetch(`${API_BASE}${path}`, {
      headers: { "Content-Type": "application/json" },
      ...options,
    });
    let json = null;
    try {
      json = await res.json();
    } catch (e) {
      /* non-JSON response */
    }
    if (!res.ok) {
      const message = (json && json.message) || `Request failed (${res.status})`;
      throw new Error(message);
    }
    return json;
  }

  // ---------------------------------------------------------------------
  // Sidebar / conversation list
  // ---------------------------------------------------------------------
  async function loadConversations() {
    try {
      const { data } = await apiFetch("/conversations");
      state.conversations = data || [];
      renderConversationList();
    } catch (err) {
      showToast(`Could not load conversations: ${err.message}`, "error");
    }
  }

  function renderConversationList(filter = "") {
    const items = state.conversations.filter((c) =>
      c.title.toLowerCase().includes(filter.toLowerCase())
    );
    el.conversationList.querySelectorAll(".conversation-item").forEach((n) => n.remove());
    el.conversationListEmpty.hidden = items.length > 0;

    items.forEach((conv) => {
      const item = document.createElement("div");
      item.className = "conversation-item" + (conv.id === state.currentConversationId ? " active" : "");
      item.dataset.id = conv.id;
      item.innerHTML = `
        <span class="conv-title">${MarkdownRenderer.escapeHtml(conv.title)}</span>
        <span class="conv-actions">
          <button class="conv-rename-btn" title="Rename" aria-label="Rename">
            <svg viewBox="0 0 24 24" class="icon" aria-hidden="true"><path d="M12 20h9M16.5 3.5a2.12 2.12 0 013 3L7 19l-4 1 1-4L16.5 3.5z" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>
          </button>
          <button class="conv-delete-btn" title="Delete" aria-label="Delete">
            <svg viewBox="0 0 24 24" class="icon" aria-hidden="true"><path d="M3 6h18M8 6V4a2 2 0 012-2h4a2 2 0 012 2v2m3 0v14a2 2 0 01-2 2H7a2 2 0 01-2-2V6h14z" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>
          </button>
        </span>`;
      item.addEventListener("click", (e) => {
        if (e.target.closest(".conv-actions")) return;
        selectConversation(conv.id);
      });
      item.querySelector(".conv-rename-btn").addEventListener("click", (e) => {
        e.stopPropagation();
        openRenameModal(conv.id, conv.title);
      });
      item.querySelector(".conv-delete-btn").addEventListener("click", (e) => {
        e.stopPropagation();
        openDeleteModal(conv.id);
      });
      el.conversationList.appendChild(item);
    });
  }

  el.conversationSearch.addEventListener("input", (e) => renderConversationList(e.target.value));

  // ---------------------------------------------------------------------
  // Conversation selection / creation
  // ---------------------------------------------------------------------
  async function selectConversation(id) {
    if (state.isStreaming) {
      showToast("Please wait for the current response to finish.", "warning");
      return;
    }
    state.currentConversationId = id;
    setLoading(true);
    try {
      const { data } = await apiFetch(`/conversations/${id}`);
      renderConversation(data);
      renderConversationList(el.conversationSearch.value);
      closeMobileSidebar();
    } catch (err) {
      showToast(`Could not open conversation: ${err.message}`, "error");
    } finally {
      setLoading(false);
    }
  }

  function startNewChat() {
    state.currentConversationId = null;
    el.messageList.querySelectorAll(".message").forEach((n) => n.remove());
    el.emptyState.hidden = false;
    el.conversationTitle.textContent = "New chat";
    renderConversationList(el.conversationSearch.value);
    el.messageInput.focus();
    closeMobileSidebar();
  }

  function renderConversation(conv) {
    el.messageList.querySelectorAll(".message").forEach((n) => n.remove());
    el.conversationTitle.textContent = conv.title;
    el.temperatureSlider.value = conv.temperature;
    el.temperatureValue.textContent = conv.temperature;

    if (!conv.messages.length) {
      el.emptyState.hidden = false;
      return;
    }
    el.emptyState.hidden = true;
    conv.messages.forEach((m) => {
      appendMessage(m.role, m.content, {
        tokens: m.tokens,
        elapsedMs: m.elapsed_ms,
        error: m.error,
        finalize: true,
      });
    });
    scrollToBottom(true);
  }

  // ---------------------------------------------------------------------
  // Message rendering
  // ---------------------------------------------------------------------
  function formatTime(date = new Date()) {
    return date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  }

  function appendMessage(role, content, opts = {}) {
    el.emptyState.hidden = true;
    const frag = el.messageTemplate.content.cloneNode(true);
    const article = frag.querySelector(".message");
    article.dataset.role = role;
    if (opts.error) article.classList.add("error");

    article.querySelector(".message-author").textContent = role === "user" ? "You" : "AI Assistant";
    article.querySelector(".message-time").textContent = formatTime();

    const contentEl = article.querySelector(".message-content");
    if (opts.error) {
      contentEl.textContent = content;
    } else {
      contentEl.innerHTML = MarkdownRenderer.render(content);
      contentEl.dataset.raw = content;
    }

    const statsEl = article.querySelector(".message-stats");
    updateStats(statsEl, opts.tokens, opts.elapsedMs);

    const regenBtn = article.querySelector(".regenerate-btn");
    const retryBtn = article.querySelector(".retry-btn");
    const copyBtn = article.querySelector(".copy-btn");

    if (role === "user") {
      regenBtn.remove();
    } else {
      regenBtn.addEventListener("click", () => regenerateResponse());
    }

    if (opts.error) {
      retryBtn.hidden = false;
      retryBtn.addEventListener("click", () => retryLastMessage());
    } else {
      retryBtn.remove();
    }

    copyBtn.addEventListener("click", () => copyMessageText(contentEl, copyBtn));

    el.messageList.appendChild(frag);
    wireCodeCopyButtons(el.messageList.lastElementChild);
    return el.messageList.lastElementChild;
  }

  function updateStats(statsEl, tokens, elapsedMs) {
    const parts = [];
    if (typeof tokens === "number") parts.push(`${tokens} tokens`);
    if (typeof elapsedMs === "number") parts.push(`${(elapsedMs / 1000).toFixed(2)}s`);
    statsEl.textContent = parts.join(" · ");
  }

  function wireCodeCopyButtons(container) {
    container.querySelectorAll(".code-block-copy-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const code = decodeURIComponent(btn.dataset.code || "");
        navigator.clipboard
          .writeText(code)
          .then(() => {
            const original = btn.textContent;
            btn.textContent = "Copied!";
            setTimeout(() => (btn.textContent = original), 1500);
          })
          .catch(() => showToast("Could not copy to clipboard.", "error"));
      });
    });
  }

  function copyMessageText(contentEl, btn) {
    const text = contentEl.innerText;
    navigator.clipboard
      .writeText(text)
      .then(() => {
        btn.classList.add("copied");
        setTimeout(() => btn.classList.remove("copied"), 1200);
      })
      .catch(() => showToast("Could not copy to clipboard.", "error"));
  }

  // ---------------------------------------------------------------------
  // Scrolling
  // ---------------------------------------------------------------------
  function isNearBottom() {
    const { scrollTop, scrollHeight, clientHeight } = el.messageList;
    return scrollHeight - (scrollTop + clientHeight) < 120;
  }

  function scrollToBottom(force = false) {
    if (force || isNearBottom()) {
      el.messageList.scrollTop = el.messageList.scrollHeight;
    }
  }

  el.messageList.addEventListener("scroll", () => {
    el.scrollToBottomBtn.hidden = isNearBottom();
  });
  el.scrollToBottomBtn.addEventListener("click", () => scrollToBottom(true));

  // ---------------------------------------------------------------------
  // Sending messages / SSE streaming
  // ---------------------------------------------------------------------
  function setStreamingUI(streaming) {
    state.isStreaming = streaming;
    el.sendBtn.disabled = streaming || el.messageInput.value.trim().length === 0;
    el.stopGenerationRow.hidden = !streaming;
    el.messageInput.disabled = streaming;
  }

  async function sendMessage(text) {
    const message = text != null ? text : el.messageInput.value.trim();
    if (!message || state.isStreaming) return;

    el.messageInput.value = "";
    autoResizeTextarea();
    updateCharCount();

    appendMessage("user", message, { finalize: true });
    scrollToBottom(true);

    const assistantNode = appendMessage("assistant", "", { finalize: false });
    assistantNode.classList.add("streaming");
    const contentEl = assistantNode.querySelector(".message-content");
    const statsEl = assistantNode.querySelector(".message-stats");

    setStreamingUI(true);

    try {
      const response = await fetch(`${API_BASE}/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          conversation_id: state.currentConversationId,
          message,
        }),
      });

      if (!response.ok || !response.body) {
        const errJson = await response.json().catch(() => ({}));
        throw new Error(errJson.message || `Request failed (${response.status})`);
      }

      const newConversationId = response.headers.get("X-Conversation-Id");
      const streamId = response.headers.get("X-Stream-Id");
      if (newConversationId && !state.currentConversationId) {
        state.currentConversationId = newConversationId;
      }
      state.currentStreamId = streamId;

      await consumeSSEStream(response.body, {
        onDelta: (chunk) => {
          contentEl.dataset.raw = (contentEl.dataset.raw || "") + chunk;
          contentEl.innerHTML = MarkdownRenderer.render(contentEl.dataset.raw);
          wireCodeCopyButtons(assistantNode);
          scrollToBottom();
        },
        onDone: async (payload) => {
          assistantNode.classList.remove("streaming");
          updateStats(statsEl, payload.usage ? payload.usage.output_tokens : null, payload.elapsed_ms);
          if (payload.stopped) {
            showToast("Generation stopped.", "info", 2500);
          }
          await refreshServerRenderedMarkdown(contentEl);
          wireCodeCopyButtons(assistantNode);
          await loadConversations();
        },
        onError: (message) => {
          assistantNode.classList.remove("streaming");
          assistantNode.classList.add("error");
          contentEl.textContent = message || "Something went wrong while generating a response.";
          const retryBtn = assistantNode.querySelector(".retry-btn");
          if (retryBtn) {
            retryBtn.hidden = false;
            retryBtn.addEventListener("click", () => retryLastMessage());
          }
          showToast(message || "Generation failed.", "error");
        },
      });
    } catch (err) {
      assistantNode.classList.remove("streaming");
      assistantNode.classList.add("error");
      contentEl.textContent = err.message || "Network error. Please try again.";
      showToast(err.message || "Network error.", "error");
    } finally {
      setStreamingUI(false);
      state.currentStreamId = null;
    }
  }

  /** Parses a `text/event-stream` ReadableStream into { onDelta, onDone, onError } callbacks. */
  async function consumeSSEStream(body, handlers) {
    const reader = body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      const events = buffer.split("\n\n");
      buffer = events.pop(); // last (possibly incomplete) chunk stays in buffer

      for (const rawEvent of events) {
        if (!rawEvent.trim()) continue;
        const lines = rawEvent.split("\n");
        let eventName = "message";
        let dataStr = "";
        for (const line of lines) {
          if (line.startsWith("event:")) eventName = line.slice(6).trim();
          else if (line.startsWith("data:")) dataStr += line.slice(5).trim();
        }
        let data = {};
        try {
          data = dataStr ? JSON.parse(dataStr) : {};
        } catch (e) {
          continue;
        }

        if (eventName === "delta" && handlers.onDelta) handlers.onDelta(data.content || "");
        else if (eventName === "done" && handlers.onDone) await handlers.onDone(data);
        else if (eventName === "error" && handlers.onError) handlers.onError(data.message);
        else if (eventName === "close") return;
      }
    }
  }

  async function refreshServerRenderedMarkdown(contentEl) {
    const raw = contentEl.dataset.raw || "";
    if (!raw.trim()) return;
    try {
      const { data } = await apiFetch("/render_markdown", {
        method: "POST",
        body: JSON.stringify({ text: raw }),
      });
      if (data && typeof data.html === "string") {
        contentEl.innerHTML = data.html;
      }
    } catch (err) {
      // Non-fatal — the client-rendered markdown remains displayed.
      console.warn("Server-side markdown render failed, keeping client render.", err);
    }
  }

  async function stopGeneration() {
    if (!state.currentStreamId) return;
    try {
      await apiFetch("/chat/stop", {
        method: "POST",
        body: JSON.stringify({ stream_id: state.currentStreamId }),
      });
    } catch (err) {
      showToast(`Could not stop generation: ${err.message}`, "error");
    }
  }

  async function regenerateResponse() {
    if (!state.currentConversationId || state.isStreaming) return;

    // Remove the last assistant message node from the DOM.
    const nodes = el.messageList.querySelectorAll(".message");
    if (nodes.length && nodes[nodes.length - 1].dataset.role === "assistant") {
      nodes[nodes.length - 1].remove();
    }

    const assistantNode = appendMessage("assistant", "", { finalize: false });
    assistantNode.classList.add("streaming");
    const contentEl = assistantNode.querySelector(".message-content");
    const statsEl = assistantNode.querySelector(".message-stats");

    setStreamingUI(true);
    try {
      const response = await fetch(`${API_BASE}/chat/regenerate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ conversation_id: state.currentConversationId }),
      });
      if (!response.ok || !response.body) {
        const errJson = await response.json().catch(() => ({}));
        throw new Error(errJson.message || `Request failed (${response.status})`);
      }
      state.currentStreamId = response.headers.get("X-Stream-Id");

      await consumeSSEStream(response.body, {
        onDelta: (chunk) => {
          contentEl.dataset.raw = (contentEl.dataset.raw || "") + chunk;
          contentEl.innerHTML = MarkdownRenderer.render(contentEl.dataset.raw);
          wireCodeCopyButtons(assistantNode);
          scrollToBottom();
        },
        onDone: async (payload) => {
          assistantNode.classList.remove("streaming");
          updateStats(statsEl, payload.usage ? payload.usage.output_tokens : null, payload.elapsed_ms);
          await refreshServerRenderedMarkdown(contentEl);
          wireCodeCopyButtons(assistantNode);
          await loadConversations();
        },
        onError: (message) => {
          assistantNode.classList.remove("streaming");
          assistantNode.classList.add("error");
          contentEl.textContent = message || "Something went wrong while generating a response.";
          showToast(message || "Regeneration failed.", "error");
        },
      });
    } catch (err) {
      assistantNode.classList.remove("streaming");
      assistantNode.classList.add("error");
      contentEl.textContent = err.message || "Network error. Please try again.";
      showToast(err.message || "Network error.", "error");
    } finally {
      setStreamingUI(false);
      state.currentStreamId = null;
    }
  }

  function retryLastMessage() {
    // Remove the failed assistant bubble, then regenerate.
    const nodes = el.messageList.querySelectorAll(".message.error");
    nodes.forEach((n) => n.remove());
    regenerateResponse();
  }

  // ---------------------------------------------------------------------
  // Composer (textarea) behavior
  // ---------------------------------------------------------------------
  function autoResizeTextarea() {
    el.messageInput.style.height = "auto";
    el.messageInput.style.height = Math.min(el.messageInput.scrollHeight, 200) + "px";
  }

  function updateCharCount() {
    const len = el.messageInput.value.length;
    el.charCount.textContent = len;
    el.sendBtn.disabled = state.isStreaming || len === 0;
  }

  el.messageInput.addEventListener("input", () => {
    autoResizeTextarea();
    updateCharCount();
  });

  el.messageInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  });

  el.sendBtn.addEventListener("click", () => sendMessage());
  el.stopGenerationBtn.addEventListener("click", stopGeneration);

  el.messageList.addEventListener("click", (e) => {
    const card = e.target.closest(".suggestion-card");
    if (card) sendMessage(card.dataset.prompt);
  });

  // ---------------------------------------------------------------------
  // Header controls: new chat, rename, clear, model/temperature
  // ---------------------------------------------------------------------
  el.newChatBtn.addEventListener("click", startNewChat);

  el.renameBtn.addEventListener("click", () => {
    if (!state.currentConversationId) return;
    openRenameModal(state.currentConversationId, el.conversationTitle.textContent);
  });

  el.temperatureSlider.addEventListener("input", () => {
    el.temperatureValue.textContent = el.temperatureSlider.value;
  });

  el.clearBtn.addEventListener("click", () => {
    if (!state.currentConversationId) {
      showToast("No conversation to clear.", "info", 2000);
      return;
    }
    el.clearModal.hidden = false;
  });
  el.clearCancelBtn.addEventListener("click", () => (el.clearModal.hidden = true));
  el.clearConfirmBtn.addEventListener("click", async () => {
    try {
      await apiFetch(`/conversations/${state.currentConversationId}/clear`, { method: "POST" });
      el.messageList.querySelectorAll(".message").forEach((n) => n.remove());
      el.emptyState.hidden = false;
      showToast("Conversation cleared.", "success", 2000);
      await loadConversations();
    } catch (err) {
      showToast(`Could not clear conversation: ${err.message}`, "error");
    } finally {
      el.clearModal.hidden = true;
    }
  });

  // ---------------------------------------------------------------------
  // Rename modal
  // ---------------------------------------------------------------------
  let renameTargetId = null;
  function openRenameModal(id, currentTitle) {
    renameTargetId = id;
    el.renameInput.value = currentTitle;
    el.renameModal.hidden = false;
    el.renameInput.focus();
    el.renameInput.select();
  }
  el.renameCancelBtn.addEventListener("click", () => (el.renameModal.hidden = true));
  el.renameConfirmBtn.addEventListener("click", async () => {
    const title = el.renameInput.value.trim();
    if (!title || !renameTargetId) {
      el.renameModal.hidden = true;
      return;
    }
    try {
      await apiFetch(`/conversations/${renameTargetId}`, {
        method: "PUT",
        body: JSON.stringify({ title }),
      });
      if (renameTargetId === state.currentConversationId) {
        el.conversationTitle.textContent = title;
      }
      await loadConversations();
      showToast("Conversation renamed.", "success", 2000);
    } catch (err) {
      showToast(`Could not rename: ${err.message}`, "error");
    } finally {
      el.renameModal.hidden = true;
    }
  });
  el.renameInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter") el.renameConfirmBtn.click();
  });

  // Inline title editing (double-click to rename quickly)
  el.conversationTitle.addEventListener("dblclick", () => {
    if (state.currentConversationId) openRenameModal(state.currentConversationId, el.conversationTitle.textContent);
  });

  // ---------------------------------------------------------------------
  // Delete modal
  // ---------------------------------------------------------------------
  function openDeleteModal(id) {
    state.pendingDeleteId = id;
    el.deleteModal.hidden = false;
  }
  el.deleteCancelBtn.addEventListener("click", () => (el.deleteModal.hidden = true));
  el.deleteConfirmBtn.addEventListener("click", async () => {
    if (!state.pendingDeleteId) return;
    try {
      await apiFetch(`/conversations/${state.pendingDeleteId}`, { method: "DELETE" });
      if (state.pendingDeleteId === state.currentConversationId) {
        startNewChat();
      }
      await loadConversations();
      showToast("Conversation deleted.", "success", 2000);
    } catch (err) {
      showToast(`Could not delete: ${err.message}`, "error");
    } finally {
      el.deleteModal.hidden = true;
      state.pendingDeleteId = null;
    }
  });

  // ---------------------------------------------------------------------
  // Shortcuts modal
  // ---------------------------------------------------------------------
  el.keyboardShortcutsBtn.addEventListener("click", () => (el.shortcutsModal.hidden = false));
  el.shortcutsCloseBtn.addEventListener("click", () => (el.shortcutsModal.hidden = true));

  // ---------------------------------------------------------------------
  // Theme & sidebar toggles
  // ---------------------------------------------------------------------
  el.themeToggleBtn.addEventListener("click", () => ThemeManager.toggleTheme());

  el.sidebarToggleBtn.addEventListener("click", () => {
    el.app.classList.toggle("sidebar-collapsed");
  });

  function closeMobileSidebar() {
    el.app.classList.remove("mobile-sidebar-open");
  }
  el.mobileSidebarToggle.addEventListener("click", () => {
    el.app.classList.toggle("mobile-sidebar-open");
  });
  el.mobileSidebarBackdrop.addEventListener("click", closeMobileSidebar);

  // ---------------------------------------------------------------------
  // Global keyboard shortcuts
  // ---------------------------------------------------------------------
  document.addEventListener("keydown", (e) => {
    const ctrlOrCmd = e.ctrlKey || e.metaKey;

    if (ctrlOrCmd && e.shiftKey && e.key.toLowerCase() === "o") {
      e.preventDefault();
      startNewChat();
    } else if (ctrlOrCmd && e.shiftKey && e.key.toLowerCase() === "l") {
      e.preventDefault();
      ThemeManager.toggleTheme();
    } else if (ctrlOrCmd && e.key === "/") {
      e.preventDefault();
      el.shortcutsModal.hidden = false;
    } else if (ctrlOrCmd && e.key.toLowerCase() === "b") {
      e.preventDefault();
      el.app.classList.toggle("sidebar-collapsed");
    } else if (e.key === "Escape") {
      if (state.isStreaming) stopGeneration();
      [el.renameModal, el.deleteModal, el.clearModal, el.shortcutsModal].forEach((m) => (m.hidden = true));
    }
  });

  // ---------------------------------------------------------------------
  // Loading overlay
  // ---------------------------------------------------------------------
  function setLoading(isLoading) {
    el.loadingOverlay.hidden = !isLoading;
  }

  // ---------------------------------------------------------------------
  // Init
  // ---------------------------------------------------------------------
  async function init() {
    if (CONFIG.defaultModel) el.modelSelect.value = CONFIG.defaultModel;
    updateCharCount();
    await loadConversations();

    try {
      const health = await apiFetch("/health");
      if (health.data && health.data.status !== "ok") {
        showToast(
          "Server configuration warning: " + (health.data.problems || []).join(" "),
          "warning",
          8000
        );
      }
    } catch (e) {
      /* health check is best-effort */
    }
  }

  init();
})();
