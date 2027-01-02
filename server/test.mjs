// 手元の空の PostgreSQL で、count.sql と atsutool-count/index.ts をつないで試す。本物の数には触らない。
// PGHOST=… PGPORT=… PGUSER=postgres node --experimental-strip-types server/test.mjs
import { execFileSync } from "node:child_process";
import { createServer } from "node:http";
import assert from "node:assert/strict";
const dir = new URL(".", import.meta.url).pathname;
const db = "atsutool_test";
const psql = (sql, d = db) => execFileSync("psql", ["-X", "-q", "-A", "-t", "-v", "ON_ERROR_STOP=1", "-d", d, "-c", sql], { encoding: "utf8" }).trim();
psql(`drop database if exists ${db}`, "postgres"); psql(`create database ${db}`, "postgres");
for (const r of ["anon", "authenticated", "service_role"]) psql(`do $$ begin create role ${r}; exception when duplicate_object then null; end $$`);
psql("alter default privileges in schema public grant execute on functions to anon, authenticated, service_role");
execFileSync("psql", ["-X", "-q", "-v", "ON_ERROR_STOP=1", "-d", db, "-f", dir + "count.sql"]);
// API の代わり。鍵が合えば service_role、違えば anon で関数を呼ぶ
const lit = (v) => v === null ? "null" : typeof v === "boolean" ? String(v) : `'${String(v).replaceAll("'", "''")}'`;
const api = createServer(async (q, s) => {
  let body = ""; for await (const c of q) body += c;
  const role = q.headers.apikey === "service" && q.headers.authorization === "Bearer service" ? "service_role" : "anon";
  const args = Object.entries(JSON.parse(body)).map(([k, v]) => `${k} => ${lit(v)}`).join(",");
  try { const r = psql(`set role ${role}; select public.${q.url.split("/").pop()}(${args})`); s.writeHead(r ? 200 : 204).end(r); } catch { s.writeHead(403).end("{}"); }
}).listen(0);
await new Promise((r) => api.once("listening", r));
let handler;
globalThis.Deno = { env: { get: (k) => ({ SUPABASE_URL: `http://127.0.0.1:${api.address().port}`, SUPABASE_SERVICE_ROLE_KEY: "service" })[k] }, serve: (f) => { handler = f; } };
await import(dir + "atsutool-count/index.ts");
const SITE = "https://aknkakykhk-maker.github.io", A = "a1".repeat(32), B = "b2".repeat(32);
const hit = async (m, { origin = SITE, method = "POST" } = {}) => {
  const r = await handler(new Request("https://x/", { method, headers: origin ? { origin } : {}, body: method === "POST" ? typeof m === "string" ? m : JSON.stringify(m) : undefined }));
  const t = await r.text(); return [r.status, t ? JSON.parse(t) : null, r.headers.get("access-control-allow-origin")];
};
// ほかの所、ほかの形は受けない
assert.equal((await hit({ t: "open" }, { origin: "https://example.com" }))[0], 403);
assert.equal((await hit({ t: "open" }, { origin: null }))[0], 403);
assert.equal((await hit(null, { method: "GET" }))[0], 405);
for (const m of ["x", "null", "{}", "x".repeat(201)]) assert.ok([400, 503].includes((await hit(m))[0]), m);
for (const k of [undefined, "", "a", A + "0", A.toUpperCase(), { a: 1 }]) assert.equal((await hit({ t: "view", k }))[0], 400);
assert.equal(psql("select count(*) from atsutool.daily"), "0");
// 数える
for (const [d, n] of [[1, 1], [0, 0], [1, 0], ["1", 9]]) assert.deepEqual(await hit({ t: "open", d, n }), [204, null, SITE]);
assert.equal(psql("select opens,people,newcomers from atsutool.daily"), "4|2|1");
// 番号を認めるまで、数字は返らない
assert.deepEqual((await hit({ t: "view", k: A }))[1], { state: "none" });
const w = (await hit({ t: "ask", k: A }))[1]; assert.equal(w.state, "wait"); assert.match(w.code, /^\d{6}$/); assert.deepEqual(Object.keys(w).sort(), ["code", "state"]);
assert.deepEqual((await hit({ t: "ask", k: A }))[1], w); assert.deepEqual((await hit({ t: "view", k: A }))[1], w);
const x = (await hit({ t: "ask", k: B }))[1]; assert.notEqual(x.code, w.code);
assert.equal(psql(`select count(*) from atsutool.viewers where token_hash in ('${A}','${B}')`), "0", "鍵そのものが残っている");
const allow = (code) => psql(`update atsutool.viewers set approved_at=now() where code='${code}' and approved_at is null and asked_at>now()-interval '24 hours' returning 1`);
assert.equal(allow(w.code), "1");
psql("insert into atsutool.daily(day,opens,people,newcomers) select (now() at time zone 'Asia/Tokyo')::date-v.d,v.o,v.p,v.n from (values (1,7,3,2),(9,100,40,35)) v(d,o,p,n)");
const ok = (await hit({ t: "view", k: A }))[1];
assert.deepEqual([ok.state, ok.today, ok.yesterday, ok.total], ["ok", [4, 2], [7, 3], [111, 38]]);
assert.deepEqual(Object.keys((await hit({ t: "view", k: B }))[1]).sort(), ["code", "state"]);
// 番号の期限
psql(`update atsutool.viewers set asked_at=now()-interval '25 hours' where approved_at is null`);
assert.equal(allow(x.code), ""); assert.deepEqual((await hit({ t: "view", k: B }))[1], { state: "none" });
// 外からは、表も関数も使えない
for (const role of ["anon", "authenticated"]) for (const q of ["select * from atsutool.daily", "select * from atsutool.viewers", `select public.atsutool_view('${"0".repeat(64)}')`, "select public.atsutool_open(true,true)", `select public.atsutool_ask('${"0".repeat(64)}')`])
  assert.throws(() => execFileSync("psql", ["-X", "-q", "-v", "ON_ERROR_STOP=1", "-d", db, "-c", `set role ${role}; ${q}`], { stdio: "pipe" }), /permission denied/);
// 丸ごと消して戻せる
execFileSync("psql", ["-X", "-q", "-v", "ON_ERROR_STOP=1", "-d", db, "-f", dir + "count-remove.sql"], { stdio: "pipe" });
assert.equal(psql("select (select count(*) from pg_namespace where nspname='atsutool')+(select count(*) from pg_proc where proname like 'atsutool%')"), "0");
assert.equal((await hit({ t: "open", d: 1, n: 1 }))[0], 503);
api.close(); psql(`drop database ${db}`, "postgres"); console.log("数をためる所 ok");
