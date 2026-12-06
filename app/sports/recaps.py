"""Personalized game selection and concise recaps. Owner: Julian."""
import json
import logging

from app import config, llm
from app.models import GameResult, UserProfile

logger = logging.getLogger(__name__)


def relevant_games(games: list[GameResult], profile: UserProfile) -> list[GameResult]:
    """Return games matching followed teams/leagues, avoiding unrelated games."""
    teams = {team.casefold().strip() for team in profile.teams if team.strip()}
    leagues = {league.casefold().strip() for league in profile.leagues if league.strip()}
    matches = [game for game in games if
               game.home.casefold().strip() in teams or game.away.casefold().strip() in teams
               or game.league.casefold().strip() in leagues]
    if matches:
        return matches
    return [] if teams or leagues else games[:3]


def _score_line(game: GameResult) -> str:
    if game.home_score is None or game.away_score is None:
        return f"{game.away} at {game.home}: {game.status or 'score unavailable'}"
    return f"{game.away} {game.away_score}, {game.home} {game.home_score}"


def recap(game: GameResult) -> str:
    """Create a short recap from supplied game facts; safely fall back to score."""
    fallback = _score_line(game)
    if config.OFFLINE_MODE or not config.ANTHROPIC_API_KEY or not game.box_score:
        return fallback
    prompt = ("Write a concise 2-3 sentence sports recap using only supplied game data. "
              "Do not invent plays, players, statistics, injuries, or causes. If data "
              "does not support narrative detail, summarize the score plainly.\n\n"
              f"Game data: {json.dumps(game.model_dump(), ensure_ascii=False, default=str)}")
    try:
        result = llm.claude(prompt, model=config.HIGHLIGHTS_MODEL, max_tokens=220).strip()
        return result or fallback
    except Exception as exc:
        logger.warning("Sports recap generation failed (%s); using score fallback", type(exc).__name__)
        return fallback
