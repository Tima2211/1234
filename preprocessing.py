"""
1-кезең: Деректерді дайындау және бастапқы өңдеу
Media Streaming Dashboard — Data Preprocessing Module
"""
import csv
import sqlite3
from datetime import datetime


def load_csv(filepath: str) -> list[dict]:
    with open(filepath, "r", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def preprocess_logs(raw_logs: list[dict], now: datetime = None) -> dict:
    """
    Өңдеу қадамдары:
    1. playbackDurationSec < 10 логтарды алып тастау
    2. Бос deviceType → 'unknown'
    3. Болашақ timestamp жою
    """
    if now is None:
        now = datetime.now()

    stats = {
        "total_raw": len(raw_logs),
        "removed_short": 0,
        "removed_future": 0,
        "fixed_device": 0,
    }

    cleaned = []
    for row in raw_logs:
        # --- Қадам 1: Қысқа ойнатуларды алып тастау ---
        try:
            duration = int(row["playbackDurationSec"])
        except (ValueError, KeyError):
            stats["removed_short"] += 1
            continue

        if duration < 10:
            stats["removed_short"] += 1
            continue

        # --- Қадам 2: Бос deviceType ---
        if not row.get("deviceType", "").strip():
            row["deviceType"] = "unknown"
            stats["fixed_device"] += 1

        # --- Қадам 3: Болашақ күндерді жою ---
        try:
            ts = datetime.strptime(row["timestamp"], "%Y-%m-%d %H:%M:%S")
        except ValueError:
            stats["removed_future"] += 1
            continue

        if ts > now:
            stats["removed_future"] += 1
            continue

        row["_ts"] = ts
        cleaned.append(row)

    stats["total_clean"] = len(cleaned)
    return {"data": cleaned, "stats": stats}


def build_tracks_table(logs: list[dict]) -> list[dict]:
    """Тректер кестесін логтардан алу"""
    seen = {}
    for row in logs:
        tid = row["trackId"]
        if tid not in seen:
            seen[tid] = {
                "trackId": tid,
                "trackTitle": row["trackTitle"],
                "artistName": row["artistName"],
                "genre": _infer_genre(row["artistName"]),
            }
    return list(seen.values())


def _infer_genre(artist: str) -> str:
    genres = {
        "Dimash Kudaibergen": "Classical/Pop",
        "Ninety One": "K-Pop/Indie",
        "Skryptonite": "Hip-Hop/Rap",
        "Jah Khalib": "R&B/Trap",
        "The Limba": "Pop",
        "Kazka": "Pop/Folk",
        "Moldanazar": "Kazakh Pop",
        "Kairat Nurtas": "Kazakh Pop",
        "Imanbek": "Electronic/Dance",
        "ZaQ": "Kazakh Folk",
        "Dordoi": "Alternative",
        "Serikzhan Abildanov": "Kazakh Folk",
        "Doston Ergashev": "Uzbek Pop",
        "Ulytau": "Ethnic/Classical",
        "Makpal Zhumagali": "Kazakh Pop",
    }
    return genres.get(artist, "Other")


def load_into_sqlite(db_path: str, users: list[dict], tracks: list[dict], logs: list[dict]):
    """SQLite дерекқорына деректерді жүктеу"""
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    # Кестелерді жасау
    cur.executescript("""
        DROP TABLE IF EXISTS StreamLogs;
        DROP TABLE IF EXISTS Tracks;
        DROP TABLE IF EXISTS Users;

        CREATE TABLE Users (
            userId          TEXT PRIMARY KEY,
            registrationDate DATE NOT NULL,
            subscription    TEXT NOT NULL DEFAULT 'free',
            CHECK(subscription IN ('free','premium','family','student'))
        );

        CREATE TABLE Tracks (
            trackId     TEXT PRIMARY KEY,
            trackTitle  TEXT NOT NULL,
            artistName  TEXT NOT NULL,
            genre       TEXT
        );

        CREATE TABLE StreamLogs (
            logId               INTEGER PRIMARY KEY AUTOINCREMENT,
            userId              TEXT NOT NULL,
            trackId             TEXT NOT NULL,
            timestamp           DATETIME NOT NULL,
            playbackDurationSec INTEGER NOT NULL CHECK(playbackDurationSec >= 10),
            deviceType          TEXT NOT NULL DEFAULT 'unknown',
            FOREIGN KEY (userId)  REFERENCES Users(userId),
            FOREIGN KEY (trackId) REFERENCES Tracks(trackId)
        );

        CREATE INDEX IF NOT EXISTS idx_logs_ts      ON StreamLogs(timestamp);
        CREATE INDEX IF NOT EXISTS idx_logs_user    ON StreamLogs(userId);
        CREATE INDEX IF NOT EXISTS idx_logs_track   ON StreamLogs(trackId);
        CREATE INDEX IF NOT EXISTS idx_logs_device  ON StreamLogs(deviceType);
    """)

    cur.executemany(
        "INSERT OR IGNORE INTO Users VALUES (:userId, :registrationDate, :subscription)",
        users
    )
    cur.executemany(
        "INSERT OR IGNORE INTO Tracks VALUES (:trackId, :trackTitle, :artistName, :genre)",
        tracks
    )
    cur.executemany(
        """INSERT INTO StreamLogs (userId, trackId, timestamp, playbackDurationSec, deviceType)
           VALUES (:userId, :trackId, :timestamp, :playbackDurationSec, :deviceType)""",
        [
            {
                "userId": r["userId"],
                "trackId": r["trackId"],
                "timestamp": r["timestamp"],
                "playbackDurationSec": int(r["playbackDurationSec"]),
                "deviceType": r["deviceType"],
            }
            for r in logs
        ],
    )

    conn.commit()
    conn.close()
    print(f"✅ SQLite дерекқоры жасалды: {db_path}")


if __name__ == "__main__":
    print("=" * 55)
    print("  1-КЕЗЕҢ: ДЕРЕКТЕРДІ АЛДЫН АЛА ӨҢДЕУ")
    print("=" * 55)

    raw_logs = load_csv("data/stream_logs_raw.csv")
    users    = load_csv("data/users.csv")

    result = preprocess_logs(raw_logs)
    stats  = result["stats"]
    clean  = result["data"]

    print(f"\n📊 Өңдеу нәтижелері:")
    print(f"  Жалпы жазба (raw)       : {stats['total_raw']:>6,}")
    print(f"  Алынып тасталды (<10с)  : {stats['removed_short']:>6,}")
    print(f"  Алынып тасталды (future): {stats['removed_future']:>6,}")
    print(f"  deviceType түзетілді    : {stats['fixed_device']:>6,}")
    print(f"  Таза жазба              : {stats['total_clean']:>6,}")

    tracks = build_tracks_table(clean)
    print(f"\n🎵 Бірегей тректер: {len(tracks)}")
    print(f"👤 Пайдаланушылар : {len(users)}")

    load_into_sqlite("data/streaming.db", users, tracks, clean)
    print("\n✅ 1-кезең аяқталды!\n")
