try:
    from openai import OpenAI, RateLimitError, APIError  # Optional; only needed for LLM usage
except Exception:  # pragma: no cover - optional dependency
    OpenAI = None
    RateLimitError = Exception  # Fallback for type checking
    APIError = Exception

import numpy as np
import json
import inspect
import time
import threading
from .AgentTools import *
from typing import Any, Optional
from .Utils import JsonUtils

# Defer heavy deps (sentence_transformers / tensorflow) unless embeddings explicitly enabled
import os
_DISABLE_EMB = str(os.environ.get('SIM_DISABLE_EMBEDDINGS', '0')).strip() == '1'
_ST_IMPORTED = False
SentenceTransformer = None  # type: ignore

BASE_URL = "https://aihubmix.com/v1"
DEFAULT_TEMPERATURE = 0.6
MAX_TOOLCALL_DEPTH = 8

# Limit concurrent API calls to avoid hitting rate limits
_API_SEMAPHORE = threading.BoundedSemaphore(3)

class Tokenizer:
    """Global Sentence Transformer encoder (singleton).

    Provides batch `encode` with optional normalization and numpy output.
    """
    _instance: Any = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(Tokenizer, cls).__new__(cls)
            cls._instance.model = None
            if not _DISABLE_EMB:
                global SentenceTransformer, _ST_IMPORTED
                if not _ST_IMPORTED:
                    try:
                        from sentence_transformers import SentenceTransformer as _ST
                        SentenceTransformer = _ST
                        _ST_IMPORTED = True
                        # Avoid TensorFlow path: transformers honors TRANSFORMERS_NO_TF
                        os.environ.setdefault('TRANSFORMERS_NO_TF', '1')
                        os.environ.setdefault('USE_TF', '0')
                    except Exception:
                        SentenceTransformer = None
                if SentenceTransformer is not None:
                    try:
                        cls._instance.model = SentenceTransformer('all-MiniLM-L6-v2')  # Lightweight, fast model
                    except Exception:
                        cls._instance.model = None
        return cls._instance

    def encode(self, texts, *, normalize: bool = True, numpy: bool = True, show_progress_bar: bool = False):
        """Encode a string or list of strings.

        - If `numpy` is True, returns numpy array(s).
        - If `normalize` is True, embeddings are L2-normalized.
        """
        # Support both single string and list[str]
        single_input = False
        if isinstance(texts, str):
            texts = [texts]
            single_input = True

        if self.model is not None:
            embs = self.model.encode(
                texts,
                convert_to_numpy=numpy,
                normalize_embeddings=normalize,
                show_progress_bar=show_progress_bar,
            )
        else:
            # Hash-based deterministic embedding fallback (dimension 384 to match expected shape)
            dim = 384
            vecs = []
            for t in texts:
                rng = np.random.default_rng(abs(hash(t)) % (2**32))
                v = rng.standard_normal(dim).astype(np.float32)
                if normalize:
                    n = np.linalg.norm(v)
                    if n > 0:
                        v /= n
                vecs.append(v)
            embs = np.vstack(vecs)

        if numpy and isinstance(embs, np.ndarray) and embs.dtype != np.float32:
            embs = embs.astype(np.float32, copy=False)

        if single_input:
            # Return a single vector
            return embs[0] if numpy else embs[0]
        return embs

class LLM:
    def __init__(self, model_name: str):
        if OpenAI is None:
            raise ImportError("openai package not installed; LLM cannot be used. Tokenizer remains available.")
        try:
            self.client = OpenAI(
                base_url=BASE_URL,
                api_key="sk-cKVHQJyATsiifYd95bDd471b49D1429f9aBb00Ee908fC524",  # Use your actual API key here
                timeout=30.0  # Add 30 second timeout
            )
            print(f"[LLM] OpenAI client initialized successfully with model: {model_name}")
            print(f"[LLM] Base URL: {BASE_URL}")
        except Exception as e:
            import traceback
            print(f"[LLM ERROR] Failed to initialize OpenAI client: {e}")
            print(f"[LLM ERROR] Exception type: {type(e).__name__}")
            traceback.print_exc()
            self.client = None
        self.model = model_name
        self.max_context_chars = 50000  # Conservative limit to prevent overflow
        self.api_failure_count = 0  # Track consecutive API failures
        
        # Test API connectivity on init
        if self.client:
            self._test_api_connectivity()
    
    def _test_api_connectivity(self):
        """Test if the API is reachable and returning valid responses."""
        try:
            print("[LLM] Testing API connectivity...")
            test_response = self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": "test"}],
                temperature=0.0,
                max_tokens=10
            )
            if test_response and getattr(test_response, 'choices', None):
                print("[LLM] ✓ API connectivity test PASSED - service is responsive")
                return True
            else:
                print("[LLM] ✗ API connectivity test FAILED - empty response from service")
                print("[LLM] The API service may be down or misconfigured")
                return False
        except Exception as e:
            print(f"[LLM] ✗ API connectivity test FAILED: {type(e).__name__}: {e}")
            print(f"[LLM] Check: 1) Network connectivity, 2) API key validity, 3) Proxy status (aihubmix.com)")
            return False
    
    def _check_context_length(self, messages):
        """Check and log context information. Note: actual failures are API-side, not client-side."""
        total_chars = 0
        for msg in messages:
            # Handle both dict and Pydantic objects (ChatCompletionMessage)
            if isinstance(msg, dict):
                content = msg.get("content", "")
            else:
                content = getattr(msg, "content", "")
            total_chars += len(content) if content else 0
        
        # Only warn if context is EXTREMELY large (>100KB)
        if total_chars > 100000:
            print(f"[LLM] WARNING: Context length ({total_chars} chars) is very large")
            print(f"[LLM] Consider reducing message history to improve performance")
        
        return total_chars

    def _call_with_retry(self, func, max_retries: int = 2, base_delay: float = 2.0):
        """Execute an API call with exponential backoff retry on rate limit errors."""
        # Robust exponential backoff with per-attempt jitter and a sensible default retry count.
        last_exception = None
        max_retries = max_retries if max_retries and max_retries > 0 else 5
        max_delay = 60.0
        jitter_max = 1.5
        for attempt in range(max_retries):
            try:
                # Acquire semaphore before performing the API call to limit parallel requests
                _API_SEMAPHORE.acquire()
                try:
                    return func()
                finally:
                    _API_SEMAPHORE.release()
            except RateLimitError as e:
                last_exception = e
                if attempt < max_retries - 1:
                    delay = min(max_delay, base_delay * (2 ** attempt))
                    jitter = np.random.uniform(0, jitter_max)
                    total_sleep = delay + jitter
                    print(f"[LLM] Rate limited (attempt {attempt + 1}/{max_retries}), retrying in {total_sleep:.1f}s...")
                    time.sleep(total_sleep)
                    continue
                else:
                    print(f"[LLM] Rate limit exceeded after {max_retries} attempts")
                    raise
            except APIError:
                # Non-rate-limit API errors should not be retried here
                raise
            except Exception:
                # Bubble up unexpected exceptions (network, serialization, etc.)
                raise
        if last_exception:
            raise last_exception
        return None

    def _get_message(self, messages, tools, temperature):
        """Call the API and return the first choice message.

        Returns a fallback empty-content message if the API returns null/empty
        choices (e.g. proxy error, rate limiting, timeout).
        """
        # Get context info (does NOT trigger false warnings anymore)
        total_chars = self._check_context_length(messages)
        
        try:
            # print("|API CALL|", end="")
            # Call synchronously through the retry helper which now uses a semaphore to limit concurrency.
            result = self._call_with_retry(lambda: self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                tools=tools or [],
                temperature=temperature,
            ))
        except Exception as e:
            print(f"[LLM] ERROR: API call exception: {type(e).__name__}: {e}")
            print(f"[LLM] Request details: {len(messages)} messages, ~{total_chars} chars, {len(tools) if tools else 0} tools")
            self.api_failure_count += 1
            print(f"[LLM] API failure count: {self.api_failure_count}")
            
            # Try to extract error details
            if hasattr(e, 'response') and e.response:
                try:
                    error_data = e.response.json()
                    print(f"[LLM] API Error Response: {error_data}")
                except:
                    pass
            
            class _EmptyMsg:
                content = ""
                tool_calls = None
            return _EmptyMsg()
        
        # Check for empty choices (API returned successfully but with no response)
        if not result or not getattr(result, 'choices', None):
            self.api_failure_count += 1
            print(f"[LLM] WARNING: API returned null/empty choices (attempt #{self.api_failure_count})")
            print(f"[LLM] Request: {len(messages)} messages, ~{total_chars} chars, {len(tools) if tools else 0} tools")
            print(f"[LLM] This indicates SERVICE ISSUE: proxy error, rate limit, timeout, or API misconfiguration")
            
            # Log actual response structure for debugging
            if result:
                print(f"[LLM] DEBUG: Response object exists but choices is empty/null")
                print(f"[LLM] DEBUG: Response type: {type(result)}")
                #print(f"[LLM] DEBUG: Response attributes: {dir(result)[:10] if hasattr(result, '__dict__') else 'N/A'}")
            
            print(f"[LLM] Recommendation: Check proxy health (aihubmix.com), API rate limits, or network connectivity")
            print("[LLM] Returning empty response (content='', tool_calls=None)")
        
            class _EmptyMsg:
                content = ""
                tool_calls = None
            return _EmptyMsg()
        
        # Reset failure counter on successful response
        self.api_failure_count = 0
        return result.choices[0].message

    def single_prompting(self, user: str, caller: Any = None, tools: Any = None, temperature: float = DEFAULT_TEMPERATURE) -> str | dict:
        if self.client is None:
            raise RuntimeError("[LLM ERROR] OpenAI client is not initialized. Check initialization logs for details.")
        messages = []
        messages.append({"role": "user", "content": user})
        response = self._get_message(messages, tools, temperature)

        response = self.handle_tool_calls(messages, response, caller, tools)
        response = JsonUtils.to_dict(response)
        try:
            return json.loads(response)
        except Exception:
            return response

    def system_prompting(self, user: str, system: str, caller: Any = None, tools: Any = None, temperature: float = DEFAULT_TEMPERATURE, force_toolcall_message: str = "") -> str | dict:
        # print(f"[{caller.agent.name if caller else 'Unknown'}] System prompting: {system}")
        
        messages = []
        messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": user})
        response = self._get_message(messages, tools, temperature)

        response = self.handle_tool_calls(messages, response, caller, tools, force_toolcall_message=force_toolcall_message)
        try:
            response = JsonUtils.to_dict(response)
            return json.loads(response)
        except Exception:
            return response

    def history_prompting(self, user: Optional[str] = None, caller: Any = None, system: Optional[str] = None, history: Optional[list] = None, tools: Any = None, temperature: float = DEFAULT_TEMPERATURE, force_toolcall_message: str = "", stop_force_check: Any = None) -> tuple[str | dict, list]:
        if self.client is None:
            raise RuntimeError("[LLM ERROR] OpenAI client is not initialized. Check initialization logs for details.")
        if not user and not history:
            raise Exception("Invalid prompting: please enter either user or history")
        
        # print(f"[{caller.agent.name if caller else 'Unknown'}] History prompting: {user} \n History:{history}")

        messages = []
        if system:
            messages.append({"role": "system", "content": system})

        # Add history messages
        if history:
            for msg in history:
                messages.append(msg)

        # Add current user message
        if user:
            messages.append({"role": "user", "content": user})

        response = self._get_message(messages, tools, temperature)

        response = self.handle_tool_calls(messages, response, caller, tools, force_toolcall_message=force_toolcall_message, stop_force_check=stop_force_check)
        messages.append(response)
        try:
            response = JsonUtils.to_dict(response)
            return json.loads(response)
        except Exception:
            return response

    def message_prompting(self, messages: list, caller: Any = None, tools: Any = None, temperature: float = DEFAULT_TEMPERATURE, depth:int = 1, force_toolcall_message: str = "", stop_force_check: Any = None) -> Any:
        if self.client is None:
            raise RuntimeError("[LLM ERROR] OpenAI client is not initialized. Check initialization logs for details.")
        response = self._get_message(messages, tools, temperature)

         # Handle tool calls if any
        return self.handle_tool_calls(messages, response, caller, tools, depth=depth, force_toolcall_message=force_toolcall_message, stop_force_check=stop_force_check)
        
    def handle_tool_calls(self, messages: list, response: Any, caller: Any, tools: Any, depth: int = 1, force_toolcall_message: str = "", stop_force_check: Any = None) -> Any:
        # Support both dict-like and attribute access message objects
        if isinstance(response, dict):
            tool_calls = response.get("tool_calls")
            content = response.get("content", "")
        else:
            tool_calls = getattr(response, "tool_calls", None)
            content = getattr(response, "content", "")
        content = content.strip() if content else ""

        # Handle store log
        if caller and hasattr(caller, 'store_log'):
            caller.store_log(f"Prompt: {messages[0:1] if len(messages) >= 2 else messages[0]}")
            if content: caller.store_log(f"Response: {content}")
            if tool_calls: caller.store_log(f"Tool calls: {tool_calls}")

        if depth >= MAX_TOOLCALL_DEPTH:
            print(f"[LLM] [{caller.agent.name}] Maximum tool call depth reached, returning response without further tool calls.")
            print(f"[LLM] [{caller.agent.name}] Final response at max depth: {str((content if content else (tool.function.name for tool in tool_calls)) if tool_calls else messages)}")
            caller.agent.reset_action_states()
            return None

        if tool_calls:
            # Call the functions
            available_functions = {}
            for tool in tools:
                func = tool.get("function", {})
                if func:
                    available_functions[func["name"]] = eval("caller." + func["name"])

            # extend conversation with assistant's reply as a history
            messages.append(response)
            
            # Call 1 function and add the response
            for tool_call in tool_calls:
                function_name = tool_call.function.name.strip()
                function_to_call = available_functions[function_name]
                function_args = json.loads(tool_call.function.arguments)

                # Get the function signature and call the function with given arguments
                sig = inspect.signature(function_to_call)
                call_args = {
                    k: function_args.get(k, v.default)
                    for k, v in sig.parameters.items()
                    if k in function_args or v.default is not inspect.Parameter.empty
                }

                # print(f"[LLM] [{caller.agent.name}] Calling tool: {function_name} ({content if content else "No explanation given"})")
                function_response = function_to_call(**call_args)

                # A None return means the tool is an exit point. Don't add a tool message or recurse further.
                if function_response is None:
                    # print("Exit by toolcall endpoint")
                    return response
                function_response = str(function_response)

                # Put output into a tool message
                tool_message = {
                        "role": "tool",
                        "tool_call_id": tool_call.id, # Needed for Parallel Tool Calling
                        "name": function_name,
                        "content": function_response,
                    }

                # Extend conversation with function response
                messages.append(tool_message)

                # Recurse to get final response
            return self.message_prompting(messages, caller=caller, tools=tools, temperature=DEFAULT_TEMPERATURE, depth=depth+1, force_toolcall_message=force_toolcall_message, stop_force_check=stop_force_check)

        else:
            # Stop forcing tool calls if the caller signals completion (e.g. agent already spoke)
            # if force_toolcall_message and stop_force_check and callable(stop_force_check) and stop_force_check():
            #     return response
            if force_toolcall_message:
                return self.message_prompting(messages + [{"role": "user", "content": force_toolcall_message}], caller=caller, tools=tools, temperature=DEFAULT_TEMPERATURE, depth=depth+1, force_toolcall_message=force_toolcall_message, stop_force_check=stop_force_check)
            # print("Exit by no toolcall")
            return response
        

class GPT5(LLM):
    def __init__(self):
        super().__init__("gpt-5")
