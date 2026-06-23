-- ============================================================
-- 3-КЕЗЕҢ: 5 АНАЛИТИКАЛЫҚ SQL-СҰРАНЫС
-- Media Streaming Dashboard — Analytics Queries
-- ============================================================

-- ────────────────────────────────────────────────────────────
-- Сұраныс 1: Ағымдағы айдағы TOP-10 танымал тректер
--            (іске қосу саны бойынша)
-- ────────────────────────────────────────────────────────────
SELECT
    t.trackId,
    t.trackTitle,
    t.artistName,
    t.genre,
    COUNT(sl.logId)             AS play_count,
    ROUND(AVG(sl.playbackDurationSec), 1) AS avg_duration_sec,
    SUM(sl.playbackDurationSec) AS total_stream_sec
FROM StreamLogs sl
JOIN Tracks t ON sl.trackId = t.trackId
WHERE
    YEAR(sl.timestamp)  = YEAR(CURRENT_DATE)
    AND MONTH(sl.timestamp) = MONTH(CURRENT_DATE)
GROUP BY
    t.trackId, t.trackTitle, t.artistName, t.genre
ORDER BY play_count DESC
LIMIT 10;

-- ────────────────────────────────────────────────────────────
-- Сұраныс 2: Әр орындаушы үшін жалпы стриминг уақыты
--            (сағатпен және минутпен)
-- ────────────────────────────────────────────────────────────
SELECT
    t.artistName,
    COUNT(sl.logId)                                   AS total_plays,
    COUNT(DISTINCT sl.userId)                         AS unique_listeners,
    SUM(sl.playbackDurationSec)                       AS total_seconds,
    ROUND(SUM(sl.playbackDurationSec) / 3600.0, 2)   AS total_hours,
    ROUND(AVG(sl.playbackDurationSec), 1)             AS avg_sec_per_play,
    COUNT(DISTINCT sl.trackId)                        AS track_count
FROM StreamLogs sl
JOIN Tracks t ON sl.trackId = t.trackId
GROUP BY t.artistName
ORDER BY total_seconds DESC;

-- ────────────────────────────────────────────────────────────
-- Сұраныс 3: Пайдаланушылар белсенділігінің шарықтау сағаттары
--            (timestamp ішінен сағаттар бойынша топтастыру)
-- ────────────────────────────────────────────────────────────
SELECT
    HOUR(timestamp)             AS hour_of_day,
    COUNT(logId)                AS total_plays,
    COUNT(DISTINCT userId)      AS unique_users,
    SUM(playbackDurationSec)    AS total_stream_sec,
    ROUND(AVG(playbackDurationSec), 1) AS avg_duration_sec,
    -- Жүктеме индексі (нормализацияланған)
    ROUND(
        COUNT(logId) * 100.0 /
        MAX(COUNT(logId)) OVER (), 1
    ) AS load_index_pct
FROM StreamLogs
GROUP BY HOUR(timestamp)
ORDER BY hour_of_day;

-- ────────────────────────────────────────────────────────────
-- Сұраныс 4: Retention метрикасы
--            Аптаның әр күні белсенді болған бірегей пайдаланушылар
-- ────────────────────────────────────────────────────────────
WITH weekly_activity AS (
    SELECT
        userId,
        DAYOFWEEK(timestamp) AS day_of_week,   -- 1=Жексенбі … 7=Сенбі
        DAYNAME(timestamp)   AS day_name,
        DATE(timestamp)      AS play_date
    FROM StreamLogs
    WHERE timestamp >= DATE_SUB(CURRENT_DATE, INTERVAL 7 DAY)
),
daily_users AS (
    SELECT
        day_of_week,
        day_name,
        COUNT(DISTINCT userId) AS active_users,
        COUNT(*)               AS total_plays
    FROM weekly_activity
    GROUP BY day_of_week, day_name
),
-- Ауыр пайдаланушылар: аптаның ≥5 күні белсенді
heavy_users AS (
    SELECT userId
    FROM (
        SELECT userId, COUNT(DISTINCT play_date) AS active_days
        FROM weekly_activity
        GROUP BY userId
    ) sub
    WHERE active_days >= 5
)
SELECT
    d.day_of_week,
    d.day_name,
    d.active_users,
    d.total_plays,
    ROUND(d.active_users * 100.0 /
          (SELECT COUNT(DISTINCT userId) FROM Users), 2) AS pct_of_total_users,
    (SELECT COUNT(*) FROM heavy_users) AS heavy_users_count
FROM daily_users d
ORDER BY d.day_of_week;

-- ────────────────────────────────────────────────────────────
-- Сұраныс 5: Құрылғы түріне байланысты тректі тыңдаудың
--            орташа ұзақтығы
-- ────────────────────────────────────────────────────────────
SELECT
    deviceType,
    COUNT(logId)                           AS total_plays,
    COUNT(DISTINCT userId)                 AS unique_users,
    COUNT(DISTINCT trackId)                AS unique_tracks,
    ROUND(AVG(playbackDurationSec), 2)     AS avg_duration_sec,
    ROUND(AVG(playbackDurationSec)/60, 2)  AS avg_duration_min,
    MIN(playbackDurationSec)               AS min_duration_sec,
    MAX(playbackDurationSec)               AS max_duration_sec,
    ROUND(STDDEV(playbackDurationSec), 2)  AS stddev_duration,
    -- Үлес пайыз
    ROUND(
        COUNT(logId) * 100.0 /
        SUM(COUNT(logId)) OVER (), 2
    ) AS share_pct
FROM StreamLogs
GROUP BY deviceType
ORDER BY total_plays DESC;
