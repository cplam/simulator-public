# Memory System Tests

This directory contains unit tests for the `MemorySystem` and related components in the backend.

## Test Files

### 1. `test_memory.py`
Tests basic memory operations and data integrity.
- **`test_connect_and_move_clear`**: Verifies that `move_short_to_long` correctly moves items from short-term to long-term memory without data loss, and `clear_short_term` works as expected.
- **`test_move_short_to_long_selective`**: Checks that the consolidation process selectively chooses important/happy/relevant memories rather than moving everything.
- **`test_retrieve_keysearch`**: Verifies keyword-based retrieval.
- **`test_retrieve_scorebased`**: Verifies score-based retrieval returns results.

### 2. `test_memory_reflection.py`
Tests the memory reflection mechanism (LLM integration).
- **`test_create_memory_from_event`**: Mocks the LLM to ensure that when an event occurs, the system generates a reflection, importance score, and happiness score, and stores them correctly.
- **`test_create_memory_fallback`**: Ensures that if the LLM fails or returns invalid JSON, the system falls back to default values (original details, importance 5.0, happiness 0.0).

### 3. `test_move_short_to_long_stability.py`
- **`test_move_short_to_long_relevance_stability`**: Ensures that the memory consolidation process is deterministic. Given the same inputs, it should always select the same set of memories to move to long-term storage.

### 4. `test_relevance_query.py`
Tests the semantic relevance calculation.
- **`test_get_relevance_speed`**: Benchmarks the speed of vectorized retrieval vs. iterative retrieval.
- **`test_get_relevance_accuracy_triplet`**: Verifies that the embedding similarity logic works correctly (e.g., "A" is more similar to "B" than "C"). *Note: This test mocks the embedding model to ensure deterministic results in the test environment.*

### 5. `test_score_normalization.py`
- **`test_retrieve_scorebased_rank_normalization`**: Verifies that the scoring system uses rank-based normalization (percentiles) rather than min-max normalization, ensuring fair weighting between Recency, Relevance, Importance, and Happiness.

### 6. `test_time_and_recency.py`
- **`test_recency_score_units`**: Verifies that the recency score calculation correctly decays over time based on the sandbox time.

## Running Tests

To run all memory tests:
```bash
pytest backend/tests/memory_test/
```
