import pytest

# Assuming a pytest fixture `client` exists (as in existing tests) providing Flask test client

FIELDS = [
    'name','age','personality','identity','habits','hobbies','goals','current_position','current_venue','memory_stream','relationships'
]

@pytest.mark.parametrize('user_id', [1, 2])
def test_agent_profile_full(client, user_id):
    resp = client.get(f'/api/agent/{user_id}')
    assert resp.status_code == 200
    data = resp.json['data']
    assert data['user_id'] == user_id
    # basic keys
    for k in ['name','age','personality','goals','memory_stream']:
        assert k in data


def test_agent_profile_fields_subset(client):
    resp = client.get('/api/agent/1?fields=age,goals,invalid_field')
    assert resp.status_code == 200
    payload = resp.json['data']
    assert payload['user_id'] == 1
    assert 'age' in payload['fields']
    assert 'goals' in payload['fields']
    assert 'missing_fields' in payload
    assert 'invalid_field' in payload['missing_fields']


@pytest.mark.parametrize('field', FIELDS)
def test_agent_single_field(client, field):
    resp = client.get(f'/api/agent/1/{field}')
    assert resp.status_code == 200
    data = resp.json['data']
    assert data['field'] == field


def test_agent_short_memories(client):
    resp = client.get('/api/agent/6/memories/short')
    assert resp.status_code == 200
    payload = resp.json['data']
    assert 'short_term_memory' in payload


def test_agent_long_memories(client):
    resp = client.get('/api/agent/6/memories/long')
    assert resp.status_code == 200
    payload = resp.json['data']
    assert 'long_term_memory' in payload


def test_agent_search_basic(client):
    resp = client.get('/api/agent/search?query=a&limit=5')
    assert resp.status_code == 200
    payload = resp.json['data']
    assert 'results' in payload
    assert payload['count'] <= 5


def test_agent_search_filters(client):
    resp = client.get('/api/agent/search?min_age=20&max_age=35&action_state=not%20applicable&limit=3')
    assert resp.status_code == 200
    payload = resp.json['data']
    assert payload['count'] <= 3
