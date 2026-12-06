from app.models import Depth, Digest, DigestItem, Summary
from app.tts import tts


def test_digest_script_removes_citations_and_includes_sports():
    digest = Digest(user_id=4, items=[DigestItem(
        story_id=1, headline="Market update",
        summary=Summary(story_id=1, depth=Depth.standard, text="Stocks rose.[1] Bonds fell.[2]"),
        factcheck={"passed": True},
    )], game_recaps=["Cubs 5, Cardinals 2"])
    script = tts.digest_to_script(digest)
    assert "Market update." in script
    assert "[1]" not in script and "[2]" not in script
    assert "Cubs 5, Cardinals 2" in script


def test_split_script_respects_limit_and_preserves_text():
    text = ("A sentence with several words. " * 100).strip()
    chunks = tts.split_script(text, max_chars=80)
    assert len(chunks) > 1
    assert all(len(chunk) <= 80 for chunk in chunks)
    assert " ".join(chunks) == text


def test_split_script_handles_long_unbroken_token():
    assert tts.split_script("x" * 25, max_chars=8) == ["x" * 8, "x" * 8, "x" * 8, "x"]


def test_split_script_empty_input():
    assert tts.split_script("  ") == []


def test_synthesize_skips_offline(monkeypatch):
    from app import config
    monkeypatch.setattr(config, "OFFLINE_MODE", True)
    assert tts.synthesize(Digest(user_id=1)) is None
