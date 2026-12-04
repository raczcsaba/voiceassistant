// Claude meme overlay for the kiosk tablet. Loaded on every dashboard as a Lovelace resource (/local/claude-meme.js).
// When input_button.claude_meme is pressed (automation kiosk_tablet_gigachad, on the plain "Claude" wake word), it
// floats claude_fire.gif over whatever is showing (no card, no background, taps pass through) and plays ihtbtw.mp3.
// Only on the tablet (Android + tablet-sized screen), or anywhere with ?meme=1 for testing.
// Rise, slam shake and fade-out are CSS so the GIF itself never shows black edges (make_meme.py).
(() => {
  if (window.__claudeMeme) return;
  window.__claudeMeme = true;
  // Android WebView no longer shows the device model in its user agent, so: Android + tablet-sized screen
  // (the S20 kiosk and phones are ~412 CSS px on the short side, the Redmi Pad 800).
  const tablet = /Android/.test(navigator.userAgent) && Math.min(screen.width, screen.height) >= 700;
  if (!tablet && !/[?&]meme=1/.test(location.search)) return;

  const ENTITY = "input_button.claude_meme";
  const GIF = "/local/claude_fire.gif";
  const MP3 = "/local/ihtbtw.mp3";
  const MS = 10500;
  const VOLUME = 0.8;

  const css = document.createElement("style");
  css.textContent = `
    #claude-meme{position:fixed;inset:0;z-index:2147483647;pointer-events:none;display:flex;align-items:center;
      justify-content:center;background:transparent}
    #claude-meme img{height:min(84vh,84vw);border-radius:18px;
      animation:cm-rise .6s cubic-bezier(.2,.9,.3,1.15) both,cm-shake .45s .6s linear,
        cm-out .6s ${(MS - 600) / 1000}s ease-in forwards}
    @keyframes cm-rise{from{transform:translateY(70vh) scale(.6);opacity:0}to{transform:none;opacity:1}}
    @keyframes cm-shake{0%,100%{translate:0 0}15%{translate:-14px 9px}35%{translate:12px -11px}
      55%{translate:-9px -7px}75%{translate:7px 11px}}
    @keyframes cm-out{from{opacity:1}to{opacity:0;transform:scale(1.12)}}`;
  document.head.appendChild(css);

  let gifBlob = null;
  const getGif = async () => gifBlob || (gifBlob = await (await fetch(GIF, {cache: "no-cache"})).blob());
  getGif().catch(() => {});

  async function show() {
    document.getElementById("claude-meme")?.remove();
    const url = URL.createObjectURL(await getGif());  // fresh URL = the GIF starts from frame 0 every time
    const img = new Image();
    img.src = url;
    await img.decode().catch(() => {});
    const box = document.createElement("div");
    box.id = "claude-meme";
    box.appendChild(img);
    document.body.appendChild(box);
    const audio = new Audio(MP3);
    audio.volume = VOLUME;
    audio.play().catch(e => console.warn("claude-meme: audio blocked", e));
    setTimeout(() => { box.remove(); audio.pause(); URL.revokeObjectURL(url); }, MS);
  }

  // The tablet can run two dashboards at once (main + HA screensaver), sharing localStorage: only one plays.
  async function claim(state) {
    if ((localStorage.claudeMemeLast || "").startsWith(state)) return false;
    const me = state + "|" + Math.random();
    localStorage.claudeMemeLast = me;
    await new Promise(r => setTimeout(r, 120));
    return localStorage.claudeMemeLast === me;
  }

  const dbg = m => document.querySelector("home-assistant")?.hass?.callService("system_log", "write",
    {logger: "claude_meme", level: "warning", message: m});
  let last = null;
  async function onState(st) {
    if (!st || st === "unknown" || st === "unavailable") return;
    if (last === null) { last = st; return; }  // first message on (re)subscribe: don't replay an old press
    if (st === last) return;
    last = st;
    if (Math.abs(Date.now() - Date.parse(st)) > 20000) return;
    if (await claim(st)) show().catch(e => dbg("show failed: " + e));  // only failures reach the HA log
  }
  // Subscribe to just this entity on the frontend's own websocket (allowed for non-admin users too).
  const wait = setInterval(() => {
    const conn = document.querySelector("home-assistant")?.hass?.connection;
    if (!conn) return;
    clearInterval(wait);
    conn.subscribeMessage(m => {
      const a = m.a?.[ENTITY], c = m.c?.[ENTITY];
      if (a) onState(a.s);
      if (c?.["+"]?.s) onState(c["+"].s);
    }, {type: "subscribe_entities", entity_ids: [ENTITY]}, {resubscribe: true});
  }, 500);
})();
