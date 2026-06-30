from tests import _agent_demo
from tests import test_memory
from tests import test_relevance_query
from tests import test_time_and_recency
from tests import test_agents_schema
from tests import test_api

from backend import app

import timeit

if __name__ == '__main__':
    print('Running all tests...')
    client = app.app.test_client()

    start_time = timeit.default_timer()
    #_agent_demo.main()
    # test_memory.test_connect_and_move_clear()
    # test_memory.test_retrieve_keysearch()
    # test_memory.test_retrieve_scorebased()
    # test_memory.test_retrieve_scorebased2()
    # test_memory.test_retrieve_scorebased2()
    # test_memory.test_move_short_to_long_selective()
    # test_relevance_query.test_get_relevance_accuracy_triplet()
    test_time_and_recency.test_recency_score_units()

    test_api.test_api(client)
    end_time = timeit.default_timer()
    print(f'All tests completed in {end_time - start_time:.2f} seconds.')

def api_test():
    print('Running API tests...')
    client = app.app.test_client()

    test_api.test_api(client, verbose=True)
    print('API tests completed.')
