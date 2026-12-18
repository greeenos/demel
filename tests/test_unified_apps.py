from datetime import date, datetime
from zoneinfo import ZoneInfo
from backend import db
from backend.models import Entry, Profile


def test_training_history_pages_and_keeps_sets(logged):
    db.save(Entry(id='w1',kind='workout',day=date(2024,1,1),data={'name':'Test','minutes':10,'sets':[
        {'name':'Test press','reps':8,'weight':20,'done':True,'failure':True,'phase':'work','seconds':30,'rpe':8}]}))
    r=logged.get('/api/training/history?limit=1').json()
    assert r['total']==1 and r['entries'][0]['id']=='w1'
    assert r['entries'][0]['data']['sets'][0]['seconds']==30 and r['entries'][0]['data']['sets'][0]['failure']
    assert logged.get('/api/training/history?offset=1').json()['entries']==[]
