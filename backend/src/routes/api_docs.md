## Session: Agent API

This section documents the Agent-related HTTP and WebSocket endpoints available under the `/api/agent` prefix.

Endpoints
--------

- GET /api/agent/
	- Description: Return a summary list of agents (id, name, and small summary). Used to populate agent dropdowns and quick lists.
	- Response: JSON { data: [ { user_id, name, ... }, ... ], timestamp, http_status }

- GET /api/agent/manager/time-feed
	- Description: Return a recent time-notification feed produced by the AgentManager. Useful for polling agent tick updates and notifications.
	- Response: JSON { data: { time_unit_minutes, count, notifications }, timestamp, http_status }

- WebSocket /api/agent/manager/time/ws
	- Description: WebSocket endpoint providing an initial snapshot and push updates from the AgentManager (time notifications). Use for live UI updates.
	- Payloads: JSON messages with type `snapshot` or `update` containing time_unit_minutes and notifications.

- GET /api/agent/<user_id>
	- Description: Return the full agent profile for `user_id`. If query param `fields` is provided (comma-separated), returns only that subset and reports missing fields.
	- Query params: fields=age,goals
	- Response: JSON { data: profile|{user_id, fields:{...}}, timestamp, http_status }

- GET /api/agent/conversations
	- Description: Return conversations, optionally filtered by participants or conversation_id. Supports pagination with offset/limit and ordering.
	- Query params: participants=Alice,Bob (or id pairs), conversation_id=5, offset=0, limit=20, sort=started_at, order=desc
	- Response: JSON { data: { conversations: [...], total, offset, limit }, timestamp, http_status }

- GET /api/agent/<user_id>/test_todo
	- Description: Trigger the agent's todo-list planning method and return the resulting plan along with system/user prompts (for debugging).
	- Response: JSON { data: { user_id, todo_list, system_prompt, user_prompt }, timestamp, http_status }

- POST /api/agent/<user_id>/decide_activity
	- Description: Agent decides what activity to do next based on profile, goals, and todo list.
	- Response: JSON { data: { user_id, response }, timestamp, http_status }

- GET /api/agent/<user_id>/test_invoke
	- Description: Invoke the agent to do action with any prompt you want / Send agent fake stimuli
	- Response: JSON { data: { user_id, response }, timestamp, http_status }

- POST /api/agent/<user_id>/invoke
	- Description: Send a custom prompt/message to invoke the agent's action loop with the given stimuli.
	- Body: JSON { "message": "string" } (also accepts "prompt" or "user_prompt")
	- Response: JSON { data: { user_id, response }, timestamp, http_status }

- POST /api/agent/<user_id>/interview-mock
	- Description: Mock interview endpoint for testing. Returns a hardcoded response without LLM call.
	- Body: JSON { "message": "string" }
	- Response: JSON { data: { user_id, message, response }, timestamp, http_status }

- POST /api/agent/<user_id>/interview
	- Description: Handle an interview/chat with an agent. The agent uses LLM to generate a response based on its personality and context.
	- Body: JSON { "message": "string" }
	- Response: JSON { data: { user_id, message, response }, timestamp, http_status }

- GET /api/agent/relationships/all
	- Description: Return relationships for all agents in a single payload to avoid N+1 requests. Useful for network/graph UIs.
	- Response: JSON { data: { count, agents: [ { user_id, name, relationships }, ... ] }, timestamp, http_status }

- GET /api/agent/<user_id>/<field>
	- Description: Return a single whitelisted field for the agent. Supported fields include `name`, `age`, `personality`, `identity`, `habits`, `hobbies`, `goals`, `current_position`, `current_venue`, `memory_stream`, `relationships`.
	- Response: JSON { data: { user_id, field, value }, timestamp, http_status }

- GET /api/agent/<user_id>/memories/short
	- Description: Return the agent's short-term memories (sanitized). Useful for quick inspection of recent events.
	- Response: JSON { data: { user_id, count, short_term_memory: [...] }, timestamp, http_status }

- GET /api/agent/<user_id>/memories/long
	- Description: Return the agent's long-term memories (sanitized). Useful for debugging aggregated memory storage.
	- Response: JSON { data: { user_id, count, long_term_memory: [...] }, timestamp, http_status }

- GET /api/agent/<user_id>/memories
	- Description: Paginated, filterable memory retrieval. Supports many query params (type, limit, offset, sort, order, q, involved, fields) and returns metadata and items.
	- Query params (examples): type=short|long|all, limit=20|all, offset=0, sort=timestamp|importance|happiness, order=asc|desc, q=substring, involved=name, fields=timestamp,details
	- Response: JSON { data: { user_id, type, total, limit, offset, sort, order, items: [...], ... }, timestamp, http_status }

- GET /api/agent/search
	- Description: Search agents by name or identity (case-insensitive substring). Supports optional filters: min_age, max_age, limit.
	- Query params: query, min_age, max_age, limit
	- Response: JSON { data: { query, count, results: [ { user_id, name, age }, ... ] }, timestamp, http_status }

- GET /api/agent/batch
	- Description: Batch fetch selected fields for multiple agents. Requires `ids` and `fields` query params. Returns per-agent field maps, plus lists of missing agents and invalid fields when applicable.
	- Query params: ids=1,2,3&fields=name,age,goals
	- Response: JSON { data: { count, agents: [ { user_id, fields:{...} }, ... ], missing_agents?, invalid_fields? }, timestamp, http_status }

- GET /api/agent/<user_id>/movement/path
	- Description: Return current movement path and position info for an agent, including progress (0.0–1.0).
	- Response: JSON { data: { user_id, current_position, movement_path, path_index, is_moving, target_position, progress }, timestamp, http_status }

- GET /api/agent/<user_id>/movement/next-step
	- Description: Get the next step position in the current movement path and remaining steps count.
	- Response: JSON { data: { user_id, current_position, next_step, steps_remaining, is_moving }, timestamp, http_status }

- WebSocket /api/agent/<user_id>/movement/ws
	- Description: WebSocket endpoint providing real-time movement updates for a specific agent. Sends position, path, and speed data on each tick.
	- Payloads: JSON messages with type (snapshot|update), user_id, current_position, movement_path, path_index, is_moving, target_position, progress, moving_speed, server_time_ms

Notes and usage tips
--------------------
- All responses follow the common wrapper: `{ data: ..., timestamp: <ISO8601>, http_status: <int> }` unless an HTTP status-only response (like 304) is returned.
- For endpoints that accept or return potentially large objects (memories, world map), the server sanitizes or truncates fields where appropriate (e.g., strips `_embedding`).
- The test planning endpoints call into agent planning methods that may use an LLM; they intentionally return the system/user prompts to help debugging and reproducibility.

If you want, I can also add example `curl` commands for each endpoint or add a small `/api/docs` HTML page that renders this document.

