// Tests for static/js/markdown.js, the renderer the page uses while a reply
// streams and for stored messages. Run with: node --test "tests/js/*.test.mjs"
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import vm from "node:vm";

const source = readFileSync(new URL("../../static/js/markdown.js", import.meta.url), "utf8");
const sandbox = { window: {} };
vm.runInNewContext(source, sandbox);
const { render } = sandbox.window.MarkdownRenderer;

test("escapes raw HTML", () => {
  assert.equal(render("<img src=x onerror=alert(1)>"), "<p>&lt;img src=x onerror=alert(1)&gt;</p>");
});

test("replaces script and data URLs in links and images with #", () => {
  for (const text of ["[x](javascript:alert(1))", "[x](JaVaScRiPt:alert(1))", "[x](data:text/html,hi)"]) {
    assert.match(render(text), /<a href="#"/, text);
  }
  assert.match(render("![i](javascript:alert(2))"), /<img src="#"/);
});

test("keeps http(s), relative and mailto links", () => {
  const html = render("[a](https://x.y/my_page) [b](/docs#a) [c](mailto:a@b.c)");
  assert.match(html, /href="https:\/\/x\.y\/my_page" target="_blank"/);
  assert.match(html, /href="\/docs#a"/);
  assert.match(html, /href="mailto:a@b\.c"/);
});

test("leaves code spans alone", () => {
  assert.equal(render("use `__init__` and `snake_case` and `a*b*c`"),
    "<p>use <code>__init__</code> and <code>snake_case</code> and <code>a*b*c</code></p>");
});

test("two links on a line keep their target attributes", () => {
  assert.equal((render("[a](https://x.y) and [b](https://z.w)").match(/target="_blank"/g) || []).length, 2);
});

test("emphasis follows the usual rules", () => {
  assert.equal(render("**b** *i* _i_ __b__ ~~d~~ ***bi***"),
    "<p><strong>b</strong> <em>i</em> <em>i</em> <strong>b</strong> <del>d</del> <strong><em>bi</em></strong></p>");
  assert.equal(render("snake_case_name and a * b * c"), "<p>snake_case_name and a * b * c</p>");
  assert.equal(render("[**bold link**](https://x.y)"),
    '<p><a href="https://x.y" target="_blank" rel="noopener noreferrer"><strong>bold link</strong></a></p>');
});

test("highlights fenced code with an escaped body", () => {
  const html = render("```python\nprint('<b>')\n```");
  assert.match(html, /code-block-header/);
  assert.ok(!html.includes("<b>"));
});
