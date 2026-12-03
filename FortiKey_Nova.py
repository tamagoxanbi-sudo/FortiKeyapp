"""
FortiKey v2 - Password Strength Checker & Generator
===================================================
100% local Streamlit app. No network calls, no logging, no storage.

Run:
    pip install "streamlit>=1.32"
    streamlit run app.py

(Optional) put the provided config.toml in a `.streamlit/` folder next to
app.py so sliders, toggles and checkboxes also use the teal accent color.
"""

import json
import math
import re
import secrets
import string

import streamlit as st
import streamlit.components.v1 as components

# ----------------------------------------------------------------------------
# CONFIG & PALETTE ("Cyber Slate & Emerald")
# ----------------------------------------------------------------------------
st.set_page_config(page_title="FortiKey | Password Intelligence",
                   page_icon="🔐", layout="centered")

# FortiKey identity: deep ink, electric violet and cool aqua
BG, CARD, BORDER = "#090D1A", "#121A2B", "#29344A"
ACCENT, TEXT, MUTED = "#9B8CFF", "#F4F5FF", "#9AA7BD"
AQUA, SOFT_VIOLET = "#48D9D0", "#7166D9"
C_VERY_WEAK, C_WEAK, C_GOOD, C_FORTIFIED = "#F16B78", "#F4A261", "#65B9A7", "#48D9D0"

GUESSES_PER_SECOND = 10_000_000_000  # 10 billion guesses / second
SYMBOLS = "!@#$%^&*"                 # symbols shown in the checklist
GEN_SYMBOLS = "!@#$%^&*()-_=+[]{};:,.?"

# Single source of truth for strength tiers: (label, color, min_bits, max_bits)
TIERS = [
    ("Very Weak", C_VERY_WEAK, 0, 28),
    ("Weak", C_WEAK, 28, 36),
    ("Fair", C_WEAK, 36, 60),
    ("Strong", C_GOOD, 60, 80),
    ("Fortified", C_FORTIFIED, 80, 10_000),
]


def hx(s: str) -> str:
    """Collapse an indented multi-line HTML string so Markdown never treats it as code."""
    return " ".join(line.strip() for line in s.splitlines() if line.strip())


def rgba(hex_color: str, alpha: float) -> str:
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r},{g},{b},{alpha})"


# ----------------------------------------------------------------------------
# GLOBAL CSS
# ----------------------------------------------------------------------------
CSS = """
<style>
#MainMenu, footer, [data-testid="stToolbar"] { visibility: hidden; }
/* Preserve Streamlit chrome and keep the app content below its header. */
[data-testid="stHeader"] { background: transparent; }
.stApp {
  background:
    radial-gradient(760px 420px at 12% 4%, rgba(113,102,217,.19), transparent 64%),
    radial-gradient(620px 420px at 92% 12%, rgba(72,217,208,.10), transparent 62%),
    linear-gradient(145deg, #090D1A 0%, #0D1424 52%, #0A1020 100%);
  color: @TEXT@;
  font-family: Inter, "Segoe UI", system-ui, -apple-system, sans-serif;
}
.block-container {
  max-width: 1080px;
  padding-top: 1.7rem !important;
  padding-bottom: 7rem;
}
[data-testid="stMarkdownContainer"] p, label, .stCaption { color: @TEXT@; }
[data-testid="stWidgetLabel"] p { color: @MUTED@ !important; font-size: .85rem; }

/* ---------- NAV + HERO ---------- */
.fk-nav {
  display:flex; justify-content:space-between; align-items:center;
  min-height:58px; background:rgba(18,26,43,.78);
  border:1px solid rgba(155,140,255,.22); border-radius:18px;
  padding:12px 22px; backdrop-filter:blur(16px);
  box-shadow:0 14px 38px rgba(0,0,0,.20);
  margin:0 0 .6rem;
}
.fk-logo { display:flex; align-items:center; gap:10px; font-weight:850; font-size:1.22rem; letter-spacing:-.55px; }
.fk-mark { width:30px; height:30px; display:grid; place-items:center; border-radius:10px;
  color:#0B1020; font-size:16px; font-weight:900; background:linear-gradient(140deg,#B5A9FF,#48D9D0);
  box-shadow:0 5px 18px rgba(155,140,255,.25); }
.fk-logo > span:not(.fk-mark) { color:#B4A8FF; }
.fk-pill { border:1px solid rgba(72,217,208,.34); color:#70E4DC; background:rgba(72,217,208,.07);
  padding:4px 12px; border-radius:999px; font-size:.78rem; font-weight:600; }
.fk-hero {
  display:flex; align-items:center; justify-content:space-between;
  gap:44px; padding:3.1rem 1.1rem 2.65rem; min-height:330px;
}
.fk-hero h1 {
  font-size:clamp(2.55rem,5vw,3.75rem); line-height:1.04;
  font-weight:820; margin:.65rem 0 1.05rem; letter-spacing:-1.9px; max-width:650px;
}
.fk-grad { background:linear-gradient(95deg,#B6A9FF 5%,#7DCEEC 55%,#48D9D0 100%);
  -webkit-background-clip:text; background-clip:text; color:transparent; }
.fk-kicker { color:#A99EFF; font-size:.72rem; font-weight:800; letter-spacing:2.1px;
  text-transform:uppercase; display:flex; align-items:center; gap:9px; }
.fk-kicker:before { content:""; width:22px; height:2px; border-radius:2px; background:#48D9D0; }
.fk-hero p { color:#AAB5C9; max-width:510px; margin:0 0 1.35rem; line-height:1.75; font-size:1rem; }
.fk-hero-art { flex:0 0 340px; filter:drop-shadow(0 20px 34px rgba(113,102,217,.17)); }
.fk-hero-art svg { display:block; width:100%; height:auto; }
.fk-chip {
  display:inline-block; padding:7px 13px; border:1px solid rgba(155,140,255,.22);
  border-radius:10px; color:#D2D8E8; font-size:.78rem;
  margin:0 7px 7px 0; background:rgba(18,26,43,.78);
}

/* ---------- TOOL ---------- */
.fk-tool-head { text-align:center; margin:2.1rem 0 1.15rem; }
.fk-tool-head h2 { font-size:2.1rem; font-weight:800; margin:0; letter-spacing:-.5px; }
.fk-tool-head h2 span { color:#A99EFF; }
.fk-tool-head p { color:@MUTED@; margin:.3rem 0 0; }
[data-testid="stVerticalBlockBorderWrapper"] {
  background:linear-gradient(145deg,rgba(18,26,43,.94),rgba(14,21,36,.94));
  border:1px solid rgba(155,140,255,.20) !important; border-radius:18px;
  padding:.85rem 1rem; box-shadow:0 14px 36px rgba(0,0,0,.12); }
div[data-baseweb="input"] { background:#0B1221 !important; border:1px solid rgba(155,140,255,.62) !important;
  border-radius:12px !important; box-shadow:0 0 0 3px rgba(155,140,255,.08); }
div[data-baseweb="input"] input { background:transparent !important; color:@TEXT@ !important;
  font-family: ui-monospace, Consolas, monospace; font-size:1.15rem; padding:.7rem .9rem; }
div[data-baseweb="input"]:focus-within { box-shadow:0 0 0 3px rgba(155,140,255,.16),0 0 24px rgba(113,102,217,.20); }
.stButton > button { background:@CARD@; color:@TEXT@; border:1px solid @BORDER@; border-radius:10px;
  width:100%; height:38px; transition:all .15s; }
.stButton > button:hover { border-color:@ACCENT@; color:#C4BAFF; transform:translateY(-1px); }
.stButton > button[kind="primary"] { background:linear-gradient(100deg,#7568D9,#4A9DAD); border:0; color:white; }

.fk-row { display:flex; justify-content:space-between; align-items:center; margin:.5rem 0 .6rem; }
.fk-row b { font-size:.95rem; }
.fk-badge { display:inline-block; padding:4px 18px; border-radius:999px; font-weight:800;
  font-size:.85rem; color:#0F172A !important; }
.fk-bar-bg { background:@BG@; border:1px solid @BORDER@; border-radius:999px; height:12px; overflow:hidden; }
.fk-bar { height:100%; border-radius:999px; transition:width .4s ease; }
.fk-crack { color:@MUTED@; font-size:.9rem; margin:.7rem 0 .2rem; }
.fk-crack b { color:@TEXT@; }

.fk-stats { display:grid; grid-template-columns:repeat(3,1fr); gap:10px; margin:.9rem 0; }
.fk-stat { background:rgba(9,13,26,.62); border:1px solid rgba(155,140,255,.16); border-radius:14px; padding:.85rem 1rem; }
.fk-label { color:@MUTED@; font-size:.72rem; text-transform:uppercase; letter-spacing:1px; }
.fk-value { font-size:1.35rem; font-weight:800; margin-top:2px; }

.fk-checks { display:grid; grid-template-columns:repeat(auto-fit,minmax(250px,1fr)); gap:8px; margin:.5rem 0 .8rem; }
.fk-check { padding:8px 12px; border-radius:10px; border:1px solid @BORDER@; background:rgba(15,23,42,.5); font-size:.93rem; }
.fk-check.ok { border-color:rgba(16,185,129,.55); }
.fk-check.bad { border-color:rgba(239,68,68,.4); }
.fk-note { padding:8px 12px; margin:6px 0; border-radius:8px; font-size:.92rem; }
.fk-warn { border-left:4px solid @C_WEAK@; background:rgba(249,115,22,.09); }
.fk-tip { border-left:4px solid @ACCENT@; background:rgba(6,182,212,.09); }

/* ---------- STRENGTH TABLE ---------- */
.fk-h2 { font-size:1.35rem; font-weight:800; margin:2rem 0 .8rem; }
.fk-tiers { border:1px solid @BORDER@; border-radius:14px; overflow:hidden; background:rgba(15,23,42,.6); }
.fk-tier { display:grid; grid-template-columns:1fr 230px; border-bottom:1px solid @BORDER@; }
.fk-tier:last-child { border-bottom:none; }
.fk-ex { position:relative; height:42px; border-bottom:1px solid rgba(51,65,85,.6); }
.fk-ex:last-child { border-bottom:none; }
.fk-ex-fill { position:absolute; top:0; bottom:0; left:0; }
.fk-ex-txt { position:absolute; left:14px; top:50%; transform:translateY(-50%);
  font-family: ui-monospace, Consolas, monospace; font-size:.85rem; color:@TEXT@; }
.fk-panel { display:flex; flex-direction:column; align-items:center; justify-content:center; gap:6px;
  border-left:1px solid @BORDER@; padding:10px; text-align:center; background:rgba(30,41,59,.5); }
.fk-panel small { color:@MUTED@; font-size:.72rem; }
.fk-panel b { font-size:.8rem; }

/* ---------- FAQ / TABS / MISC ---------- */
[data-testid="stExpander"] { background:@CARD@; border:1px solid @BORDER@ !important; border-radius:12px; }
[data-testid="stExpander"] summary p { color:@TEXT@ !important; font-weight:600; }
.stTabs [data-baseweb="tab-list"] { gap:8px; border-bottom:1px solid @BORDER@; }
.stTabs [data-baseweb="tab"] { color:@MUTED@; }
.stTabs [aria-selected="true"] { color:@ACCENT@ !important; }
.stTabs [data-baseweb="tab-highlight"] { background-color:@ACCENT@; }

.fk-gen { text-align:center; background:linear-gradient(135deg,rgba(113,102,217,.14),rgba(72,217,208,.07));
  border:1px solid rgba(155,140,255,.45); border-radius:16px; padding:1.35rem; margin:1rem 0;
  box-shadow:0 12px 30px rgba(0,0,0,.14); }
.fk-gen code { font-family: ui-monospace, Consolas, monospace; font-size:1.35rem; color:#B9AEFF;
  word-break:break-all; background:transparent; }
.fk-profile { display:flex; align-items:center; gap:16px; background:rgba(30,41,59,.65);
  border:1px solid @BORDER@; border-radius:16px; padding:1.2rem 1.4rem; margin:1rem 0; }
.fk-avatar { width:64px; height:64px; border-radius:50%; display:flex; align-items:center;
  justify-content:center; font-size:1.9rem; background:linear-gradient(135deg,@ACCENT@,#1E40AF); }
.fk-linkcard { background:rgba(30,41,59,.65); border:1px solid @BORDER@; border-radius:14px; padding:1rem 1.2rem; margin-bottom:6px; }
.fk-linkcard a { color:@ACCENT@; text-decoration:none; font-weight:600; word-break:break-all; }
.fk-linkcard a:hover { text-decoration:underline; }

.fk-footer { position:fixed; left:0; right:0; bottom:0; z-index:999; background:rgba(12,18,31,.96);
  border-top:1px solid rgba(155,140,255,.2); text-align:center; padding:11px 16px; color:@MUTED@; font-size:.85rem;
  backdrop-filter: blur(8px); }
.fk-footer b { color:@C_FORT@; }

@media (max-width: 680px) {
  .block-container { padding:1.2rem 1rem 6rem !important; }
  .fk-nav { padding:9px 13px; }
  .fk-hero { flex-direction:column; text-align:center; gap:8px; padding:2rem .2rem 1.2rem; min-height:0; }
  .fk-kicker { justify-content:center; }
  .fk-hero h1 { font-size:2.25rem; }
  .fk-hero p { margin-left:auto; margin-right:auto; }
  .fk-hero-art { display:none; }
  .fk-tier { grid-template-columns:1fr; }
  .fk-panel { border-left:none; border-top:1px solid @BORDER@; }
  .fk-stats { grid-template-columns:1fr; }
}
</style>
"""
for token, value in {"@BG@": BG, "@CARD@": CARD, "@BORDER@": BORDER, "@ACCENT@": ACCENT,
                     "@TEXT@": TEXT, "@MUTED@": MUTED, "@C_WEAK@": C_WEAK,
                     "@C_FORT@": C_FORTIFIED}.items():
    CSS = CSS.replace(token, value)
st.markdown(CSS, unsafe_allow_html=True)

# ----------------------------------------------------------------------------
# EMBEDDED WORDLIST (passphrases) - no external files or APIs
# ----------------------------------------------------------------------------
WORDLIST = """
able acorn actor agile album alpine amber anchor angel apple arctic arrow aspen atlas aurora
autumn badge bamboo banner barrel basil beacon berry bison blaze bloom bolt bonus border breeze
bridge bronze brook cabin cactus camel candle canyon carbon cargo castle cedar chess cider cinder
circuit citrus clover cobalt coffee comet copper coral cosmos cotton crater crystal cyclone dagger
daisy dawn delta desert diesel dolphin dragon dream drift eagle echo eclipse ember emerald engine
falcon feather fiddle flame flint forest fossil fox galaxy garnet geyser ginger glacier globe
granite gravity guitar harbor hazel helix heron honey horizon hunter indigo iron island ivory
jaguar jasmine jungle kayak kernel kettle lagoon lantern laser lemon lilac lizard lotus lunar
magnet mango maple marble meadow meteor mirror monsoon mosaic mountain nebula needle nickel noble
nomad oasis ocean olive onyx orbit orchid otter oxygen paddle panda pepper phoenix pilot pine
planet plasma pollen prairie prism puzzle quartz quiver rabbit radar rapid raven reef ribbon river
rocket saddle safari saffron sage sailor sapphire scarlet shadow signal silver sketch slate solar
spark spruce squid steam storm summit sunset tango temple thunder tiger timber topaz torch tundra
turtle umbrella valley velvet violet voyage walnut whale willow winter wizard yonder zebra zenith
""".split()

# ----------------------------------------------------------------------------
# ANALYSIS LOGIC
# ----------------------------------------------------------------------------
COMMON_WORDS = ["password", "admin", "qwerty", "letmein", "welcome", "login", "iloveyou",
                "monkey", "dragon", "football", "master", "abc123", "passw0rd", "sunshine"]
KEYBOARD_RUNS = ["qwerty", "asdfgh", "zxcvbn", "qazwsx", "1qaz2wsx"]
LEET = str.maketrans({"4": "a", "@": "a", "3": "e", "1": "i", "0": "o", "5": "s", "$": "s", "7": "t", "!": "i"})


def char_pool_size(pw: str) -> int:
    """Size of the character pool (R) the password draws from."""
    pool = 0
    if re.search(r"[a-z]", pw):
        pool += 26
    if re.search(r"[A-Z]", pw):
        pool += 26
    if re.search(r"\d", pw):
        pool += 10
    if re.search(r"[^A-Za-z0-9]", pw):
        pool += 32
    return pool


def entropy_bits(pw: str) -> float:
    """Cryptographic entropy: H = L * log2(R)."""
    pool = char_pool_size(pw)
    return len(pw) * math.log2(pool) if pw and pool else 0.0


def has_sequence(pw: str, run: int = 4) -> bool:
    """Detect ascending/descending runs such as 1234, abcd, 9876."""
    s = pw.lower()
    for i in range(len(s) - run + 1):
        w = s[i:i + run]
        if not w.isalnum():
            continue
        diffs = {ord(b) - ord(a) for a, b in zip(w, w[1:])}
        if diffs == {1} or diffs == {-1}:
            return True
    return False


def find_patterns(pw: str) -> list:
    """Human-readable warnings for predictable patterns."""
    out = []
    low = pw.lower()
    # also catch "leet" disguises such as 4dm1n@ or p@ssw0rd
    leet_i = low.translate(LEET)
    leet_l = leet_i.replace("i", "l")
    found = [w for w in COMMON_WORDS if w in low or w in leet_i or w in leet_l]
    if found:
        out.append(f"Contains common weak word(s): {', '.join(found)}.")
    if any(k in low for k in KEYBOARD_RUNS):
        out.append("Contains a keyboard pattern (e.g. qwerty, asdfgh).")
    if has_sequence(pw):
        out.append("Contains a sequential run (e.g. 123456, abcd).")
    if re.search(r"(.)\1{3,}", pw):
        out.append("Contains 4+ repeated characters in a row (e.g. aaaa).")
    elif re.search(r"(.{2,4})\1{2,}", pw):
        out.append("Contains a repeating chunk (e.g. abcabcabc).")
    return out


def effective_entropy(pw: str, raw: float, patterns: list) -> float:
    """Penalise raw entropy when predictable patterns are present."""
    eff = raw * (0.7 ** len(patterns))
    if any("common weak word" in p for p in patterns):
        eff = min(eff, 24)
    if len(pw) < 8:
        eff = min(eff, 30)
    return eff


def format_crack_time(bits: float) -> str:
    """Average brute-force time (half the search space) at 10B guesses/sec."""
    if bits <= 0:
        return "Instantly"
    seconds = (2.0 ** (min(bits, 900) - 1)) / GUESSES_PER_SECOND
    if seconds < 1:
        return "Instantly"
    value = seconds
    for name, size in [("second", 60), ("minute", 60), ("hour", 24), ("day", 30.44), ("month", 12)]:
        if value < size:
            n = int(value)
            return f"{n} {name}{'s' if n != 1 else ''}"
        value /= size
    years = value
    if years < 1000:
        n = int(years)
        if n < 400:
            return f"{n} year{'s' if n != 1 else ''}"
        return f"{(n // 100) * 100}+ Years"
    for threshold, label in [(1e18, None), (1e15, "Quadrillion"), (1e12, "Trillion"),
                             (1e9, "Billion"), (1e6, "Million"), (1e3, "Thousand")]:
        if years >= threshold:
            if label is None:
                return "Beyond the age of the universe"
            return f"{years / threshold:,.1f} {label} Years"
    return f"{int(years)} Years"


def tier_for(bits: float):
    for label, color, lo, hi in TIERS:
        if lo <= bits < hi:
            return label, color
    return TIERS[-1][0], TIERS[-1][1]


def bar_pct(bits: float) -> float:
    return max(3.0, min(100.0, bits))  # 100 bits fills the bar


def analyze(pw: str) -> dict:
    checks = {
        "length": len(pw) >= 12,
        "upper": bool(re.search(r"[A-Z]", pw)),
        "lower": bool(re.search(r"[a-z]", pw)),
        "digit": bool(re.search(r"\d", pw)),
        "symbol": bool(re.search(r"[^A-Za-z0-9]", pw)),
    }
    patterns = find_patterns(pw)
    raw = entropy_bits(pw)
    eff = effective_entropy(pw, raw, patterns)
    label, color = tier_for(eff)
    return dict(pw=pw, checks=checks, patterns=patterns, raw=raw, eff=eff, label=label,
                color=color, pct=bar_pct(eff), crack=format_crack_time(eff))


def build_feedback(pw: str, checks: dict, patterns: list) -> list:
    tips = []
    if len(pw) < 12:
        tips.append(f"Add {12 - len(pw)} more character(s) - length is the biggest factor.")
    if not checks["upper"]:
        tips.append("Mix in uppercase letters (A-Z).")
    if not checks["lower"]:
        tips.append("Mix in lowercase letters (a-z).")
    if not checks["digit"]:
        tips.append("Add some numbers (0-9).")
    if not checks["symbol"]:
        tips.append("Add special symbols such as ! @ # $ % ^ & *.")
    if patterns:
        tips.append("Avoid dictionary words, keyboard walks, sequences and repeats.")
    if len(pw) >= 12 and not patterns and all(checks.values()):
        tips.append("Great password! Store it in a password manager and never reuse it.")
    elif len(pw) < 16:
        tips.append("Consider a 4+ word passphrase - long and easy to remember.")
    return tips


# ----------------------------------------------------------------------------
# GENERATORS (cryptographically secure via `secrets`)
# ----------------------------------------------------------------------------
def generate_password(length, upper, lower, digits, symbols) -> str:
    pools = [p for ok, p in ((upper, string.ascii_uppercase), (lower, string.ascii_lowercase),
                             (digits, string.digits), (symbols, GEN_SYMBOLS)) if ok]
    if not pools:
        return ""
    chars = [secrets.choice(p) for p in pools]  # guarantee one char per selected pool
    allchars = "".join(pools)
    chars += [secrets.choice(allchars) for _ in range(length - len(chars))]
    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)


def generate_passphrase(words, sep, capitalize, add_number, add_symbol):
    picked = [secrets.choice(WORDLIST) for _ in range(words)]
    if capitalize:
        picked = [w.capitalize() for w in picked]
    phrase = sep.join(picked)
    bits = words * math.log2(len(WORDLIST))
    if add_number:
        phrase += sep + str(secrets.randbelow(90) + 10)
        bits += math.log2(90)
    if add_symbol:
        phrase += secrets.choice(SYMBOLS)
        bits += math.log2(len(SYMBOLS))
    return phrase, bits


# ----------------------------------------------------------------------------
# UI HELPERS
# ----------------------------------------------------------------------------
def copy_button(text: str, label: str = "📋 Copy", height: int = 46):
    """Client-side clipboard button (runs in the browser, nothing leaves the page)."""
    safe = json.dumps(text).replace("</", "<\\/")
    components.html(
        f"""
        <button id="b" style="width:100%;height:38px;background:{CARD};color:{TEXT};
            border:1px solid {BORDER};border-radius:10px;cursor:pointer;font-size:14px;
            font-family:sans-serif;transition:all .15s;"
            onmouseover="this.style.borderColor='{ACCENT}';this.style.color='{ACCENT}'"
            onmouseout="this.style.borderColor='{BORDER}';this.style.color='{TEXT}'"
            onclick="copyIt()">{label}</button>
        <script>
        const txt = {safe};
        function done() {{
            const b = document.getElementById('b'); const old = b.innerText;
            b.innerText = '✅ Copied!'; setTimeout(() => b.innerText = old, 1500);
        }}
        function copyIt() {{
            if (navigator.clipboard && window.isSecureContext) {{
                navigator.clipboard.writeText(txt).then(done).catch(fallback);
            }} else {{ fallback(); }}
        }}
        function fallback() {{
            const t = document.createElement('textarea'); t.value = txt;
            document.body.appendChild(t); t.select();
            try {{ document.execCommand('copy'); done(); }} catch (e) {{}}
            document.body.removeChild(t);
        }}
        </script>
        """,
        height=height,
    )


def strength_block(label, color, pct, crack, glow_input=False) -> str:
    """Strength pill + gradient bar + estimated crack-time line."""
    extra = ""
    if glow_input:  # tint the password box with the current strength color
        extra = (f"<style>div[data-baseweb='input'] {{ border-color:{color} !important; "
                 f"box-shadow:0 0 18px {rgba(color, .45)} !important; }} "
                 f"div[data-baseweb='input'] input {{ color:{color} !important; }}</style>")
    return hx(f"""
        {extra}
        <div class="fk-row"><b>Your password strength</b>
          <span class="fk-badge" style="background:{color};">{label}</span></div>
        <div class="fk-bar-bg"><div class="fk-bar" style="width:{pct}%;
          background:linear-gradient(90deg,{rgba(color, .55)},{color});
          box-shadow:0 0 14px {rgba(color, .6)};"></div></div>
        <div class="fk-crack">Estimated time to crack : <b>{crack}</b></div>
    """)


def clear_pw():
    st.session_state["pw_input"] = ""


def send_to_checker():
    st.session_state["pw_input"] = st.session_state.get("generated", "")
    st.session_state["sent_notice"] = True


# ----------------------------------------------------------------------------
# NAV + HERO
# ----------------------------------------------------------------------------
HERO_SVG = """
<svg viewBox="0 0 360 300" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="FortiKey abstract security illustration">
 <defs>
  <linearGradient id="orbit" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#9B8CFF"/><stop offset="1" stop-color="#48D9D0"/></linearGradient>
  <linearGradient id="core" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#29234F"/><stop offset="1" stop-color="#142C3D"/></linearGradient>
  <filter id="glow"><feGaussianBlur stdDeviation="9" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
 </defs>
 <circle cx="181" cy="143" r="112" fill="#171D35" stroke="#34345C" stroke-width="1.5"/>
 <circle cx="181" cy="143" r="91" fill="none" stroke="url(#orbit)" stroke-width="1.5" stroke-dasharray="5 9" opacity=".8"/>
 <ellipse cx="181" cy="143" rx="133" ry="48" fill="none" stroke="#48D9D0" stroke-width="1.5" opacity=".45" transform="rotate(-28 181 143)"/>
 <circle cx="181" cy="143" r="68" fill="url(#core)" stroke="#8277E8" stroke-width="1.5"/>
 <path d="M181 93c-22 0-39 17-39 39v13h16v-13c0-13 10-23 23-23s23 10 23 23v13h16v-13c0-22-17-39-39-39Z" fill="url(#orbit)"/>
 <rect x="128" y="139" width="106" height="76" rx="18" fill="#0B1221" stroke="#9B8CFF" stroke-width="2"/>
 <circle cx="181" cy="169" r="9" fill="#48D9D0" filter="url(#glow)"/>
 <path d="M181 178v17" stroke="#48D9D0" stroke-width="7" stroke-linecap="round"/>
 <circle cx="65" cy="83" r="17" fill="#171D35" stroke="#48D9D0" stroke-width="1.5"/>
 <path d="M57 83h16m-6-6 6 6-6 6" fill="none" stroke="#48D9D0" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>
 <circle cx="292" cy="203" r="20" fill="#171D35" stroke="#9B8CFF" stroke-width="1.5"/>
 <path d="M284 203h16m-8-8v16" stroke="#B7ACFF" stroke-width="2.5" stroke-linecap="round"/>
 <circle cx="275" cy="62" r="5" fill="#48D9D0"/><circle cx="91" cy="228" r="4" fill="#9B8CFF"/>
 <rect x="112" y="245" width="138" height="34" rx="17" fill="#151D31" stroke="#34345C"/>
 <text x="181" y="267" text-anchor="middle" fill="#D9D7FF" font-size="11" font-family="Arial" letter-spacing="2.6">PRIVATE BY DESIGN</text>
</svg>
"""

st.markdown(hx(f"""
    <div class="fk-nav">
      <div class="fk-logo"><span class="fk-mark">F</span> Forti<span>Key</span></div>
      <div class="fk-pill">● PRIVATE · LOCAL</div>
    </div>
    <div class="fk-hero">
      <div>
        <div class="fk-kicker">Password intelligence, made simple</div>
        <h1>Protect your digital life.<br><span class="fk-grad">One password at a time.</span></h1>
        <p>Understand password strength, spot predictable patterns, and create stronger credentials — with tools that run locally on your device.</p>
        <span class="fk-chip">01 / Strength analysis</span><span class="fk-chip">02 / Secure generation</span><span class="fk-chip">03 / Local processing</span>
      </div>
      <div class="fk-hero-art">{HERO_SVG}</div>
    </div>
"""), unsafe_allow_html=True)

st.session_state.setdefault("pw_input", "")
st.session_state.setdefault("generated", "")

tab_check, tab_gen, tab_contact = st.tabs(["🛡️ Password Checker", "⚙️ Generator", "👤 Contact"])

# ----------------------------------------------------------------------------
# TAB 1: CHECKER
# ----------------------------------------------------------------------------
with tab_check:
    st.markdown(hx("""
        <div class="fk-tool-head"><h2>Password <span>Audit</span></h2>
        <p>Check the resilience of a password without sending it anywhere.</p></div>
    """), unsafe_allow_html=True)

    if st.session_state.pop("sent_notice", False):
        st.success("Generated password loaded into the checker.")

    with st.container(border=True):
        show = st.toggle("Show password", value=False)
        pw = st.text_input("Evaluate your password", key="pw_input",
                           type="default" if show else "password",
                           placeholder="Type or paste a password, then press Enter…")
        b1, b2 = st.columns(2)
        with b1:
            st.button("🗑️ Clear", on_click=clear_pw, key="clear_btn")
        with b2:
            copy_button(pw, "📋 Copy to Clipboard")

        if pw:
            a = analyze(pw)
            st.markdown(strength_block(a["label"], a["color"], a["pct"], a["crack"], True),
                        unsafe_allow_html=True)

            st.markdown(hx(f"""
                <div class="fk-stats">
                  <div class="fk-stat"><div class="fk-label">Entropy</div>
                    <div class="fk-value" style="color:{ACCENT};">{a['raw']:.1f} bits</div></div>
                  <div class="fk-stat"><div class="fk-label">Length · Pool</div>
                    <div class="fk-value">{len(pw)} · {char_pool_size(pw)}</div></div>
                  <div class="fk-stat"><div class="fk-label">Effective entropy</div>
                    <div class="fk-value" style="color:{a['color']};">{a['eff']:.1f} bits</div></div>
                </div>
            """), unsafe_allow_html=True)
            if a["patterns"]:
                st.caption("Effective entropy = raw entropy reduced for predictable patterns. "
                           "It drives the rating and crack time.")

            items = [("Minimum 12 characters", a["checks"]["length"]),
                     ("Uppercase letters (A-Z)", a["checks"]["upper"]),
                     ("Lowercase letters (a-z)", a["checks"]["lower"]),
                     ("Numbers (0-9)", a["checks"]["digit"]),
                     (f"Special symbols ({SYMBOLS})", a["checks"]["symbol"])]
            cells = "".join(f'<div class="fk-check {"ok" if ok else "bad"}">{"✅" if ok else "❌"} {n}</div>'
                            for n, ok in items)
            st.markdown(f'<div class="fk-label">Criteria checklist</div>'
                        f'<div class="fk-checks">{cells}</div>', unsafe_allow_html=True)

            if a["patterns"]:
                warn = "".join(f'<div class="fk-note fk-warn">⚠️ {p}</div>' for p in a["patterns"])
                st.markdown(f'<div class="fk-label">Pattern &amp; dictionary warnings</div>{warn}',
                            unsafe_allow_html=True)

            tips = "".join(f'<div class="fk-note fk-tip">💡 {t}</div>'
                           for t in build_feedback(pw, a["checks"], a["patterns"]))
            st.markdown(f'<div class="fk-label" style="margin-top:8px;">Recommendations</div>{tips}',
                        unsafe_allow_html=True)
        else:
            st.markdown(strength_block("Waiting…", MUTED, 3, "-"), unsafe_allow_html=True)
            st.caption("Press **Enter** after typing to update the analysis.")

    # ---- Password Strength Table (example passwords, scored by the same engine) ----
    st.markdown('<div class="fk-h2">Password Strength Table</div>', unsafe_allow_html=True)
    GROUPS = [
        ("Fortified", C_FORTIFIED, 80, None, ["Tq8#mZ!4vL@x9Rb2", "R7$kp!Lw2zQ&n5Yd"]),
        ("Strong", C_GOOD, 60, 80, ["Zq4$tn8Lp!w", "bN6!xw2Kc%d"]),
        ("Weak / Fair", C_WEAK, 28, 60, ["mK4$vp9Z", "k3m9xp"]),
        ("Very Weak", C_VERY_WEAK, 0, 28, ["Admin2024", "qwerty12"]),
    ]
    blocks = ""
    for name, col, lo, hi, examples in GROUPS:
        rows = ""
        for ex in examples:
            p = analyze(ex)["pct"]
            rows += hx(f"""
                <div class="fk-ex"><div class="fk-ex-fill" style="width:{p}%;
                  background:linear-gradient(90deg,{rgba(col, .04)},{rgba(col, .38)});
                  border-right:3px solid {col};"></div>
                  <span class="fk-ex-txt">{ex}</span></div>""")
        t_lo = format_crack_time(lo)
        rng = f"{t_lo}+" if hi is None else (t_lo if t_lo == format_crack_time(hi)
                                             else f"{t_lo} → {format_crack_time(hi)}")
        blocks += hx(f"""
            <div class="fk-tier"><div>{rows}</div>
              <div class="fk-panel"><span class="fk-badge" style="background:{col};">{name}</span>
                <small>Estimated time to crack</small><b>{rng}</b></div></div>""")
    st.markdown(f'<div class="fk-tiers">{blocks}</div>', unsafe_allow_html=True)
    st.caption("Example passwords are illustrative. Ratings use FortiKey's own entropy engine "
               "at 10 billion guesses per second.")

    # ---- FAQ ----
    st.markdown('<div class="fk-h2">Password FAQ</div>', unsafe_allow_html=True)
    f1, f2 = st.columns(2)
    with f1:
        with st.expander("Is it safe to type my real password here?"):
            st.write("FortiKey runs on your own computer: nothing is logged, stored or sent to "
                     "any external service. Run it locally with `streamlit run app.py`; if you host "
                     "it on a remote server, your input would travel to that server, so avoid "
                     "testing real passwords in that case.")
        with st.expander("How do you calculate password strength?"):
            st.write("Entropy is `length × log2(pool size)`, where the pool depends on the character "
                     "types used. Predictable patterns (dictionary words, sequences, repeats) lower "
                     "it. Crack time assumes an average of half the search space at 10 billion "
                     "guesses per second.")
    with f2:
        with st.expander("How do I create a strong password?"):
            st.write("Go long (16+ characters), mix character types, avoid personal info and "
                     "dictionary words, and never reuse passwords. A random generated password or a "
                     "4-6 word passphrase works great - try the Generator tab.")
        with st.expander("What's the best way to manage my passwords?"):
            st.write("Use a reputable password manager, enable two-factor authentication wherever "
                     "possible, and use a unique password for every account.")

# ----------------------------------------------------------------------------
# TAB 2: GENERATOR
# ----------------------------------------------------------------------------
with tab_gen:
    st.markdown(hx("""
        <div class="fk-tool-head"><h2>Password <span>Studio</span></h2>
        <p>Create a random password or a memorable passphrase on this device.</p></div>
    """), unsafe_allow_html=True)

    with st.container(border=True):
        mode = st.radio("Mode", ["Random Password", "Memorable Passphrase"], horizontal=True)

        if mode == "Random Password":
            length = st.slider("Length", 8, 64, 20)
            g1, g2 = st.columns(2)
            with g1:
                opt_u = st.checkbox("Uppercase (A-Z)", True)
                opt_l = st.checkbox("Lowercase (a-z)", True)
            with g2:
                opt_d = st.checkbox("Numbers (0-9)", True)
                opt_s = st.checkbox("Symbols (!@#$…)", True)
            if st.button("🎲 Generate Password", key="gen_pw"):
                if not (opt_u or opt_l or opt_d or opt_s):
                    st.warning("Select at least one character type.")
                else:
                    pwd = generate_password(length, opt_u, opt_l, opt_d, opt_s)
                    st.session_state.update(generated=pwd, gen_mode="random",
                                            gen_bits=analyze(pwd)["eff"])
        else:
            words = st.slider("Number of words", 3, 8, 4)
            p1, p2 = st.columns(2)
            with p1:
                sep = st.selectbox("Separator", ["-", ".", "_", " ", ""], index=0)
                cap = st.checkbox("Capitalize words", True)
            with p2:
                add_num = st.checkbox("Append a number", True)
                add_sym = st.checkbox("Append a symbol", True)
            if st.button("🎲 Generate Passphrase", key="gen_pp"):
                phrase, bits = generate_passphrase(words, sep, cap, add_num, add_sym)
                st.session_state.update(generated=phrase, gen_mode="passphrase", gen_bits=bits)

        gen = st.session_state["generated"]
        if gen:
            bits = st.session_state.get("gen_bits", 0.0)
            label, color = tier_for(bits)
            safe_gen = gen.replace("&", "&amp;").replace("<", "&lt;")
            st.markdown(f'<div class="fk-gen"><div class="fk-label">Generated</div>'
                        f'<code>{safe_gen}</code></div>', unsafe_allow_html=True)
            st.markdown(strength_block(label, color, bar_pct(bits), format_crack_time(bits)),
                        unsafe_allow_html=True)
            if st.session_state.get("gen_mode") == "passphrase":
                st.caption(f"≈ {bits:.1f} bits from a {len(WORDLIST)}-word list "
                           "(assumes the attacker knows your method).")
            else:
                st.caption(f"≈ {bits:.1f} bits of entropy.")
            q1, q2 = st.columns(2)
            with q1:
                copy_button(gen, "📋 Copy Password")
            with q2:
                st.button("🛡️ Send to Checker", on_click=send_to_checker, key="send_btn")
            st.caption("After sending, open the **Password Checker** tab to see the full analysis.")

# ----------------------------------------------------------------------------
# TAB 3: CONTACT
# ----------------------------------------------------------------------------
with tab_contact:
    EMAIL = "tamagoxanbi@gmail.com"
    GITHUB = "https://github.com/tamagoxanbi-sudo"

    st.markdown(hx("""
        <div class="fk-profile"><div class="fk-avatar">👨‍💻</div>
          <div><div style="font-size:1.3rem;font-weight:800;">FortiKey Developer</div>
          <div class="fk-label">Built with Python &amp; Streamlit · 100% local</div></div></div>
    """), unsafe_allow_html=True)

    c1, c2 = st.columns(2)
    with c1:
        st.markdown(hx(f"""<div class="fk-linkcard"><div class="fk-label">✉️ Email</div>
            <a href="mailto:{EMAIL}">{EMAIL}</a></div>"""), unsafe_allow_html=True)
        copy_button(EMAIL, "📋 Copy Email")
    with c2:
        st.markdown(hx(f"""<div class="fk-linkcard"><div class="fk-label">🐙 GitHub</div>
            <a href="{GITHUB}" target="_blank" rel="noopener noreferrer">{GITHUB}</a></div>"""),
                    unsafe_allow_html=True)
        copy_button(GITHUB, "📋 Copy GitHub Link")

# ----------------------------------------------------------------------------
# FOOTER
# ----------------------------------------------------------------------------
st.markdown('<div class="fk-footer">🔒 <b>100% Local Processing</b> — Your passwords are never '
            'logged, saved, or sent over the network.</div>', unsafe_allow_html=True)
