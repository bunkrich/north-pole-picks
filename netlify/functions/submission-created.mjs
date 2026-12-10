// Netlify runs this on every verified (non-spam) form submission: the event name is the file name.
// It forwards the North Pole Picks contact form to Brent's private Discord #forms channel, posted as the
// site's own bot name and icon (New Site Playbook, Dec 2026). The webhook URL lives only in the Netlify
// env var DISCORD_FORMS_WEBHOOK, never in the repo. No webhook set = nothing posted, never an error,
// so the form keeps working and messages stay in Netlify's Forms inbox either way.

const TOPICS = {
  "missing": "🎬 Missing movie",
  "wrong-info": "🏷️ Wrong info or tag",
  "where-to-watch": "📺 Where-to-watch is wrong",
  "bug": "🐛 Bug",
  "idea": "💡 Idea",
  "other": "✉️ Something else",
};

const clip = (v, n) => {
  const s = String(v ?? "").trim();
  return s.length > n ? s.slice(0, n - 1) + "…" : s;
};

export function buildMessage(payload) {
  const d = payload?.data ?? {};
  const fields = [
    ["Movie", d.movie],
    ["Source", d.source],
    ["Reply to", d.email],
    ["Sent from", d.page || d.referrer],
  ]
    .filter(([, v]) => String(v ?? "").trim())
    .map(([name, v]) => ({ name, value: clip(v, 1000), inline: false }));
  return {
    username: "North Pole Picks",
    avatar_url: "https://northpolepicks.com/icon-192.png",
    allowed_mentions: { parse: [] }, // a message containing @everyone must not ping anyone
    embeds: [{
      title: clip(TOPICS[d.topic] || "✉️ New message", 250),
      description: clip(d.message, 3500) || "(no message)",
      color: 0xd6283f,
      fields,
      footer: { text: "northpolepicks.com contact form · full copy in Netlify Forms" },
      timestamp: payload?.created_at || new Date().toISOString(),
    }],
  };
}

export const handler = async (event) => {
  let payload;
  try {
    payload = JSON.parse(event.body || "{}").payload;
  } catch {
    return { statusCode: 200, body: "bad body, skipped" };
  }
  if (!payload || payload.form_name !== "contact") return { statusCode: 200, body: "not the contact form" };
  const hook = process.env.DISCORD_FORMS_WEBHOOK;
  if (!hook) return { statusCode: 200, body: "no webhook configured, skipped" };
  try {
    const res = await fetch(hook, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(buildMessage(payload)),
    });
    if (!res.ok) console.error("Discord said", res.status, await res.text());
  } catch (err) {
    console.error("Discord post failed", err);
  }
  return { statusCode: 200, body: "ok" };
};
