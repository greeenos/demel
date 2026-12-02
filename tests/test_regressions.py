"""Regression tests for bugs found in the Ponytail audit (2026-11-10)."""
import json
from datetime import datetime, timezone

import httpx
from backend import db
from backend.models import Profile


def test_users_today_is_accepted_while_utc_server_is_still_yesterday(logged, monkeypatch):
    from backend import models

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            # 23:30 UTC on 10 Nov = 00:30 on 11 Nov in Prague: the user's "today" is the server's "tomorrow".
            return datetime(2026, 11, 10, 23, 30, tzinfo=timezone.utc).astimezone(tz)

    monkeypatch.setattr(models, 'datetime', Clock)
    assert logged.post('/api/entries', json={'kind': 'vitals', 'day': '2026-11-11', 'data': {'rhr': 55}}).status_code == 200
    assert logged.post('/api/entries', json={'kind': 'vitals', 'day': '2026-11-12', 'data': {'rhr': 55}}).status_code == 422


def test_ai_failure_after_logging_keeps_entry_once_and_saves_chat(logged, monkeypatch):
    from backend import main
    p = logged.get('/api/state').json()['profile']
    logged.put('/api/profile', json={**p, 'ai_consent': True, 'ai_model': 'test/model'})
    logged.put('/api/connections', json={'openrouter': 'test-key'})
    rounds = []

    def handle(request):
        rounds.append(1)
        if len(rounds) == 1:
            return httpx.Response(200, json={'model': 't', 'usage': {'cost': 0.001}, 'choices': [{'message': {'content': '', 'tool_calls': [
                {'id': 'c1', 'type': 'function', 'function': {'name': 'log_meal', 'arguments': '{"name":"Oats","meal":"breakfast","grams":80,"calories":300,"protein":10,"carbs":50,"fat":6}'}}]}}]})
        return httpx.Response(503, json={})

    real = httpx.AsyncClient
    monkeypatch.setattr(main.httpx, 'AsyncClient', lambda **k: real(transport=httpx.MockTransport(handle), **k))
    r = logged.post('/api/ai/chat', json={'message': 'I had oats'})
    assert r.status_code == 200 and r.json()['reply'] == 'Logged: Oats · 300 kcal.'
    assert [e['data']['calories'] for e in db.entries() if e['kind'] == 'meal'] == [300]
    chat = logged.get('/api/state').json()['chat']
    assert [m['role'] for m in chat] == ['user', 'assistant'] and json.loads(chat[-1]['meta'])['logged'][0]['label'] == 'Oats · 300 kcal'


def test_saved_profile_with_removed_settings_still_loads(logged):
    # Profiles saved before water tracking and notifications were removed carry their keys.
    old = {'name': 'Alex', 'water_goal': 2500, 'notify_enabled': True, 'morning_time': '08:00', 'evening_time': '21:00',
           'water_reminders': True, 'workout_reminders': True}
    db.put('profile', old)
    state = logged.get('/api/state').json()
    assert state['profile']['name'] == 'Alex' and 'water_goal' not in state['profile']
    assert logged.put('/api/profile', json={**state['profile'], **old}).status_code == 200


def test_old_water_rows_are_hidden_refused_and_skipped_on_import(logged):
    with db.db() as c:
        c.execute("INSERT INTO entries VALUES('w1','water','2026-11-10','{\"ml\": 250}','manual','x')")
    assert db.entries() == [] and logged.get('/api/state').json()['entries'] == []
    assert logged.post('/api/entries', json={'kind': 'water', 'day': '2026-11-10', 'data': {'ml': 250}}).status_code == 422
    rows = [{'kind': 'water', 'day': '2026-11-10', 'data': {'ml': 250}}, {'kind': 'vitals', 'day': '2026-11-10', 'data': {'rhr': 55}}]
    assert logged.post('/api/import', json={'format': 'demel-1', 'entries': rows}).json() == {'saved': 1}


def test_removed_endpoints_are_gone(logged):
    # Hydration, push, device tokens and the SSE stream of the desktop overlay no longer exist.
    for method, path in [('get', '/api/hydration/events'), ('post', '/api/hydration/drink'), ('put', '/api/hydration'),
                         ('post', '/api/push/test'), ('post', '/api/push/subscribe'), ('post', '/api/auth/device'), ('post', '/api/auth/adopt')]:
        r = getattr(logged, method)(path)
        assert r.status_code in (404, 405), (method, path, r.status_code)
    assert 'hydration' not in logged.get('/api/state').json()


def test_profile_update_changes_only_the_sent_fields(logged):
    full = logged.get('/api/state').json()['profile']
    assert logged.put('/api/profile', json={**full, 'ai_consent': True, 'ai_model': 'a/b'}).status_code == 200
    # a stale tab sends just one field and must not revert the others
    assert logged.put('/api/profile', json={'steps_goal': 9000}).status_code == 200
    after = logged.get('/api/state').json()['profile']
    assert after['steps_goal'] == 9000 and after['ai_consent'] is True and after['ai_model'] == 'a/b'
    assert logged.put('/api/profile', json={'steps_goal': 5}).status_code == 422
    assert logged.get('/api/state').json()['profile']['steps_goal'] == 9000


def test_password_change_counts_wrong_attempts(logged):
    from backend import main
    main.login_attempts.clear()
    bad = {'current': 'not-the-password', 'password': 'a-new-password-123'}
    assert [logged.post('/api/auth/password', json=bad).status_code for _ in range(8)] == [403] * 8
    assert logged.post('/api/auth/password', json=bad).status_code == 429
    main.login_attempts.clear()
