/**
 * markdown.js
 * ===========
 * A dependency-free Markdown -> HTML renderer with basic syntax highlighting,
 * used for fast, live rendering of streaming assistant text on the client.
 *
 * This intentionally does NOT rely on any CDN/external library so the app
 * works fully offline. It supports the common subset of Markdown produced
 * by LLM responses: headings, bold/italic, inline code, fenced code blocks,
 * blockquotes, ordered/unordered lists, tables, links, images, and
 * horizontal rules.
 *
 * For the authoritative, richer rendering (server-side, backed by Python's
 * `markdown` + Pygments), see the `/api/render_markdown` endpoint in app.py -
 * chat.js swaps the client-rendered HTML for the server-rendered version
 * once a message finishes streaming.
 *
 * Exposes a single global: `window.MarkdownRenderer.render(text)`.
 */
(function (global) {
  "use strict";

  const escapeHtml = (str) =>
    str
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");

  // Links and images come from model replies, so only relative URLs and
  // http(s)/mailto are kept; javascript:, data: and the like become "#".
  // `url` is already escaped, so it holds no entity that could spell a scheme.
  const SAFE_SCHEMES = ["http", "https", "mailto"];
  const safeUrl = (url) => {
    const plain = url.replace(/[\u0000-\u0020\u007f]/g, "").toLowerCase();
    const scheme = /^([a-z][a-z0-9+.\-]*):/.exec(plain);
    return !scheme || SAFE_SCHEMES.includes(scheme[1]) ? url : "#";
  };

  // --- Minimal syntax highlighter -----------------------------------------
  // Token-based, regex-driven highlighter covering common languages well
  // enough for readability (not a full grammar). Emits Pygments-compatible
  // class names (`.codehilite .k`, `.codehilite .s`, etc.) so the same CSS
  // theme applies to both client- and server-rendered code blocks.
  const KEYWORDS = {
    python: "def class return import from as if elif else for while try except finally with in is not and or None True False lambda yield break continue pass raise global nonlocal async await self",
    javascript: "function return const let var if else for while try catch finally class extends new import export from as default async await typeof instanceof in of null undefined true false break continue switch case this super yield",
    typescript: "function return const let var if else for while try catch finally class extends new import export from as default async await typeof instanceof in of null undefined true false break continue switch case this super yield interface type implements public private protected readonly enum",
    java: "public private protected class static void int String boolean double float long new return if else for while try catch finally import package extends implements this super null true false break continue switch case interface enum",
    bash: "if then else fi for do done while function return export echo cd ls cat grep sed awk local case esac",
    json: "true false null",
    css: "important inherit none auto",
    html: "",
    sql: "SELECT FROM WHERE JOIN INNER LEFT RIGHT OUTER ON GROUP BY ORDER HAVING INSERT INTO VALUES UPDATE SET DELETE CREATE TABLE ALTER DROP AND OR NOT NULL AS DISTINCT LIMIT",
  };

  function highlight(code, lang) {
    const language = (lang || "").toLowerCase().replace(/^lang-/, "");
    let out = escapeHtml(code);

    // Strings
    out = out.replace(/(&quot;.*?&quot;|&#39;.*?&#39;|`[^`]*`)/g, '<span class="s">$1</span>');
    // Comments
    if (["python", "bash", "yaml", "ruby"].includes(language)) {
      out = out.replace(/(#.*$)/gm, '<span class="c1">$1</span>');
    } else if (["javascript", "typescript", "java", "c", "cpp", "css", "go", "rust"].includes(language)) {
      out = out.replace(/(\/\/.*$)/gm, '<span class="c1">$1</span>');
      out = out.replace(/(\/\*[\s\S]*?\*\/)/g, '<span class="c1">$1</span>');
    }
    // Numbers
    out = out.replace(/\b(\d+\.?\d*)\b/g, '<span class="mi">$1</span>');
    // Keywords
    const kwList = KEYWORDS[language];
    if (kwList) {
      const escaped = kwList.split(/\s+/).filter(Boolean).map((k) => k.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
      if (escaped.length) {
        const re = new RegExp(`\\b(${escaped.join("|")})\\b`, "g");
        out = out.replace(re, '<span class="k">$1</span>');
      }
    }
    // Function calls: identifier(
    out = out.replace(/\b([A-Za-z_][A-Za-z0-9_]*)(?=\()/g, '<span class="nf">$1</span>');

    return out;
  }

  // --- Inline rendering -----------------------------------------------------
  function renderInline(text) {
    // Code spans and the tags made for links and images are set aside
    // before emphasis runs, so `__init__`, snake_case names and URLs with
    // underscores (or target="_blank") are not turned into <em>/<strong>.
    const held = [];
    const hold = (html) => `\u0000${held.push(html) - 1}\u0000`;

    let out = escapeHtml(text.replace(/\u0000/g, ""));

    // Inline code
    out = out.replace(/`([^`]+)`/g, (_, code) => hold(`<code>${code}</code>`));
    // Images: ![alt](src)
    out = out.replace(
      /!\[([^\]]*)\]\(([^)\s]+)(?:\s+&quot;[^&]*&quot;)?\)/g,
      (_, alt, src) => hold(`<img src="${safeUrl(src)}" alt="${alt}" loading="lazy" />`)
    );
    // Links: [text](href) - the text may still carry emphasis
    out = out.replace(
      /\[([^\]]+)\]\(([^)\s]+)\)/g,
      (_, label, href) => hold(`<a href="${safeUrl(href)}" target="_blank" rel="noopener noreferrer">`) + label + hold("</a>")
    );
    // Bold+italic
    out = out.replace(/\*\*\*([^*]+)\*\*\*/g, "<strong><em>$1</em></strong>");
    // Bold
    out = out.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
    out = out.replace(/(?<!\w)__([^_]+)__(?!\w)/g, "<strong>$1</strong>");
    // Italic (not across spaces, as in a * b * c; underscores inside a word,
    // as in snake_case, are left alone)
    out = out.replace(/(?<!\*)\*(?![\s*])([^*\n]*?[^\s*])\*(?!\*)/g, "<em>$1</em>");
    out = out.replace(/(?<![\w_])_([^_\n]+)_(?![\w_])/g, "<em>$1</em>");
    // Strikethrough
    out = out.replace(/~~([^~]+)~~/g, "<del>$1</del>");

    return out.replace(/\u0000(\d+)\u0000/g, (_, i) => held[Number(i)]);
  }

  function renderTable(lines) {
    const rows = lines.map((line) =>
      line
        .trim()
        .replace(/^\||\|$/g, "")
        .split("|")
        .map((cell) => cell.trim())
    );
    const [header, separator, ...body] = rows;
    if (!separator || !/^:?-+:?$/.test(separator[0] || "")) return null;

    let html = "<table><thead><tr>";
    header.forEach((cell) => (html += `<th>${renderInline(cell)}</th>`));
    html += "</tr></thead><tbody>";
    body.forEach((row) => {
      html += "<tr>";
      row.forEach((cell) => (html += `<td>${renderInline(cell)}</td>`));
      html += "</tr>";
    });
    html += "</tbody></table>";
    return html;
  }

  function render(markdownText) {
    if (!markdownText) return "";

    const lines = markdownText.replace(/\r\n/g, "\n").split("\n");
    const htmlParts = [];

    let i = 0;
    let listStack = null; // { type: 'ul'|'ol', html: [] }

    const flushList = () => {
      if (listStack) {
        htmlParts.push(`<${listStack.type}>${listStack.items.join("")}</${listStack.type}>`);
        listStack = null;
      }
    };

    while (i < lines.length) {
      const line = lines[i];

      // Fenced code block
      const fenceMatch = line.match(/^```(\S*)\s*$/);
      if (fenceMatch) {
        flushList();
        const lang = fenceMatch[1] || "text";
        const codeLines = [];
        i++;
        while (i < lines.length && !/^```\s*$/.test(lines[i])) {
          codeLines.push(lines[i]);
          i++;
        }
        i++; // skip closing fence
        const code = codeLines.join("\n");
        htmlParts.push(
          `<div class="code-block-wrapper">` +
            `<div class="code-block-header"><span>${escapeHtml(lang || "text")}</span>` +
            `<button class="code-block-copy-btn" type="button" data-code="${encodeURIComponent(code)}">Copy</button></div>` +
            `<div class="codehilite"><pre><code>${highlight(code, lang)}</code></pre></div>` +
            `</div>`
        );
        continue;
      }

      // Table
      if (/^\|.*\|$/.test(line.trim()) && lines[i + 1] && /^\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?$/.test(lines[i + 1].trim())) {
        flushList();
        const tableLines = [line];
        let j = i + 1;
        while (j < lines.length && /^\|.*\|?$/.test(lines[j].trim()) && lines[j].trim() !== "") {
          tableLines.push(lines[j]);
          j++;
        }
        const tableHtml = renderTable(tableLines);
        if (tableHtml) {
          htmlParts.push(tableHtml);
          i = j;
          continue;
        }
      }

      // Headings
      const headingMatch = line.match(/^(#{1,6})\s+(.*)$/);
      if (headingMatch) {
        flushList();
        const level = headingMatch[1].length;
        htmlParts.push(`<h${level}>${renderInline(headingMatch[2])}</h${level}>`);
        i++;
        continue;
      }

      // Horizontal rule
      if (/^(-{3,}|\*{3,}|_{3,})$/.test(line.trim())) {
        flushList();
        htmlParts.push("<hr/>");
        i++;
        continue;
      }

      // Blockquote
      if (/^>\s?/.test(line)) {
        flushList();
        const quoteLines = [];
        while (i < lines.length && /^>\s?/.test(lines[i])) {
          quoteLines.push(lines[i].replace(/^>\s?/, ""));
          i++;
        }
        htmlParts.push(`<blockquote>${render(quoteLines.join("\n"))}</blockquote>`);
        continue;
      }

      // Unordered list
      const ulMatch = line.match(/^(\s*)[-*+]\s+(.*)$/);
      if (ulMatch) {
        if (!listStack || listStack.type !== "ul") {
          flushList();
          listStack = { type: "ul", items: [] };
        }
        listStack.items.push(`<li>${renderInline(ulMatch[2])}</li>`);
        i++;
        continue;
      }

      // Ordered list
      const olMatch = line.match(/^(\s*)\d+\.\s+(.*)$/);
      if (olMatch) {
        if (!listStack || listStack.type !== "ol") {
          flushList();
          listStack = { type: "ol", items: [] };
        }
        listStack.items.push(`<li>${renderInline(olMatch[2])}</li>`);
        i++;
        continue;
      }

      flushList();

      // Blank line
      if (line.trim() === "") {
        i++;
        continue;
      }

      // Paragraph (collect until blank line or block-starting line)
      const paraLines = [line];
      i++;
      while (
        i < lines.length &&
        lines[i].trim() !== "" &&
        !/^```/.test(lines[i]) &&
        !/^#{1,6}\s/.test(lines[i]) &&
        !/^(\s*)[-*+]\s+/.test(lines[i]) &&
        !/^(\s*)\d+\.\s+/.test(lines[i]) &&
        !/^>\s?/.test(lines[i])
      ) {
        paraLines.push(lines[i]);
        i++;
      }
      htmlParts.push(`<p>${renderInline(paraLines.join(" "))}</p>`);
    }

    flushList();
    return htmlParts.join("\n");
  }

  global.MarkdownRenderer = { render, highlight, escapeHtml };
})(window);
