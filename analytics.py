"""
3-кезең: Аналитикалық өңдеу және агрегация
5 SQL-сұраныс SQLite арқылы іске асырылады
"""
import sqlite3
from datetime import datetime, date


def get_conn(db_path="data/streaming.db"):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


# ── Сұраныс 1: TOP-10 тректер ──────────────────────────────
Q1_TOP10_TRACKS = """
SELECT
    t.trackId,
    t.trackTitle,
    t.artistName,
    t.genre,
    COUNT(sl.logId)                          AS play_count,
    ROUND(AVG(sl.playbackDurationSec), 1)    AS avg_duration_sec,
    SUM(sl.playbackDurationSec)              AS total_stream_sec
FROM StreamLogs sl
JOIN Tracks t ON sl.trackId = t.trackId
WHERE strftime('%Y-%m', sl.timestamp) = strftime('%Y-%m', 'now')
GROUP BY t.trackId, t.trackTitle, t.artistName, t.genre
ORDER BY play_count DESC
LIMIT 10
"""

# ── Сұраныс 2: Орындаушы бойынша жалпы стриминг ────────────
Q2_ARTIST_STREAMING = """
SELECT
    t.artistName,
    COUNT(sl.logId)                                 AS total_plays,
    COUNT(DISTINCT sl.userId)                       AS unique_listeners,
    SUM(sl.playbackDurationSec)                     AS total_seconds,
    ROUND(SUM(sl.playbackDurationSec) / 3600.0, 2) AS total_hours,
    ROUND(AVG(sl.playbackDurationSec), 1)           AS avg_sec_per_play,
    COUNT(DISTINCT sl.trackId)                      AS track_count
FROM StreamLogs sl
JOIN Tracks t ON sl.trackId = t.trackId
GROUP BY t.artistName
ORDER BY total_seconds DESC
"""

# ── Сұраныс 3: Шарықтау сағаттары ──────────────────────────
Q3_PEAK_HOURS = """
SELECT
    CAST(strftime('%H', timestamp) AS INTEGER) AS hour_of_day,
    COUNT(logId)                               AS total_plays,
    COUNT(DISTINCT userId)                     AS unique_users,
    SUM(playbackDurationSec)                   AS total_stream_sec,
    ROUND(AVG(playbackDurationSec), 1)         AS avg_duration_sec
FROM StreamLogs
GROUP BY strftime('%H', timestamp)
ORDER BY hour_of_day
"""

# ── Сұраныс 4: Retention — күнделікті белсенді пайдаланушылар
Q4_RETENTION = """
WITH recent AS (
    SELECT
        userId,
        date(timestamp) AS play_date,
        CAST(strftime('%w', timestamp) AS INTEGER) AS day_of_week
    FROM StreamLogs
    WHERE date(timestamp) >= date('now', '-7 days')
),
daily_users AS (
    SELECT
        day_of_week,
        CASE day_of_week
            WHEN 0 THEN 'Жексенбі'
            WHEN 1 THEN 'Дүйсенбі'
            WHEN 2 THEN 'Сейсенбі'
            WHEN 3 THEN 'Сәрсенбі'
            WHEN 4 THEN 'Бейсенбі'
            WHEN 5 THEN 'Жұма'
            WHEN 6 THEN 'Сенбі'
        END AS day_name,
        COUNT(DISTINCT userId) AS active_users,
        COUNT(*) AS total_plays
    FROM recent
    GROUP BY day_of_week
)
SELECT
    day_of_week,
    day_name,
    active_users,
    total_plays,
    ROUND(active_users * 100.0 / (SELECT COUNT(DISTINCT userId) FROM Users), 2) AS pct_of_users
FROM daily_users
ORDER BY day_of_week
"""

# ── Сұраныс 5: Құрылғы бойынша орташа ұзақтық ─────────────
Q5_DEVICE_DURATION = """
SELECT
    deviceType,
    COUNT(logId)                           AS total_plays,
    COUNT(DISTINCT userId)                 AS unique_users,
    ROUND(AVG(playbackDurationSec), 2)     AS avg_duration_sec,
    ROUND(AVG(playbackDurationSec)/60.0, 2) AS avg_duration_min,
    MIN(playbackDurationSec)               AS min_duration_sec,
    MAX(playbackDurationSec)               AS max_duration_sec,
    ROUND(
        COUNT(logId) * 100.0 /
        (SELECT COUNT(*) FROM StreamLogs), 2
    ) AS share_pct
FROM StreamLogs
GROUP BY deviceType
ORDER BY total_plays DESC
"""


def run_all(db_path="data/streaming.db") -> dict:
    conn = get_conn(db_path)
    results = {}

    queries = {
        "top10_tracks":      Q1_TOP10_TRACKS,
        "artist_streaming":  Q2_ARTIST_STREAMING,
        "peak_hours":        Q3_PEAK_HOURS,
        "retention":         Q4_RETENTION,
        "device_duration":   Q5_DEVICE_DURATION,
    }

    for name, sql in queries.items():
        cur = conn.execute(sql)
        results[name] = [dict(row) for row in cur.fetchall()]

    conn.close()
    return results


if __name__ == "__main__":
    print("=" * 55)
    print("  3-КЕЗЕҢ: АНАЛИТИКАЛЫҚ ӨҢДЕУ")
    print("=" * 55)

    data = run_all()

    print("\n📊 Сұраныс 1 — TOP-10 тректер (ағымдағы ай):")
    for i, row in enumerate(data["top10_tracks"], 1):
        print(f"  {i:2}. {row['trackTitle']:30s} — {row['artistName']:25s} | {row['play_count']} рет")

    print("\n🎤 Сұраныс 2 — Орындаушылар рейтингі (TOP-5 сағат бойынша):")
    for row in data["artist_streaming"][:5]:
        print(f"  {row['artistName']:25s}: {row['total_hours']:.1f} сағат | {row['unique_listeners']} тыңдаушы")

    print("\n⏰ Сұраныс 3 — Шарықтау сағаттары (TOP-5):")
    sorted_hours = sorted(data["peak_hours"], key=lambda x: x["total_plays"], reverse=True)
    for row in sorted_hours[:5]:
        print(f"  {row['hour_of_day']:02d}:00 — {row['total_plays']:5} ойнату | {row['unique_users']} пайдаланушы")

    print("\n📅 Сұраныс 4 — Retention (күн бойынша):")
    for row in data["retention"]:
        print(f"  {row['day_name']:12s}: {row['active_users']:4} белсенді | {row['pct_of_users']:.1f}%")

    print("\n📱 Сұраныс 5 — Құрылғы бойынша орташа ұзақтық:")
    for row in data["device_duration"]:
        print(f"  {row['deviceType']:10s}: орт. {row['avg_duration_sec']:.0f}с | {row['share_pct']:.1f}% үлес")

    print("\n✅ 3-кезең аяқталды!")
