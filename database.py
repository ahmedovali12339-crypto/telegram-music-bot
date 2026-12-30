import aiosqlite
from config import DB_PATH


async def init_db() -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                full_name TEXT,
                joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS downloads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                video_id TEXT,
                title TEXT,
                uploader TEXT,
                duration INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS favorites (
                user_id INTEGER,
                video_id TEXT,
                title TEXT,
                uploader TEXT,
                duration INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (user_id, video_id)
            )
            """
        )
        await db.commit()


async def upsert_user(user_id: int, username: str | None, full_name: str) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            INSERT INTO users (user_id, username, full_name)
            VALUES (?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                username = excluded.username,
                full_name = excluded.full_name
            """,
            (user_id, username, full_name),
        )
        await db.commit()


async def log_download(
    user_id: int, video_id: str, title: str, uploader: str, duration: int
) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            INSERT INTO downloads (user_id, video_id, title, uploader, duration)
            VALUES (?, ?, ?, ?, ?)
            """,
            (user_id, video_id, title, uploader, duration),
        )
        await db.commit()


async def toggle_favorite(
    user_id: int, video_id: str, title: str, uploader: str, duration: int
) -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "SELECT 1 FROM favorites WHERE user_id = ? AND video_id = ?",
            (user_id, video_id),
        )
        exists = await cursor.fetchone()
        if exists:
            await db.execute(
                "DELETE FROM favorites WHERE user_id = ? AND video_id = ?",
                (user_id, video_id),
            )
            await db.commit()
            return False
        await db.execute(
            """
            INSERT INTO favorites (user_id, video_id, title, uploader, duration)
            VALUES (?, ?, ?, ?, ?)
            """,
            (user_id, video_id, title, uploader, duration),
        )
        await db.commit()
        return True


async def get_favorites(user_id: int, limit: int = 10) -> list[tuple]:
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            """
            SELECT video_id, title, uploader, duration
            FROM favorites
            WHERE user_id = ?
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (user_id, limit),
        )
        return await cursor.fetchall()


async def get_top_tracks(limit: int = 10) -> list[tuple]:
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            """
            SELECT video_id, title, uploader, duration, COUNT(*) as cnt
            FROM downloads
            GROUP BY video_id
            ORDER BY cnt DESC
            LIMIT ?
            """,
            (limit,),
        )
        return await cursor.fetchall()


async def get_stats(user_id: int) -> tuple[int, int, int]:
    async with aiosqlite.connect(DB_PATH) as db:
        c1 = await db.execute("SELECT COUNT(*) FROM users")
        total_users = (await c1.fetchone())[0]
        c2 = await db.execute("SELECT COUNT(*) FROM downloads")
        total_downloads = (await c2.fetchone())[0]
        c3 = await db.execute(
            "SELECT COUNT(*) FROM downloads WHERE user_id = ?", (user_id,)
        )
        user_downloads = (await c3.fetchone())[0]
        return total_users, total_downloads, user_downloads


async def get_all_user_ids() -> list[int]:
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("SELECT user_id FROM users")
        rows = await cursor.fetchall()
        return [row[0] for row in rows]
