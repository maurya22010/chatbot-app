export function escapeHtml(text) {
  return text
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function renderInline(text, codeBlocks = []) {
  const escaped = escapeHtml(text);
  const inlineHtml = escaped
    .replace(
      /`([^`]+)`|&lt;br\s*\/?&gt;|&amp;nbsp;|&lt;(b|strong|i|em|code)&gt;([\s\S]*?)&lt;\/\2&gt;/gi,
      (match, code, tag, inner) => {
        if (code !== undefined) {
          return `<code>${code}</code>`;
        }
        if (tag !== undefined) {
          const safeTag = tag.toLowerCase();
          return `<${safeTag}>${inner}</${safeTag}>`;
        }
        return match.toLowerCase() === "&amp;nbsp;" ? " " : "<br />";
      }
    )
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
    .replace(/\*([^*]+)\*/g, "<em>$1</em>")
    .replace(/\[([^[\]]+)\]\((https?:\/\/[^\s()]+)\)/g, '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>');

  if (!codeBlocks.length) {
    return inlineHtml;
  }
  return inlineHtml.replace(/@@CODE_BLOCK_(\d+)@@/g, (_, idx) => codeBlocks[Number(idx)] ?? "");
}

function parseTableRow(line) {
  const trimmed = line.trim().replace(/^\|/, "").replace(/\|$/, "");
  return trimmed.split("|").map((cell) => cell.trim());
}

function isTableDivider(line) {
  const cells = parseTableRow(line);
  return cells.length > 0 && cells.every((cell) => /^:?-{3,}:?$/.test(cell));
}

function renderCodeBlock(lang, code) {
  const label = lang ? escapeHtml(lang) : "code";
  return `<div class="code-block"><div class="code-header"><span class="code-lang">${label}</span><button type="button" class="code-copy-btn">Copy</button></div><pre><code>${escapeHtml(code)}</code></pre></div>`;
}

function renderTableRow(cells, cellTag, codeBlocks = []) {
  const cellsHtml = cells.map((cell) => `<${cellTag}>${renderInline(cell, codeBlocks)}</${cellTag}>`).join("");
  return `<tr>${cellsHtml}</tr>`;
}

function renderTableHtml(headers, rows, codeBlocks = []) {
  const headHtml = `<thead>${renderTableRow(headers, "th", codeBlocks)}</thead>`;
  const bodyRows = rows.map((row) => renderTableRow(row, "td", codeBlocks)).join("");
  const bodyHtml = rows.length ? `<tbody>${bodyRows}</tbody>` : "";
  return `<div class="table-wrap"><table>${headHtml}${bodyHtml}</table></div>`;
}

function extractCodeBlocks(normalized) {
  const codeBlocks = [];
  const fenceNormalized = normalized.replace(/```\s*<br\s*\/?>\s*```/gi, "```\n```");
  const withPlaceholders = fenceNormalized.replace(
    /```([a-zA-Z0-9_+-]*)[ \t]*(?:\n|<br\s*\/?>)([\s\S]*?)```/gi,
    (fullMatch, lang, code) => {
      const idx = codeBlocks.length;
      const cleanCode = code.replace(/<br\s*\/?>/gi, "\n").replace(/\n$/, "");
      codeBlocks.push(renderCodeBlock(lang, cleanCode));
      return fullMatch.includes("\n") ? `\n@@CODE_BLOCK_${idx}@@\n` : `@@CODE_BLOCK_${idx}@@`;
    }
  );
  return { withPlaceholders, codeBlocks };
}

function isBlockStart(lines, index) {
  const trimmed = lines[index].trim();
  if (!trimmed) {
    return true;
  }
  if (
    /^(#{1,6})\s+/.test(trimmed) ||
    /^[-*+]\s+/.test(trimmed) ||
    /^\d+\.\s+/.test(trimmed) ||
    trimmed.startsWith(">") ||
    /^@@CODE_BLOCK_(\d+)@@$/.test(trimmed)
  ) {
    return true;
  }
  return trimmed.includes("|") && index + 1 < lines.length && isTableDivider(lines[index + 1]);
}

function parseTableBlock(lines, startIndex, codeBlocks = []) {
  const headers = parseTableRow(lines[startIndex].trim());
  let i = startIndex + 2;
  const rows = [];
  while (i < lines.length && lines[i].trim().includes("|")) {
    rows.push(parseTableRow(lines[i]));
    i += 1;
  }
  return { html: renderTableHtml(headers, rows, codeBlocks), nextIndex: i };
}

function parseListBlock(lines, startIndex, pattern, tag) {
  const items = [];
  let i = startIndex;
  while (i < lines.length && pattern.test(lines[i].trim())) {
    const content = lines[i].trim().replace(pattern, "");
    items.push(`<li>${renderInline(content)}</li>`);
    i += 1;
  }
  return { html: `<${tag}>${items.join("")}</${tag}>`, nextIndex: i };
}

function parseQuoteBlock(lines, startIndex) {
  const quotes = [];
  let i = startIndex;
  while (i < lines.length && lines[i].trim().startsWith(">")) {
    quotes.push(renderInline(lines[i].trim().replace(/^>\s?/, "")));
    i += 1;
  }
  return { html: `<blockquote>${quotes.join("<br />")}</blockquote>`, nextIndex: i };
}

function parseParagraphBlock(lines, startIndex) {
  const paraLines = [];
  let i = startIndex;
  while (i < lines.length && !isBlockStart(lines, i)) {
    paraLines.push(renderInline(lines[i].trim()));
    i += 1;
  }
  return { html: `<p>${paraLines.join("<br />")}</p>`, nextIndex: i };
}

export function renderRichContent(markdown) {
  const normalized = markdown.replaceAll("\r\n", "\n");
  const rawTrimmed = normalized.trim();
  if ((rawTrimmed.startsWith("{") || rawTrimmed.startsWith("[")) && !rawTrimmed.includes("```")) {
    try {
      const parsed = JSON.parse(rawTrimmed);
      return renderCodeBlock("json", JSON.stringify(parsed, null, 2));
    } catch {
      // Partial JSON while streaming or non-JSON text: fall through to Markdown rendering
    }
  }

  const { withPlaceholders, codeBlocks } = extractCodeBlocks(normalized);
  const lines = withPlaceholders.split("\n");
  const html = [];
  let i = 0;

  while (i < lines.length) {
    const trimmed = lines[i].trim();
    if (!trimmed) {
      i += 1;
      continue;
    }

    const codeMatch = trimmed.match(/^@@CODE_BLOCK_(\d+)@@$/);
    if (codeMatch) {
      html.push(codeBlocks[Number(codeMatch[1])]);
      i += 1;
      continue;
    }

    const headingMatch = trimmed.match(/^(#{1,6})\s+(.+)$/);
    if (headingMatch) {
      const level = headingMatch[1].length;
      html.push(`<h${level}>${renderInline(headingMatch[2])}</h${level}>`);
      i += 1;
      continue;
    }

    if (/^(-{3,}|\*{3,})$/.test(trimmed)) {
      html.push("<hr />");
      i += 1;
      continue;
    }

    let block;
    if (trimmed.includes("|") && i + 1 < lines.length && isTableDivider(lines[i + 1])) {
      block = parseTableBlock(lines, i, codeBlocks);
    } else if (/^[-*+]\s+/.test(trimmed)) {
      block = parseListBlock(lines, i, /^[-*+]\s+/, "ul");
    } else if (/^\d+\.\s+/.test(trimmed)) {
      block = parseListBlock(lines, i, /^\d+\.\s+/, "ol");
    } else if (trimmed.startsWith(">")) {
      block = parseQuoteBlock(lines, i);
    } else {
      block = parseParagraphBlock(lines, i);
    }

    html.push(block.html);
    i = block.nextIndex;
  }

  return html.join("");
}
