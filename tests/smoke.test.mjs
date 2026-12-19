// Loads the pure logic block straight out of index.html and plays full games through it.
import { test } from "node:test";
import assert from "node:assert";
import { readFileSync } from "node:fs";

const html = readFileSync(new URL("../index.html", import.meta.url), "utf8");
const src = html.match(/<script id="logic">([\s\S]*?)<\/script>/)[1];
const L = new Function(`${src}; return { CONFIG, sweetFor, resolveShot, newGame, takeShot, tick, maxScore, powerFromSwipe, aimFromSwipe };`)();
const fixed = (v) => () => v;

function play(diffKey, shotFor) {
  const s = L.newGame(diffKey);
  while (!s.over) {
    const sweet = L.sweetFor(L.CONFIG.racks[s.rack], diffKey, fixed(0.5));
    L.takeShot(s, L.resolveShot({ ...shotFor(sweet), sweet, diffKey, rng: fixed(0.99) }));
  }
  return s;
}

test("perfect shots score the max (25 balls, money balls worth 2)", () => {
  const s = play("hard", (sweet) => ({ power: sweet, aimDeg: 0 }));
  assert.strictEqual(L.maxScore(), 30);
  assert.strictEqual(s.score, 30);
  assert.strictEqual(s.racks.flatMap((r) => r.shots).length, 25);
});

test("too light is short, too far is long, drift misses sideways", () => {
  const r = (power, aimDeg) => L.resolveShot({ power, aimDeg, sweet: 0.6, diffKey: "easy", rng: fixed(0.99) }).kind;
  assert.strictEqual(r(0.3, 0), "short");
  assert.strictEqual(r(0.95, 0), "long");
  assert.strictEqual(r(0.6, -11), "left");
  assert.strictEqual(r(0.6, 11), "right");
  assert.strictEqual(r(0.6, 0), "swish");
});

test("easy forgives what hard misses", () => {
  const shot = { power: 0.65, aimDeg: 0, sweet: 0.6, rng: fixed(0.99) };
  assert.ok(L.resolveShot({ ...shot, diffKey: "easy" }).made);
  assert.ok(!L.resolveShot({ ...shot, diffKey: "hard" }).made);
});

test("all-short game scores zero", () => {
  assert.strictEqual(play("easy", () => ({ power: 0.1, aimDeg: 0 })).score, 0);
});

test("per-rack clock mode: running out moves to the next rack and resets the timer", () => {
  const mode = L.CONFIG.timer.mode; L.CONFIG.timer.mode = "per_rack";
  const s = L.newGame("easy");
  assert.strictEqual(L.tick(s, L.CONFIG.timer.seconds + 1), true);
  assert.strictEqual(s.rack, 1);
  assert.strictEqual(s.timeLeft, L.CONFIG.timer.seconds);
  for (let i = 0; i < 4; i++) L.tick(s, 999);
  assert.ok(s.over);
  L.CONFIG.timer.mode = mode;
});

test("default clock is 30 seconds for the whole game, not reset between racks", () => {
  assert.strictEqual(L.CONFIG.timer.mode, "total");
  const s = L.newGame("easy");
  for (let i = 0; i < 5; i++) L.takeShot(s, { kind: "swish", made: true });
  assert.strictEqual(s.rack, 1);
  L.tick(s, 10);
  assert.strictEqual(s.timeLeft, L.CONFIG.timer.seconds - 10);
  assert.strictEqual(L.tick(s, 25), true);
  assert.ok(s.over);
  assert.strictEqual(s.score, 6);
});

test("swipe maps to power and clamped aim", () => {
  assert.strictEqual(L.powerFromSwipe(150, 300), 0.5);
  assert.strictEqual(L.powerFromSwipe(900, 300), 1);
  assert.strictEqual(L.aimFromSwipe(-5000, 200), -L.CONFIG.maxAimDeg);
});

test("shots after the game ends are ignored", () => {
  const s = L.newGame("easy");
  for (let i = 0; i < 5; i++) L.tick(s, 999);
  assert.ok(s.over);
  assert.strictEqual(L.takeShot(s, { kind: "swish", made: true }), null);
  assert.strictEqual(s.score, 0);
});

test("render script compiles and the page loads nothing from outside", () => {
  const scripts = [...html.matchAll(/<script(?: [^>]*)?>([\s\S]*?)<\/script>/g)].map((m) => m[1]);
  assert.ok(scripts.length >= 2);
  for (const s of scripts) assert.doesNotThrow(() => new Function(s));
  assert.ok(!/(src|href)=["']?https?:/i.test(html));
  assert.ok(scripts.some((s) => /function proj\(/.test(s)), "shooter's-view projection present");
});

test("rendered art: 5 racks of backgrounds and net frames, crops inside the image, both ball sprites", () => {
  const src = html.match(/<script id="assets">([\s\S]*?)<\/script>/)[1];
  const A = new Function(`${src}; return ASSETS;`)();
  assert.strictEqual(A.bg.length, 5);
  assert.strictEqual(A.net.length, 5);
  assert.strictEqual(A.ball.length, 2);
  for (const u of [...A.bg, ...A.net.flat(), ...A.ball]) assert.match(u, /^data:image\/webp;base64,/);
  for (const [x, y, w, h] of A.crop) assert.ok(x >= 0 && y >= 0 && w > 0 && h > 0 && x + w <= A.iw && y + h <= A.ih);
  assert.ok(A.F > 0 && A.cx > 0 && A.cy > 0);
});
