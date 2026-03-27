"""
app.py — Local LLM Benchmark Dashboard
Launch: python -m streamlit run app.py
"""

import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st

BASE_DIR    = Path(__file__).parent
RESULTS_PATH = BASE_DIR / "results" / "results.json"

st.set_page_config(page_title="LLM Benchmark", page_icon="⚡", layout="wide")

# ─── CSS ──────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
*, html, body { font-family: 'Inter', sans-serif; box-sizing: border-box; }

/* Layout — zero top gap */
.stApp                                        { background: #f0f2f6; }
.main .block-container                        { padding: 0 2rem 1rem !important; max-width: 100% !important; }
div[data-testid="stMainBlockContainer"]       { padding-top: 0 !important; }
div[data-testid="stMain"]                     { padding-top: 0 !important; }
div[data-testid="stAppViewContainer"]         { padding-top: 0 !important; }
section.main > div:first-child                { padding-top: 0 !important; }
.element-container:first-child                { margin-top: 0 !important; }
header[data-testid="stHeader"]                { display: none !important; }
footer                                        { display: none !important; }
#MainMenu                                     { display: none !important; }

/* Top bar */
.topbar {
    display: flex; align-items: center; justify-content: space-between;
    background: #fff; border-radius: 14px; padding: 14px 22px;
    box-shadow: 0 1px 4px rgba(0,0,0,.08); margin-bottom: 14px;
}
.topbar-title { font-size: 1.25rem; font-weight: 700; color: #1a1a2e; }
.topbar-title span { color: #4361ee; }
.topbar-sub { font-size: 0.78rem; color: #888; margin-top: 2px; }

/* Tabs */
button[data-baseweb="tab"] {
    font-size: 0.85rem !important; font-weight: 500 !important;
    color: #666 !important; padding: 8px 18px !important;
}
button[data-baseweb="tab"][aria-selected="true"] {
    color: #4361ee !important;
    border-bottom: 2px solid #4361ee !important;
}
div[role="tablist"] { border-bottom: 1px solid #e0e0e0; margin-bottom: 14px; }

/* Rank card */
.rcard {
    background: #fff; border-radius: 14px;
    padding: 20px 16px; text-align: center;
    box-shadow: 0 1px 6px rgba(0,0,0,.07);
    transition: transform .15s, box-shadow .15s;
}
.rcard:hover { transform: translateY(-3px); box-shadow: 0 4px 16px rgba(0,0,0,.12); }
.rcard .mname { font-size: 0.9rem; font-weight: 600; color: #333; margin: 6px 0 14px; }
.rcard .val   { font-size: 2rem; font-weight: 700; color: #4361ee; line-height: 1; }
.rcard .unit  { font-size: 0.72rem; color: #999; margin-top: 2px; }
.rcard .pills { margin-top: 12px; }
.pill {
    display: inline-block; background: #f0f2f6; border-radius: 20px;
    padding: 3px 10px; font-size: 0.7rem; color: #555; margin: 2px;
}
.score-bar-wrap { margin-top: 12px; background: #f0f2f6; border-radius: 99px; height: 6px; overflow: hidden; }
.score-bar      { height: 6px; border-radius: 99px; background: linear-gradient(90deg,#4361ee,#7209b7); }
.score-label    { font-size: 0.68rem; color: #999; margin-top: 4px; }

/* Winner row */
div[data-testid="stMetric"] {
    background: #fff; border-radius: 10px; padding: 10px 16px;
    box-shadow: 0 1px 4px rgba(0,0,0,.06);
}
div[data-testid="stMetricLabel"] p { color: #666; font-size: 0.78rem; }
div[data-testid="stMetricValue"]   { color: #1a1a2e; font-size: 1.1rem; font-weight: 600; }

/* Button */
div[data-testid="stButton"] > button {
    background: #4361ee; color: #fff !important; border: none !important;
    border-radius: 10px; font-weight: 600; font-size: 0.86rem; padding: 9px 20px;
    transition: background .2s, transform .1s;
}
div[data-testid="stButton"] > button:hover { background: #3451d1; transform: translateY(-1px); }

/* Chart label */
.clabel { font-size: 0.82rem; font-weight: 600; color: #333; margin-bottom: 2px; }
.cmeta  { font-size: 0.72rem; color: #999; margin-bottom: 8px; }

/* Table */
div[data-testid="stDataFrame"] { background:#fff; border-radius:12px;
    overflow:hidden; box-shadow:0 1px 4px rgba(0,0,0,.06); }

/* Download */
div[data-testid="stDownloadButton"] > button {
    background: #f0f2f6 !important; color: #333 !important;
    border: 1px solid #ddd !important; border-radius: 8px;
    font-size: 0.8rem; padding: 6px 14px;
}

/* About card */
.acard {
    background: #fff; border-radius: 12px; padding: 16px 20px;
    box-shadow: 0 1px 4px rgba(0,0,0,.06); margin-bottom: 12px;
    font-size: 0.84rem; color: #444; line-height: 1.65;
}
.acard h4 { color: #4361ee; margin: 0 0 8px; font-size: 0.88rem; }

/* Sidebar — hide entirely */
section[data-testid="stSidebar"] { display: none !important; }
</style>
""", unsafe_allow_html=True)


# ─── Helpers ──────────────────────────────────────────────────────────────────
def load_results():
    if not RESULTS_PATH.exists():
        return None, None
    try:
        data = json.loads(RESULTS_PATH.read_text(encoding="utf-8"))
        ts = None
        if raw := data.get("timestamp"):
            try:   ts = datetime.fromisoformat(raw).strftime("%d %b %Y, %H:%M")
            except: ts = raw
        return data.get("results", {}), ts
    except Exception:
        return None, None


def to_df(results: dict) -> pd.DataFrame:
    rows = []
    for model, m in results.items():
        if m:
            rows.append({"Model": model,
                         "Tokens/sec":  m.get("tokens_per_sec", 0),
                         "TTFT (s)":    m.get("ttft", 0),
                         "Total (s)":   m.get("total_time", 0),
                         "Memory (MB)": m.get("memory_mb", 0)})
    return pd.DataFrame(rows)


def rank_df(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty: return df
    d = df.copy()
    def hi(c): mx,mn=c.max(),c.min(); return (c-mn)/(mx-mn) if mx>mn else pd.Series(.5,index=c.index)
    def lo(c): return 1-hi(c)
    d["Score"] = (hi(d["Tokens/sec"])*.40 + lo(d["TTFT (s)"])*.30 +
                  lo(d["Memory (MB)"])*.20 + lo(d["Total (s)"])*.10) * 100
    d["Score"] = d["Score"].round(1)
    d["Rank"]  = d["Score"].rank(ascending=False, method="min").astype(int)
    return d.sort_values("Rank").reset_index(drop=True)


def run_bench(live_ph) -> bool:
    script = BASE_DIR / "benchmark.py"
    env = {**os.environ, "PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf-8"}
    log: list[str] = []
    if "last_log" not in st.session_state:
        st.session_state["last_log"] = []
    try:
        proc = subprocess.Popen([sys.executable, "-u", str(script)],
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, encoding="utf-8", errors="replace", env=env)
        for line in iter(proc.stdout.readline, ""):
            s = line.rstrip()
            if s: log.append(s)
            live_ph.code("\n".join(log[-30:]), language="text")
        proc.wait()
        st.session_state["last_log"] = log
        return proc.returncode == 0
    except Exception as e:
        st.session_state["last_log"] = [str(e)]
        st.error(str(e)); return False


# ─── Data ─────────────────────────────────────────────────────────────────────
results, ts = load_results()
df = rank_df(to_df(results)) if results else pd.DataFrame()

# ─── Top bar ──────────────────────────────────────────────────────────────────
col_title, col_btn = st.columns([5, 1])
with col_title:
    sub = f"Last run: {ts}" if ts else "No results yet"
    st.markdown(f"""
    <div class="topbar">
      <div>
        <div class="topbar-title">⚡ <span>LLM</span> Benchmark</div>
        <div class="topbar-sub">{sub}</div>
      </div>
    </div>""", unsafe_allow_html=True)

with col_btn:
    st.markdown("<div style='height:14px'></div>", unsafe_allow_html=True)
    run = st.button("🚀 Run Benchmark", use_container_width=True)

if run:
    st.session_state["ran_once"] = True
    live_ph = st.empty()
    with st.spinner("Running benchmark…"):
        ok = run_bench(live_ph)
    live_ph.empty()
    if ok:
        st.toast("Done!", icon="✅")
        results, ts = load_results()
        df = rank_df(to_df(results)) if results else pd.DataFrame()
    else:
        st.toast("Failed — see Logs tab.", icon="❌")

# ─── Empty state ──────────────────────────────────────────────────────────────
if df.empty:
    st.markdown("""
    <div style="text-align:center;padding:80px 0;color:#aaa;">
        <div style="font-size:3rem">📭</div>
        <div style="font-size:1rem;color:#444;margin-top:10px;font-weight:600;">No results yet</div>
        <div style="font-size:0.85rem;margin-top:4px;">Click <b style="color:#4361ee">Run Benchmark</b> to start.</div>
    </div>""", unsafe_allow_html=True)
    st.stop()

# ─── Tabs (Logs tab only after first run) ────────────────────────────────────
ran_once = st.session_state.get("ran_once", False)

if ran_once:
    t1, t2, t3, t4, t5 = st.tabs(["📊 Overview", "📈 Charts", "📋 Table", "📡 Logs", "ℹ️ About"])
else:
    _tabs = st.tabs(["📊 Overview", "📈 Charts", "📋 Table", "ℹ️ About"])
    t1, t2, t3, t5 = _tabs
    t4 = None  # Logs not shown yet

MEDALS = {1: "🥇", 2: "🥈", 3: "🥉"}

# ── Overview ──────────────────────────────────────────────────────────────────
with t1:
    # Winner callouts
    m1, m2, m3 = st.columns(3)
    m1.metric("🏆 Best Overall",   df.iloc[0]["Model"])
    m2.metric("⚡ Fastest TTFT",    df.loc[df["TTFT (s)"].idxmin(), "Model"])
    m3.metric("💾 Lowest Memory",   df.loc[df["Memory (MB)"].idxmin(), "Model"])

    st.markdown("<div style='height:10px'></div>", unsafe_allow_html=True)

    # Rank cards
    cols = st.columns(len(df))
    for col, (_, row) in zip(cols, df.iterrows()):
        rank  = int(row["Rank"])
        score = float(row["Score"])
        medal = MEDALS.get(rank, f"#{rank}")
        col.markdown(f"""
        <div class="rcard">
            <div style="font-size:1.6rem">{medal}</div>
            <div class="mname">{row['Model']}</div>
            <div class="val">{row['Tokens/sec']:.1f}</div>
            <div class="unit">tok / sec</div>
            <div class="pills">
                <span class="pill">TTFT {row['TTFT (s)']:.3f}s</span>
                <span class="pill">Mem {row['Memory (MB)']:.1f}MB</span>
            </div>
            <div class="score-bar-wrap">
                <div class="score-bar" style="width:{score}%"></div>
            </div>
            <div class="score-label">Score {score:.0f} / 100</div>
        </div>""", unsafe_allow_html=True)

# ── Charts ────────────────────────────────────────────────────────────────────
with t2:
    H = 170
    c1, c2 = st.columns(2)
    with c1:
        st.markdown('<p class="clabel">Tokens / sec</p><p class="cmeta">Higher is better</p>', unsafe_allow_html=True)
        st.bar_chart(df.set_index("Model")[["Tokens/sec"]], color="#4361ee", height=H)
    with c2:
        st.markdown('<p class="clabel">Time to First Token (s)</p><p class="cmeta">Lower is better</p>', unsafe_allow_html=True)
        st.bar_chart(df.set_index("Model")[["TTFT (s)"]], color="#f72585", height=H)
    c3, c4 = st.columns(2)
    with c3:
        st.markdown('<p class="clabel">Memory (MB)</p><p class="cmeta">Lower is better</p>', unsafe_allow_html=True)
        st.bar_chart(df.set_index("Model")[["Memory (MB)"]], color="#7209b7", height=H)
    with c4:
        st.markdown('<p class="clabel">Total Time (s)</p><p class="cmeta">Lower is better</p>', unsafe_allow_html=True)
        st.bar_chart(df.set_index("Model")[["Total (s)"]], color="#3a0ca3", height=H)

# ── Table ─────────────────────────────────────────────────────────────────────
with t3:
    disp = df[["Rank","Model","Score","Tokens/sec","TTFT (s)","Total (s)","Memory (MB)"]].copy()
    for col in ["Tokens/sec","TTFT (s)","Total (s)","Memory (MB)"]:
        disp[col] = disp[col].map("{:.3f}".format)
    disp["Score"] = disp["Score"].map("{:.1f}".format)
    st.dataframe(disp, use_container_width=True, hide_index=True, height=260)
    csv = df.drop(columns=["Rank","Score"]).to_csv(index=False).encode("utf-8")
    st.download_button("Download CSV", csv, "benchmark_results.csv", "text/csv")

# ── Logs (only rendered when tab exists) ─────────────────────────────────────
if t4 is not None:
    with t4:
        log_lines = st.session_state.get("last_log", [])
        if log_lines:
            st.code("\n".join(log_lines), language="text")
        else:
            st.info("No output captured from this run.")

# ── About ─────────────────────────────────────────────────────────────────────
with t5:
    a1, a2 = st.columns(2)
    with a1:
        st.markdown("""
        <div class="acard"><h4>What is this?</h4>
        Benchmarks local Ollama LLMs on identical prompts and compares
        throughput, latency, and memory usage on your own machine.</div>
        <div class="acard"><h4>Scoring</h4>
        Composite score (0–100): Tokens/sec 40% + TTFT 30% + Memory 20% + Total time 10%.</div>
        """, unsafe_allow_html=True)
    with a2:
        st.markdown("""
        <div class="acard"><h4>Add models</h4>
        Edit <code>config/models.yaml</code> — one model name per line.</div>
        <div class="acard"><h4>Add prompts</h4>
        Edit <code>prompts.txt</code> — one prompt per line.
        Results are averaged across all prompts per model.</div>
        """, unsafe_allow_html=True)
