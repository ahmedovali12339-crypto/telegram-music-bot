import asyncio
from dataclasses import dataclass
from pathlib import Path
import yt_dlp

from config import DOWNLOAD_DIR, MAX_DURATION_SECONDS, SEARCH_RESULTS_LIMIT


@dataclass
class TrackInfo:
    video_id: str
    title: str
    uploader: str
    duration: int
    url: str


def format_duration(seconds: int) -> str:
    if not seconds:
        return "0:00"
    mins, secs = divmod(int(seconds), 60)
    hours, mins = divmod(mins, 60)
    if hours:
        return f"{hours}:{mins:02d}:{secs:02d}"
    return f"{mins}:{secs:02d}"


def _search_sync(query: str, limit: int) -> list[TrackInfo]:
    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": True,
        "skip_download": True,
        "default_search": "ytsearch",
    }
    search_query = query if query.startswith("http") else f"ytsearch{limit}:{query}"
    results: list[TrackInfo] = []
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(search_query, download=False)
        if not info:
            return results
        entries = info.get("entries") if "entries" in info else [info]
        for entry in entries:
            if not entry:
                continue
            vid = entry.get("id")
            if not vid:
                continue
            duration = int(entry.get("duration") or 0)
            if duration > MAX_DURATION_SECONDS:
                continue
            results.append(
                TrackInfo(
                    video_id=vid,
                    title=(entry.get("title") or "Unknown Track")[:80],
                    uploader=(entry.get("uploader") or entry.get("channel") or "Unknown")[:40],
                    duration=duration,
                    url=entry.get("url") or f"https://www.youtube.com/watch?v={vid}",
                )
            )
    return results


async def search_tracks(query: str, limit: int = SEARCH_RESULTS_LIMIT) -> list[TrackInfo]:
    return await asyncio.to_thread(_search_sync, query, limit)


def _download_sync(video_id: str) -> tuple[Path, TrackInfo]:
    url = f"https://www.youtube.com/watch?v={video_id}"
    out_tmpl = str(DOWNLOAD_DIR / f"{video_id}.%(ext)s")
    ydl_opts = {
        "format": "bestaudio/best",
        "outtmpl": out_tmpl,
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "192",
            }
        ],
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        mp3_path = DOWNLOAD_DIR / f"{video_id}.mp3"
        track = TrackInfo(
            video_id=video_id,
            title=(info.get("title") or "Unknown Track")[:80],
            uploader=(info.get("uploader") or info.get("channel") or "Unknown")[:40],
            duration=int(info.get("duration") or 0),
            url=url,
        )
        return mp3_path, track


async def download_track(video_id: str) -> tuple[Path, TrackInfo]:
    return await asyncio.to_thread(_download_sync, video_id)


def _download_video_sync(url: str, out_id: str) -> tuple[Path, str]:
    out_tmpl = str(DOWNLOAD_DIR / f"vid_{out_id}.%(ext)s")
    ydl_opts = {
        "format": "best[ext=mp4][filesize<50M]/best[filesize<50M]/best",
        "outtmpl": out_tmpl,
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        filename = Path(ydl.prepare_filename(info))
        title = (info.get("title") or "Video")[:80]
        return filename, title


async def download_video(url: str, out_id: str) -> tuple[Path, str]:
    return await asyncio.to_thread(_download_video_sync, url, out_id)


async def apply_audio_effect(video_id: str, effect: str) -> Path:
    mp3_path, _ = await download_track(video_id)
    out_path = DOWNLOAD_DIR / f"{video_id}_{effect}.mp3"
    if effect == "slowed":
        af = "asetrate=44100*0.85,aresample=44100,aecho=0.8:0.9:1000:0.3"
    elif effect == "bass":
        af = "bass=g=10:f=110:w=0.6"
    else:
        af = "atempo=1.0"

    proc = await asyncio.create_subprocess_exec(
        "ffmpeg", "-y", "-i", str(mp3_path), "-af", af, "-b:a", "192k", str(out_path),
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.DEVNULL,
    )
    await proc.wait()
    mp3_path.unlink(missing_ok=True)
    return out_path


async def cut_ringtone(video_id: str) -> Path:
    mp3_path, _ = await download_track(video_id)
    out_path = DOWNLOAD_DIR / f"{video_id}_ringtone.mp3"
    proc = await asyncio.create_subprocess_exec(
        "ffmpeg", "-y", "-ss", "00:00:30", "-t", "30", "-i", str(mp3_path), "-b:a", "192k", str(out_path),
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.DEVNULL,
    )
    await proc.wait()
    mp3_path.unlink(missing_ok=True)
    return out_path
