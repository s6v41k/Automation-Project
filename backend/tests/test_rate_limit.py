import fakeredis
import pytest
from fastapi import HTTPException

from app import rate_limit


@pytest.fixture()
def server():
    return fakeredis.FakeServer()


def _store(server):
    return rate_limit._RedisStore(fakeredis.FakeRedis(server=server))


def test_redis_counts_and_blocks_at_the_limit(monkeypatch, server):
    monkeypatch.setattr(rate_limit, "_redis", _store(server))
    for _ in range(3):
        rate_limit.check_rate_limit("login:a@example.com", 3, 60)
    with pytest.raises(HTTPException) as caught:
        rate_limit.check_rate_limit("login:a@example.com", 3, 60)
    assert caught.value.status_code == 429
    rate_limit.check_rate_limit("login:other@example.com", 3, 60)  # another key is unaffected


def test_two_workers_share_the_same_counters(monkeypatch, server):
    worker_one, worker_two = _store(server), _store(server)
    monkeypatch.setattr(rate_limit, "_redis", worker_one)
    rate_limit.record_attempt("k", 60)
    rate_limit.record_attempt("k", 60)
    monkeypatch.setattr(rate_limit, "_redis", worker_two)
    with pytest.raises(HTTPException):
        rate_limit.ensure_not_limited("k", 2, 60)


def test_attempts_age_out_of_the_window(monkeypatch, server):
    monkeypatch.setattr(rate_limit, "_redis", _store(server))
    now = [1000.0]
    monkeypatch.setattr(rate_limit.time, "time", lambda: now[0])
    rate_limit.record_attempt("k", 60)
    rate_limit.record_attempt("k", 60)
    with pytest.raises(HTTPException):
        rate_limit.ensure_not_limited("k", 2, 60)
    now[0] += 61
    rate_limit.ensure_not_limited("k", 2, 60)


def test_clear_attempts_resets_the_key(monkeypatch, server):
    monkeypatch.setattr(rate_limit, "_redis", _store(server))
    rate_limit.record_attempt("k", 60)
    rate_limit.clear_attempts("k")
    rate_limit.ensure_not_limited("k", 1, 60)


def test_a_dead_redis_falls_back_to_memory_instead_of_failing(monkeypatch):
    class Broken:
        def recent(self, *args):
            raise ConnectionError("redis is down")

        add = clear = recent

    monkeypatch.setattr(rate_limit, "_redis", Broken())
    rate_limit.check_rate_limit("k", 2, 60)
    rate_limit.check_rate_limit("k", 2, 60)
    with pytest.raises(HTTPException):  # still limited, just per process
        rate_limit.check_rate_limit("k", 2, 60)


def test_no_redis_url_means_no_redis_store():
    assert rate_limit._make_redis_store("") is None
