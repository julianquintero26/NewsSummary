from unittest.mock import Mock

import httpx

from app import config
from app.models import GameResult, UserProfile
from app.sports import highlights, recaps


def sample_games():
    return [
        GameResult(league="nba", home="Chicago Bulls", away="Detroit Pistons",
                   home_score=101, away_score=98, status="final"),
        GameResult(league="nfl", home="Chicago Bears", away="Green Bay Packers",
                   home_score=17, away_score=20, status="final"),
        GameResult(league="mlb", home="Chicago Cubs", away="St. Louis Cardinals",
                   home_score=5, away_score=2, status="final"),
    ]


def test_relevant_games_matches_followed_team():
    assert recaps.relevant_games(sample_games(), UserProfile(user_id=1, teams=["Chicago Cubs"]))[0].home == "Chicago Cubs"


def test_relevant_games_matches_followed_league():
    games = recaps.relevant_games(sample_games(), UserProfile(user_id=1, leagues=["nba"]))
    assert [g.league for g in games] == ["nba"]


def test_relevant_games_does_not_fill_unmatched_explicit_preferences():
    assert recaps.relevant_games(sample_games(), UserProfile(user_id=1, teams=["Iowa Hawkeyes"])) == []


def test_relevant_games_general_fallback():
    assert len(recaps.relevant_games(sample_games(), UserProfile(user_id=1))) == 3


def test_recap_offline_uses_score_fallback():
    assert recaps.recap(sample_games()[0]) == "Detroit Pistons 98, Chicago Bulls 101"


def test_recap_missing_score_is_readable():
    game = GameResult(league="nba", home="A", away="B", status="scheduled")
    assert recaps.recap(game) == "B at A: scheduled"


def test_highlights_skips_when_offline():
    assert highlights.find_highlights(sample_games()[0]) == []


def test_highlights_parses_valid_results(monkeypatch):
    monkeypatch.setattr(config, "OFFLINE_MODE", False)
    monkeypatch.setattr(config, "YOUTUBE_API_KEY", "test-key")
    response = Mock()
    response.json.return_value = {"items": [
        {"id": {"videoId": "abc123"}, "snippet": {"title": "Game highlights"}},
        {"id": {}, "snippet": {"title": "Missing ID"}},
    ]}
    monkeypatch.setattr(highlights.httpx, "get", lambda *a, **k: response)
    result = highlights.find_highlights(sample_games()[0], max_results=2)
    assert len(result) == 1 and result[0].url.endswith("abc123")
    assert result[0].title == "Game highlights"


def test_highlights_http_failure_is_nonfatal(monkeypatch):
    monkeypatch.setattr(config, "OFFLINE_MODE", False)
    monkeypatch.setattr(config, "YOUTUBE_API_KEY", "test-key")
    monkeypatch.setattr(highlights.httpx, "get", lambda *a, **k: (_ for _ in ()).throw(httpx.TimeoutException("timeout")))
    assert highlights.find_highlights(sample_games()[0]) == []
