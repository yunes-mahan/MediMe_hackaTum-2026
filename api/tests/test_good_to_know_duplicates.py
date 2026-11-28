"""Good to know entries: same meaning (any language) is counted again, not repeated."""
import asyncio

from app.schemas.contribute import TipIn, Verdict
from app.services import resolver

# Unit vectors: cosine = dot product. Punctuality in English and German are close.
PUNCTUAL_EN = [1.0, 0.0, 0.0]
PUNCTUAL_DE = [0.9, 0.436, 0.0]
DRESS_CODE = [0.0, 0.0, 1.0]
VECTORS = {
    "Be there 5 minutes early": PUNCTUAL_EN,
    "Sei pünktlich, am besten 5 Minuten vorher": PUNCTUAL_DE,
    "Business casual is fine": DRESS_CODE,
}


def run(monkeypatch, tips, existing, same_pairs):
    judged = []

    async def embed(_client, texts):
        return [VECTORS[t] for t in texts]

    async def tips_with_vectors(_session, label, key):
        assert (label, key) == ("Company", "volkswagen")
        return existing

    async def judge(_client, pairs):
        judged.extend(pairs)
        return [Verdict(same=(a, b) in same_pairs, confidence=0.9, reason="") for _, a, b in pairs]

    monkeypatch.setattr(resolver, "embed", embed)
    monkeypatch.setattr(resolver.good_to_know, "tips_with_vectors", tips_with_vectors)
    monkeypatch.setattr(resolver, "_judge", judge)
    prepared = asyncio.run(
        resolver.prepare_tips(None, None, [TipIn(text=t) for t in tips], "Company", "volkswagen")
    )
    return prepared, judged


def test_cross_language_entry_is_merged(monkeypatch):
    existing = [{"id": "t1", "text": "Be there 5 minutes early", "vector": PUNCTUAL_EN}]
    de = "Sei pünktlich, am besten 5 Minuten vorher"
    prepared, _ = run(monkeypatch, [de], existing, {(de, "Be there 5 minutes early")})
    assert prepared[0].merge_into == "t1" and prepared[0].vector is None


def test_different_entry_is_new_and_far_ones_are_not_judged(monkeypatch):
    existing = [{"id": "t1", "text": "Be there 5 minutes early", "vector": PUNCTUAL_EN}]
    prepared, judged = run(monkeypatch, ["Business casual is fine"], existing, set())
    assert prepared[0].merge_into is None and prepared[0].vector == DRESS_CODE
    assert judged == []  # cosine 0: no judge call needed


def test_judged_different_stays_new(monkeypatch):
    existing = [{"id": "t1", "text": "Be there 5 minutes early", "vector": PUNCTUAL_EN}]
    prepared, judged = run(monkeypatch, ["Sei pünktlich, am besten 5 Minuten vorher"], existing, set())
    assert len(judged) == 1 and prepared[0].merge_into is None


def test_repeat_within_one_submission_is_dropped(monkeypatch):
    de, en = "Sei pünktlich, am besten 5 Minuten vorher", "Be there 5 minutes early"
    prepared, _ = run(monkeypatch, [en, de], [], {(de, en)})
    assert [p.text for p in prepared] == [en]
