const assert = require("assert");
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const shareUrl = "https://blues-yang115.github.io/today-one/cards/2026-12-02/";
const shareTitle = "示例：小模型也能把长纪要收成一页要点 · 今日一条";
const source = fs.readFileSync(path.join(__dirname, "..", "template", "card.js"), "utf8");

assert.ok(!/\blocation\b/.test(source), "share script must not read the page location");
assert.ok(!source.includes("8188"));
assert.ok(source.includes("AbortError"));
assert.ok(source.includes("链接已复制"));

function harness() {
  const listeners = { share: [], copy: [] };
  function el() {
    return {
      listeners: [],
      value: "",
      style: {},
      attributes: {},
      setAttribute(name, value) { this.attributes[name] = value; },
      select() {},
      setSelectionRange() {},
      addEventListener(type, fn) { this.listeners.push(fn); },
      click() {
        this.listeners.forEach((fn) => fn());
      }
    };
  }
  const shareBtn = el();
  const copyBtn = el();
  const toast = { textContent: "", hidden: true };
  const input = el();
  const body = {
    appendChild() {},
    removeChild() {}
  };
  const document = {
    documentElement: {
      getAttribute(name) {
        if (name === "data-share-url") return shareUrl;
        if (name === "data-share-title") return shareTitle;
        return null;
      }
    },
    getElementById(id) { return id === "toast" ? toast : null; },
    querySelector(sel) {
      if (sel === "[data-share]") return shareBtn;
      if (sel === "[data-copy]") return copyBtn;
      return null;
    },
    createElement() { return input; },
    body,
    execCommand() { return true; }
  };
  const copied = [];
  const shared = [];
  const navigator = {
    clipboard: {
      writeText(text) {
        copied.push(text);
        return Promise.resolve();
      }
    },
    share(payload) {
      shared.push(payload);
      return Promise.resolve();
    }
  };
  const timers = [];
  const context = {
    document,
    navigator,
    setTimeout(fn, ms) { timers.push({ fn, ms }); return timers.length; },
    clearTimeout() {}
  };
  vm.createContext(context);
  vm.runInContext(source, context);
  return { shareBtn, copyBtn, toast, copied, shared, navigator, timers, document };
}

async function flush() {
  await new Promise((resolve) => setImmediate(resolve));
}

(async function main() {
  {
    const h = harness();
    h.copyBtn.click();
    await flush();
    assert.deepStrictEqual(h.copied, [shareUrl]);
    assert.strictEqual(h.toast.hidden, false);
    assert.strictEqual(h.toast.textContent, "链接已复制");
    assert.strictEqual(h.timers[0].ms, 2000);
  }

  {
    const h = harness();
    h.shareBtn.click();
    await flush();
    assert.strictEqual(h.shared.length, 1);
    assert.strictEqual(h.shared[0].url, shareUrl);
    assert.strictEqual(h.shared[0].title, shareTitle);
    assert.strictEqual(h.shared[0].text, shareTitle);
    assert.deepStrictEqual(h.copied, []);
    assert.ok(h.shared[0].url.endsWith("/cards/2026-12-02/"));
    assert.ok(!h.shared[0].url.endsWith("/today-one/"));
  }

  {
    const h = harness();
    h.navigator.share = () => Promise.reject(Object.assign(new Error("cancel"), { name: "AbortError" }));
    h.shareBtn.click();
    await flush();
    assert.deepStrictEqual(h.copied, []);
    assert.strictEqual(h.toast.hidden, true);
  }

  {
    const h = harness();
    h.navigator.share = () => Promise.reject(Object.assign(new Error("nope"), { name: "NotAllowedError" }));
    h.shareBtn.click();
    await flush();
    assert.deepStrictEqual(h.copied, [shareUrl]);
  }

  {
    const h = harness();
    h.navigator.share = undefined;
    h.shareBtn.click();
    await flush();
    assert.deepStrictEqual(h.copied, [shareUrl]);
  }

  {
    const h = harness();
    let fallback = 0;
    h.navigator.clipboard.writeText = () => Promise.reject(new Error("denied"));
    h.document.execCommand = () => { fallback += 1; return true; };
    h.copyBtn.click();
    await flush();
    assert.strictEqual(fallback, 1);
    assert.strictEqual(h.toast.textContent, "链接已复制");
    assert.strictEqual(h.inputValue || h.document.createElement().value, shareUrl);
  }

  console.log("share js ok");
})().catch((err) => {
  console.error(err);
  process.exit(1);
});
