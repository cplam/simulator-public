import timeit

def test_api(client, verbose=False):
    start_time = timeit.default_timer()
    test_api_time(client, verbose)
    test_pause_toggle(client, verbose)
    test_api_weather(client, verbose)
    end_time = timeit.default_timer()
    print(f'API tests completed in {end_time - start_time:.2f} seconds')

def test_api_time(client, verbose=False):
    response = client.get('/api/worldstatus/time')
    if verbose or __name__ == '__main__':
        print(response.json)
    assert response.status_code == 200
    assert 'timestamp' in response.json
    assert 'data' in response.json
    assert 'http_status' in response.json

def test_api_weather(client, verbose=False):
    response = client.get('/api/worldstatus/weather')
    if verbose or __name__ == '__main__':
        print(response.json)
    assert response.status_code == 200
    assert 'timestamp' in response.json
    assert 'data' in response.json
    assert 'http_status' in response.json


def test_pause_toggle(client, verbose=False):
    get_resp = client.get('/api/worldstatus/pause')
    assert get_resp.status_code == 200
    initial = get_resp.json['data']['paused']

    # toggle via explicit set
    set_resp = client.post('/api/worldstatus/pause', json={'paused': not initial})
    assert set_resp.status_code == 200
    assert set_resp.json['data']['paused'] is not None

    fetch_resp = client.get('/api/worldstatus/pause')
    assert fetch_resp.status_code == 200
    assert fetch_resp.json['data']['paused'] == (not initial)

    # toggle using action
    toggle_resp = client.post('/api/worldstatus/pause', json={'action': 'toggle'})
    assert toggle_resp.status_code == 200
    assert toggle_resp.json['data']['paused'] == initial

    # ensure time API includes paused field
    time_resp = client.get('/api/worldstatus/time')
    assert 'paused' in time_resp.json['data']
