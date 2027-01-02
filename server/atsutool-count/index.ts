// あつ～るを開いた回数の入口（Supabase Edge Function）。モンスターヒーローの表や関数は使わない。
// verify_jwt は外す。だれでも「開いた」を送れるが、数字を読めるのは認めた端末だけ（DB の atsutool_view が決める）。
// 受け取る物: {t:"open",d:今日初めて,n:初めて} / {t:"view",k:端末の鍵} / {t:"ask",k:端末の鍵}。鍵はここで指紋にして、DB にも記録にも渡さない。
const SITE = "https://aknkakykhk-maker.github.io";
const DB = Deno.env.get("SUPABASE_URL") + "/rest/v1/rpc/";
const KEY = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") ?? "";
const cors = { "Access-Control-Allow-Origin": SITE, "Vary": "Origin", "Cache-Control": "no-store" };

const rpc = (name: string, args: unknown) =>
  fetch(DB + name, {
    method: "POST",
    headers: { apikey: KEY, Authorization: `Bearer ${KEY}`, "Content-Type": "application/json" },
    body: JSON.stringify(args),
    signal: AbortSignal.timeout(5000),
  });
const hash = async (k: string) =>
  [...new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(k)))]
    .map((b) => b.toString(16).padStart(2, "0")).join("");
const reply = (status: number, body?: unknown) =>
  new Response(body === undefined ? null : JSON.stringify(body), {
    status,
    headers: body === undefined ? cors : { ...cors, "Content-Type": "application/json" },
  });

Deno.serve(async (req) => {
  if (req.headers.get("origin") !== SITE) return reply(403);
  if (req.method !== "POST") return reply(405);
  try {
    const raw = await req.text();
    if (raw.length > 200) return reply(400);
    const m = JSON.parse(raw);
    if (m.t === "open") {
      const r = await rpc("atsutool_open", { p_first_today: m.d === 1, p_first_ever: m.n === 1 });
      await r.body?.cancel();
      return reply(r.ok ? 204 : 503);
    }
    if ((m.t === "view" || m.t === "ask") && typeof m.k === "string" && /^[0-9a-f]{64}$/.test(m.k)) {
      const r = await rpc(`atsutool_${m.t}`, { p_token_hash: await hash(m.k) });
      return r.ok ? reply(200, await r.json()) : reply(503);
    }
    return reply(400);
  } catch {
    return reply(503);
  }
});
