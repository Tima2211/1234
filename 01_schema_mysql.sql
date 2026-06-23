-- ============================================================
-- 2-КЕЗЕҢ: MYSQL САҚТАУ СХЕМАСЫ
-- Media Streaming Dashboard — Database Schema
-- ============================================================

-- Дерекқорды жасау
CREATE DATABASE IF NOT EXISTS streaming_db
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE streaming_db;

-- ------------------------------------------------------------
-- Users кестесі — пайдаланушылар
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS Users (
    userId           VARCHAR(20)  NOT NULL,
    registrationDate DATE         NOT NULL,
    subscription     ENUM('free','premium','family','student')
                                  NOT NULL DEFAULT 'free',
    createdAt        TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (userId),
    INDEX idx_users_sub (subscription),
    INDEX idx_users_regdate (registrationDate)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ------------------------------------------------------------
-- Tracks кестесі — тректер
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS Tracks (
    trackId     VARCHAR(20)  NOT NULL,
    trackTitle  VARCHAR(255) NOT NULL,
    artistName  VARCHAR(255) NOT NULL,
    genre       VARCHAR(100),
    releaseDate DATE,
    durationSec SMALLINT UNSIGNED,

    PRIMARY KEY (trackId),
    INDEX idx_tracks_artist (artistName),
    INDEX idx_tracks_genre  (genre)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ------------------------------------------------------------
-- StreamLogs кестесі — стриминг логтары
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS StreamLogs (
    logId               BIGINT       NOT NULL AUTO_INCREMENT,
    userId              VARCHAR(20)  NOT NULL,
    trackId             VARCHAR(20)  NOT NULL,
    timestamp           DATETIME     NOT NULL,
    playbackDurationSec SMALLINT UNSIGNED NOT NULL,
    deviceType          VARCHAR(20)  NOT NULL DEFAULT 'unknown',
    createdAt           TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (logId),

    -- Шетел кілттері + деректер тұтастығы
    CONSTRAINT fk_logs_user
        FOREIGN KEY (userId)  REFERENCES Users(userId)
        ON DELETE RESTRICT ON UPDATE CASCADE,

    CONSTRAINT fk_logs_track
        FOREIGN KEY (trackId) REFERENCES Tracks(trackId)
        ON DELETE RESTRICT ON UPDATE CASCADE,

    -- Ойнату ұзақтығы кемінде 10 секунд болуы тиіс
    CONSTRAINT chk_duration CHECK (playbackDurationSec >= 10),

    -- Индекстер аналитикалық сұраныстар үшін
    INDEX idx_logs_timestamp  (timestamp),
    INDEX idx_logs_user       (userId),
    INDEX idx_logs_track      (trackId),
    INDEX idx_logs_device     (deviceType),
    INDEX idx_logs_month      (userId, timestamp),
    -- Шарықтау сағаттары үшін composite index
    INDEX idx_logs_hour       (timestamp, deviceType)

) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
  PARTITION BY RANGE (YEAR(timestamp)) (
      PARTITION p2023 VALUES LESS THAN (2024),
      PARTITION p2024 VALUES LESS THAN (2025),
      PARTITION p2025 VALUES LESS THAN (2026),
      PARTITION p2026 VALUES LESS THAN (2027),
      PARTITION pFuture VALUES LESS THAN MAXVALUE
  );

-- ============================================================
-- CLICKHOUSE БАЛАМАСЫ (бағандық ДҚБЖ)
-- ============================================================
/*
-- ClickHouse нұсқасы — аналитикалық жүктеме үшін оңтайлы

CREATE TABLE streaming_db.StreamLogs (
    logId               UInt64,
    userId              String,
    trackId             String,
    artistName          String,    -- денормализация жылдамдық үшін
    trackTitle          String,    -- денормализация жылдамдық үшін
    timestamp           DateTime,
    playbackDurationSec UInt16,
    deviceType          LowCardinality(String)
)
ENGINE = MergeTree()
PARTITION BY toYYYYMM(timestamp)
ORDER BY (timestamp, userId, trackId)
SETTINGS index_granularity = 8192;

-- Materialized view: сағаттық белсенділік
CREATE MATERIALIZED VIEW streaming_db.mv_hourly_activity
ENGINE = SummingMergeTree()
ORDER BY (hour, deviceType)
AS SELECT
    toHour(timestamp) AS hour,
    deviceType,
    count()           AS plays,
    sum(playbackDurationSec) AS total_sec
FROM streaming_db.StreamLogs
GROUP BY hour, deviceType;
*/
