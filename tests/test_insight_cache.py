def test_insight_cache_hit_skips_the_heavy_work(logged, monkeypatch):
    from backend import main
    calls = {'physiology': 0, 'ai': 0}
    real = main.physiology

    def counting(*a, **k):
        calls['physiology'] += 1
        return real(*a, **k)

    async def fake(messages, tools=None):
        calls['ai'] += 1
        return {'content': '{"emoji":"x","title":"T","text":"Hello"}', 'tool_calls': [], 'model': 'm', 'cost': 0.0, 'tokens': 1}

    monkeypatch.setattr(main, 'physiology', counting)
    monkeypatch.setattr(main, 'completion_raw', fake)
    first = logged.post('/api/ai/insight', json={'kind': 'sleep'}).json()
    second = logged.post('/api/ai/insight', json={'kind': 'sleep'}).json()
    assert first == second and first['title'] == 'T'
    assert calls == {'physiology': 1, 'ai': 1}  # the second request answered from the cache without recomputing
