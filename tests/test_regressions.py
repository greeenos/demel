"""Regression tests for bugs found in the Ponytail audit (2026-11-10)."""
import json
from datetime import datetime, timezone

import httpx
from py_vapid import _check_sub

from backend import bedtime, db


def test_users_today_is_accepted_while_utc_server_is_still_yesterday(logged, monkeypatch):
    from backend import models

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            # 23:30 UTC on 10 Nov = 00:30 on 11 Nov in Prague: the user's "today" is the server's "tomorrow".
            return datetime(2026, 11, 10, 23, 30, tzinfo=timezone.utc).astimezone(tz)

    monkeypatch.setattr(models, 'datetime', Clock)
    assert logged.post('/api/entries', json={'kind': 'vitals', 'day': '2026-11-11', 'data': {'weight': 76}}).status_code == 200
    assert logged.post('/api/entries', json={'kind': 'vitals', 'day': '2026-11-12', 'data': {'weight': 76}}).status_code == 422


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
                {'id': 'c1', 'type': 'function', 'function': {'name': 'log_vitals', 'arguments': '{"weight":76.5}'}}]}}]})
        return httpx.Response(503, json={})

    real = httpx.AsyncClient
    monkeypatch.setattr(main.httpx, 'AsyncClient', lambda **k: real(transport=httpx.MockTransport(handle), **k))
    r = logged.post('/api/ai/chat', json={'message': 'I weigh 76.5 kg'})
    assert r.status_code == 200 and r.json()['reply'] == 'Logged: Weight 76.5 kg.'
    assert [e['data']['weight'] for e in db.entries() if e['kind'] == 'vitals'] == [76.5]
    chat = logged.get('/api/state').json()['chat']
    assert [m['role'] for m in chat] == ['user', 'assistant'] and json.loads(chat[-1]['meta'])['logged'][0]['label'] == 'Weight 76.5 kg'


def test_push_contact_is_valid_for_apple_and_py_vapid(monkeypatch):
    monkeypatch.setenv('APP_URL', 'https://health.example.ts.net:10456')
    assert bedtime.contact() == 'https://health.example.ts.net' and _check_sub(bedtime.contact())
    monkeypatch.setenv('APP_URL', 'http://127.0.0.1:8198')
    assert _check_sub(bedtime.contact())
