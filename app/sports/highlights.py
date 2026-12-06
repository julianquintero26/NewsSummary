"""Find relevant YouTube highlight videos. Owner: Julian."""
import logging

import httpx

from app import config
from app.models import GameResult, Highlight

SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"
logger = logging.getLogger(__name__)


def find_highlights(game: GameResult, max_results: int = 1) -> list[Highlight]:
    """Search YouTube; results are not guaranteed to be official uploads.

    Official-channel filtering needs verified channel IDs per league, which
    this project does not currently configure.
    """
    if config.OFFLINE_MODE or not config.YOUTUBE_API_KEY:
        return []
    limit = max(1, min(int(max_results), 10))
    params = {"part": "snippet", "q": f"{game.away} vs {game.home} highlights",
              "type": "video", "maxResults": limit, "order": "relevance",
              "safeSearch": "moderate", "videoEmbeddable": "true",
              "key": config.YOUTUBE_API_KEY}
    try:
        response = httpx.get(SEARCH_URL, params=params, timeout=20)
        response.raise_for_status()
        payload = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        logger.warning("YouTube highlight search failed (%s)", type(exc).__name__)
        return []
    results = []
    for item in payload.get("items", []):
        snippet = item.get("snippet") or {}
        video_id = (item.get("id") or {}).get("videoId")
        title = snippet.get("title")
        if not video_id or not title:
            continue
        results.append(Highlight(title=title, url=f"https://www.youtube.com/watch?v={video_id}",
                                 team=game.home))
        if len(results) >= limit:
            break
    return results
