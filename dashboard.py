"""
4-кезең: Visualization — HTML Dashboard генераторы
Matplotlib + Jinja2 тәсілінсіз таза Python + base64 суреттер
"""
import sqlite3
import json
import base64
import io
import os
from datetime import datetime

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np

# ── Деректерді алу ──────────────────────────────────────────
def get_conn():
    return sqlite3.connect("data/streaming.db")


def fetch(sql, params=()):
    conn = get_conn()
    conn.row_factory = sqlite3.Row
    rows = [dict(r) for r in conn.execute(sql, params).fetchall()]
    conn.close()
    return rows


# ── Стиль ───────────────────────────────────────────────────
DARK_BG    = "#0E1117"
CARD_BG    = "#1A1F2E"
ACCENT     = "#6C63FF"
ACCENT2    = "#FF6584"
ACCENT3    = "#43D9AD"
TEXT_WHITE = "#F0F0F0"
TEXT_GRAY  = "#9AA0AD"

def style_ax(ax, bg=CARD_BG):
    ax.set_facecolor(bg)
    ax.tick_params(colors=TEXT_GRAY, labelsize=9)
    ax.xaxis.label.set_color(TEXT_GRAY)
    ax.yaxis.label.set_color(TEXT_GRAY)
    for spine in ax.spines.values():
        spine.set_edgecolor("#2A2F3E")
    ax.grid(axis="y", color="#2A2F3E", linewidth=0.6, alpha=0.7)
    ax.set_axisbelow(True)


def fig_to_b64(fig) -> str:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=130, bbox_inches="tight",
                facecolor=DARK_BG, edgecolor="none")
    buf.seek(0)
    plt.close(fig)
    return base64.b64encode(buf.read()).decode()


# ── Диаграмма 1: TOP-10 орындаушылар (бағандық) ────────────
def chart_top_artists() -> str:
    rows = fetch("""
        SELECT t.artistName,
               SUM(sl.playbackDurationSec)/3600.0 AS total_hours,
               COUNT(sl.logId) AS plays
        FROM StreamLogs sl JOIN Tracks t ON sl.trackId=t.trackId
        GROUP BY t.artistName ORDER BY plays DESC LIMIT 10
    """)
    names  = [r["artistName"].split()[-1] for r in rows]   # фамилия ғана
    plays  = [r["plays"] for r in rows]
    hours  = [round(r["total_hours"], 1) for r in rows]

    fig, ax = plt.subplots(figsize=(9, 4.5))
    fig.patch.set_facecolor(DARK_BG)
    style_ax(ax)

    colors = [ACCENT if i == 0 else "#4B4F6B" for i in range(len(names))]
    bars = ax.barh(names[::-1], plays[::-1], color=colors[::-1],
                   height=0.6, edgecolor="none")

    for bar, val in zip(bars, plays[::-1]):
        ax.text(bar.get_width() + 10, bar.get_y() + bar.get_height()/2,
                f"{val:,}", va="center", color=TEXT_WHITE, fontsize=8.5, fontweight="bold")

    ax.set_xlabel("Ойнату саны", color=TEXT_GRAY)
    ax.set_title("🎵 TOP-10 орындаушылар (тыңдау көлемі)", color=TEXT_WHITE,
                 fontsize=13, fontweight="bold", pad=14)
    ax.set_xlim(0, max(plays) * 1.15)
    fig.tight_layout()
    return fig_to_b64(fig)


# ── Диаграмма 2: 24-сағаттық белсенділік (сызықтық) ────────
def chart_hourly_activity() -> str:
    rows = fetch("""
        SELECT CAST(strftime('%H', timestamp) AS INTEGER) AS hour,
               COUNT(logId)           AS plays,
               COUNT(DISTINCT userId) AS users
        FROM StreamLogs
        GROUP BY strftime('%H', timestamp)
        ORDER BY hour
    """)
    hours = [r["hour"] for r in rows]
    plays = [r["plays"] for r in rows]
    users = [r["users"] for r in rows]

    fig, ax1 = plt.subplots(figsize=(10, 4))
    fig.patch.set_facecolor(DARK_BG)
    style_ax(ax1)

    ax1.fill_between(hours, plays, alpha=0.25, color=ACCENT)
    ax1.plot(hours, plays, color=ACCENT, linewidth=2.5, marker="o",
             markersize=4, label="Ойнату саны")

    ax2 = ax1.twinx()
    ax2.set_facecolor(CARD_BG)
    ax2.plot(hours, users, color=ACCENT3, linewidth=2, linestyle="--",
             marker="s", markersize=3.5, label="Белсенді пайдаланушылар")
    ax2.tick_params(colors=TEXT_GRAY, labelsize=9)
    ax2.spines["right"].set_edgecolor("#2A2F3E")
    ax2.yaxis.label.set_color(ACCENT3)

    # Шарықтау сағатын белгілеу
    peak_h = hours[plays.index(max(plays))]
    ax1.axvline(peak_h, color=ACCENT2, linewidth=1.2, linestyle=":", alpha=0.8)
    ax1.text(peak_h + 0.3, max(plays) * 0.95,
             f"Шарық: {peak_h:02d}:00", color=ACCENT2, fontsize=8.5)

    ax1.set_xlabel("Сағат (0–23)", color=TEXT_GRAY)
    ax1.set_ylabel("Ойнату саны", color=ACCENT)
    ax2.set_ylabel("Пайдаланушылар", color=ACCENT3)
    ax1.set_title("⚡ 24-сағаттық пайдаланушылар белсенділігі",
                  color=TEXT_WHITE, fontsize=13, fontweight="bold", pad=14)
    ax1.set_xticks(range(0, 24, 2))
    ax1.set_xticklabels([f"{h:02d}:00" for h in range(0, 24, 2)], rotation=35, fontsize=8)

    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2,
               facecolor=CARD_BG, edgecolor="#2A2F3E",
               labelcolor=TEXT_WHITE, fontsize=9, loc="upper left")

    fig.tight_layout()
    return fig_to_b64(fig)


# ── Диаграмма 3: Құрылғы үлесі (дөңгелек) ─────────────────
def chart_device_pie() -> str:
    rows = fetch("""
        SELECT deviceType, COUNT(*) AS cnt
        FROM StreamLogs GROUP BY deviceType ORDER BY cnt DESC
    """)
    labels = []
    kaz_labels = {"mobile": "Мобильді", "desktop": "Дербес ДК",
                  "tv": "Смарт ТВ", "tablet": "Планшет", "unknown": "Белгісіз"}
    sizes  = []
    for r in rows:
        labels.append(kaz_labels.get(r["deviceType"], r["deviceType"]))
        sizes.append(r["cnt"])

    palette = [ACCENT, ACCENT3, ACCENT2, "#FFB347", "#9AA0AD"]

    fig, ax = plt.subplots(figsize=(6, 5.2))
    fig.patch.set_facecolor(DARK_BG)
    ax.set_facecolor(DARK_BG)

    wedges, texts, autotexts = ax.pie(
        sizes, labels=None, colors=palette[:len(sizes)],
        autopct="%1.1f%%", startangle=140,
        wedgeprops=dict(edgecolor=DARK_BG, linewidth=2.5),
        pctdistance=0.78
    )
    for at in autotexts:
        at.set_color(TEXT_WHITE)
        at.set_fontsize(9)
        at.set_fontweight("bold")

    legend_patches = [
        mpatches.Patch(color=palette[i], label=f"{labels[i]}  ({sizes[i]:,})")
        for i in range(len(labels))
    ]
    ax.legend(handles=legend_patches, loc="lower center",
              bbox_to_anchor=(0.5, -0.12), ncol=2,
              facecolor=CARD_BG, edgecolor="#2A2F3E",
              labelcolor=TEXT_WHITE, fontsize=9)

    ax.set_title("📱 Құрылғы түрлерінің танымалдығы",
                 color=TEXT_WHITE, fontsize=13, fontweight="bold", pad=14)
    fig.tight_layout()
    return fig_to_b64(fig)


# ── KPI карточкалары ────────────────────────────────────────
def get_kpis() -> dict:
    conn = get_conn()
    cur  = conn.cursor()

    total_plays  = cur.execute("SELECT COUNT(*) FROM StreamLogs").fetchone()[0]
    total_hours  = cur.execute("SELECT ROUND(SUM(playbackDurationSec)/3600.0,1) FROM StreamLogs").fetchone()[0]
    unique_users = cur.execute("SELECT COUNT(DISTINCT userId) FROM StreamLogs").fetchone()[0]
    unique_tracks= cur.execute("SELECT COUNT(DISTINCT trackId) FROM StreamLogs").fetchone()[0]
    top_artist   = cur.execute("""
        SELECT t.artistName, COUNT(*) c
        FROM StreamLogs sl JOIN Tracks t ON sl.trackId=t.trackId
        GROUP BY t.artistName ORDER BY c DESC LIMIT 1
    """).fetchone()
    peak_hour = cur.execute("""
        SELECT CAST(strftime('%H',timestamp) AS INT) h, COUNT(*) c
        FROM StreamLogs GROUP BY h ORDER BY c DESC LIMIT 1
    """).fetchone()

    conn.close()
    return {
        "total_plays":   f"{total_plays:,}",
        "total_hours":   f"{total_hours:,}",
        "unique_users":  f"{unique_users:,}",
        "unique_tracks": f"{unique_tracks:,}",
        "top_artist":    top_artist[0] if top_artist else "—",
        "peak_hour":     f"{peak_hour[0]:02d}:00" if peak_hour else "—",
    }


# ── HTML Dashboard ──────────────────────────────────────────
def build_dashboard():
    print("📊 Деректер жиналуда...")
    kpis    = get_kpis()
    img1    = chart_top_artists()
    img2    = chart_hourly_activity()
    img3    = chart_device_pie()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")

    html = f"""<!DOCTYPE html>
<html lang="kk">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Media Streaming Dashboard</title>
<style>
  @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;600;700&display=swap');

  *, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}

  :root {{
    --bg:      {DARK_BG};
    --card:    {CARD_BG};
    --accent:  {ACCENT};
    --a2:      {ACCENT2};
    --a3:      {ACCENT3};
    --text:    {TEXT_WHITE};
    --muted:   {TEXT_GRAY};
    --border:  #2A2F3E;
    --radius:  14px;
  }}

  body {{
    background: var(--bg);
    color: var(--text);
    font-family: 'Inter', sans-serif;
    min-height: 100vh;
  }}

  /* ── Header ── */
  header {{
    background: linear-gradient(135deg, #1A1F2E 0%, #12172A 100%);
    border-bottom: 1px solid var(--border);
    padding: 22px 36px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    position: sticky; top: 0; z-index: 100;
    backdrop-filter: blur(8px);
  }}
  .logo {{ display: flex; align-items: center; gap: 14px; }}
  .logo-icon {{
    width: 44px; height: 44px; border-radius: 12px;
    background: linear-gradient(135deg, var(--accent), var(--a2));
    display: flex; align-items: center; justify-content: center;
    font-size: 22px;
  }}
  .logo h1 {{ font-size: 20px; font-weight: 700; letter-spacing: -.4px; }}
  .logo p  {{ font-size: 12px; color: var(--muted); margin-top: 2px; }}
  .badge {{
    background: var(--border); border-radius: 20px;
    padding: 6px 14px; font-size: 12px; color: var(--muted);
  }}

  /* ── Layout ── */
  .container {{ max-width: 1200px; margin: 0 auto; padding: 32px 24px; }}

  /* ── KPI row ── */
  .kpi-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
    gap: 16px; margin-bottom: 32px;
  }}
  .kpi-card {{
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 22px 20px;
    position: relative; overflow: hidden;
    transition: transform .2s, box-shadow .2s;
  }}
  .kpi-card:hover {{ transform: translateY(-3px); box-shadow: 0 8px 24px rgba(108,99,255,.15); }}
  .kpi-card::before {{
    content: ''; position: absolute; top: 0; left: 0; right: 0;
    height: 3px;
    background: linear-gradient(90deg, var(--accent), var(--a3));
  }}
  .kpi-label {{ font-size: 11px; color: var(--muted); text-transform: uppercase; letter-spacing: .8px; margin-bottom: 10px; }}
  .kpi-value {{ font-size: 28px; font-weight: 700; line-height: 1; }}
  .kpi-icon  {{ font-size: 28px; margin-bottom: 8px; }}

  /* ── Section titles ── */
  .section-title {{
    font-size: 17px; font-weight: 600; margin-bottom: 18px; margin-top: 8px;
    color: var(--text); display: flex; align-items: center; gap: 8px;
  }}
  .section-title::after {{
    content: ''; flex: 1; height: 1px; background: var(--border); margin-left: 12px;
  }}

  /* ── Chart cards ── */
  .charts-row {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 20px; margin-bottom: 20px;
  }}
  .charts-row.full {{ grid-template-columns: 1fr; }}
  .chart-card {{
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 20px;
    transition: box-shadow .2s;
  }}
  .chart-card:hover {{ box-shadow: 0 6px 20px rgba(0,0,0,.3); }}
  .chart-card img {{ width: 100%; border-radius: 8px; display: block; }}

  /* ── Stats table ── */
  .stats-table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
  .stats-table th {{
    text-align: left; padding: 10px 14px;
    color: var(--muted); font-weight: 600; font-size: 11px;
    text-transform: uppercase; letter-spacing: .6px;
    border-bottom: 1px solid var(--border);
  }}
  .stats-table td {{
    padding: 11px 14px; border-bottom: 1px solid var(--border);
    color: var(--text);
  }}
  .stats-table tr:last-child td {{ border-bottom: none; }}
  .stats-table tr:hover td {{ background: rgba(108,99,255,.05); }}
  .rank {{ color: var(--accent); font-weight: 700; }}

  /* ── Footer ── */
  footer {{
    text-align: center; padding: 28px; color: var(--muted); font-size: 12px;
    border-top: 1px solid var(--border); margin-top: 40px;
  }}
</style>
</head>
<body>

<header>
  <div class="logo">
    <div class="logo-icon">🎵</div>
    <div>
      <h1>StreamAnalytics</h1>
      <p>Media Streaming Dashboard</p>
    </div>
  </div>
  <span class="badge">🕐 {now_str} жаңартылды</span>
</header>

<main class="container">

  <!-- KPI карточкалары -->
  <div class="kpi-grid">
    <div class="kpi-card">
      <div class="kpi-icon">▶️</div>
      <div class="kpi-label">Жалпы ойнату</div>
      <div class="kpi-value" style="color:var(--accent)">{kpis['total_plays']}</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-icon">⏱️</div>
      <div class="kpi-label">Стриминг сағаты</div>
      <div class="kpi-value" style="color:var(--a3)">{kpis['total_hours']}</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-icon">👥</div>
      <div class="kpi-label">Белсенді тыңдаушылар</div>
      <div class="kpi-value" style="color:var(--a2)">{kpis['unique_users']}</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-icon">🎧</div>
      <div class="kpi-label">Бірегей тректер</div>
      <div class="kpi-value">{kpis['unique_tracks']}</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-icon">🏆</div>
      <div class="kpi-label">Үздік орындаушы</div>
      <div class="kpi-value" style="font-size:15px;margin-top:4px">{kpis['top_artist']}</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-icon">⚡</div>
      <div class="kpi-label">Шарықтау сағаты</div>
      <div class="kpi-value" style="color:#FFB347">{kpis['peak_hour']}</div>
    </div>
  </div>

  <!-- TOP-10 орындаушылар -->
  <p class="section-title">📊 Танымалдылық рейтингі</p>
  <div class="charts-row full">
    <div class="chart-card">
      <img src="data:image/png;base64,{img1}" alt="Top Artists">
    </div>
  </div>

  <!-- Белсенділік + Құрылғы -->
  <p class="section-title">📈 Уақыттық талдау</p>
  <div class="charts-row full">
    <div class="chart-card">
      <img src="data:image/png;base64,{img2}" alt="Hourly Activity">
    </div>
  </div>

  <p class="section-title">📱 Құрылғы аналитикасы</p>
  <div class="charts-row">
    <div class="chart-card">
      <img src="data:image/png;base64,{img3}" alt="Device Pie">
    </div>
    <div class="chart-card">
      <p style="font-size:13px;color:var(--muted);margin-bottom:14px">Құрылғы бойынша орташа тыңдау ұзақтығы</p>
      <table class="stats-table">
        <thead><tr>
          <th>#</th><th>Құрылғы</th><th>Ойнату</th><th>Орт. ұзақтық</th><th>Үлес</th>
        </tr></thead>
        <tbody id="device-rows">
          <!-- JS толтырады -->
        </tbody>
      </table>
    </div>
  </div>

</main>

<footer>
  StreamAnalytics &copy; 2026 · Барлық деректер {now_str} жағдайына сай · 
  Media Streaming Dashboard v1.0
</footer>

<script>
// Құрылғы кестесін толтыру
const deviceData = {json.dumps(fetch_device_json())};
const kaz = {{mobile:"Мобильді",desktop:"Дербес ДК",tv:"Смарт ТВ",tablet:"Планшет",unknown:"Белгісіз"}};
const tbody = document.getElementById("device-rows");
deviceData.forEach((r,i) => {{
  const icons = {{mobile:"📱",desktop:"💻",tv:"📺",tablet:"⬜",unknown:"❓"}};
  const row = `<tr>
    <td class="rank">${{i+1}}</td>
    <td>${{icons[r.deviceType]||""}} ${{kaz[r.deviceType]||r.deviceType}}</td>
    <td>${{Number(r.total_plays).toLocaleString()}}</td>
    <td>${{r.avg_duration_sec}}с (${{r.avg_duration_min}}м)</td>
    <td><strong>${{r.share_pct}}%</strong></td>
  </tr>`;
  tbody.insertAdjacentHTML("beforeend", row);
}});
</script>
</body>
</html>"""
    return html


def fetch_device_json():
    return fetch("""
        SELECT deviceType,
               COUNT(logId)                            AS total_plays,
               ROUND(AVG(playbackDurationSec), 1)     AS avg_duration_sec,
               ROUND(AVG(playbackDurationSec)/60.0,2) AS avg_duration_min,
               ROUND(COUNT(logId)*100.0/(SELECT COUNT(*) FROM StreamLogs),1) AS share_pct
        FROM StreamLogs GROUP BY deviceType ORDER BY total_plays DESC
    """)


if __name__ == "__main__":
    print("=" * 55)
    print("  4-КЕЗЕҢ: DASHBOARD ЖАСАЛУДА")
    print("=" * 55)

    html = build_dashboard()
    out  = "docs/dashboard.html"
    os.makedirs("docs", exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write(html)

    size_kb = os.path.getsize(out) / 1024
    print(f"\n✅ Dashboard жасалды: {out}  ({size_kb:.0f} KB)")
