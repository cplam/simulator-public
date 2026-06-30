from __future__ import annotations
from typing import Any, Dict, List, Optional, Tuple
from datetime import datetime, timezone
import os
import numpy as np
import tqdm as tqdm

from time import perf_counter
from .LLM import Tokenizer
from .Sandbox import Sandbox

class MemorySystem:
    """Memory system operating on the associated Agent.memory_stream.

    Provided operations:
    - move_short_to_long: move all short-term events into long-term storage
    - clear_short_term: empty the short_term_memory list
    - retrieve_keysearch: keyword-based search across all memory events
    - retrieve_scorebased: score-based top-k retrieval (score = r_c + i + r_e + h)

    Notes:
    - get_recency / get_relevance are placeholders returning 1 for now.
    - All methods mutate/inspect the Agent.memory_stream directly.
    """

    def __init__(self, agent: Any) -> None:
        self.agent = agent  # reference to Agent
        # Caches to speed up relevance calculation (global encoder via Tokenizer)
        # Cache for text -> embedding (np.ndarray, normalized)
        self._embedding_cache: Dict[str, Any] = {}
        # Cache for query tuple -> embeddings matrix (np.ndarray, normalized)
        self._query_cache: Dict[Tuple[str, ...], Any] = {}

    # -------- internal helpers --------
    def _get_stream_lists(self) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        ms = getattr(self.agent, "memory_stream", {}) or {}
        stm = ms.get("short_term_memory", [])
        ltm = ms.get("long_term_memory", [])
        if not isinstance(stm, list):
            stm = []
        if not isinstance(ltm, list):
            ltm = []
        return stm, ltm

    def _set_stream_lists(self, stm: List[Dict[str, Any]], ltm: List[Dict[str, Any]]) -> None:
        if not hasattr(self.agent, "memory_stream") or not isinstance(self.agent.memory_stream, dict):
            self.agent.memory_stream = {}
        self.agent.memory_stream["short_term_memory"] = stm
        self.agent.memory_stream["long_term_memory"] = ltm

    def _iter_all_events(self) -> List[Dict[str, Any]]:
        stm, ltm = self._get_stream_lists()
        return list(stm) + list(ltm)

    def _iter_all_events_with_origin(self) -> tuple[list[Dict[str, Any]], list[str]]:
        stm, ltm = self._get_stream_lists()
        events: list[Dict[str, Any]] = []
        origins: list[str] = []
        for ev in stm:
            events.append(ev)
            origins.append("short")
        for ev in ltm:
            events.append(ev)
            origins.append("long")
        return events, origins

    def _format_event(self, ev: Dict[str, Any]) -> Dict[str, Any]:
        inv = ev.get("involved_agents", [])
        inv = inv if isinstance(inv, list) else []
        formatted: Dict[str, Any] = {
            "timestamp": ev.get("timestamp"),
            "details": ev.get("details"),
            "involved_agents": inv
        }
        return formatted
    
    # -------- public operations --------
    def move_short_to_long(self) -> None | List:
        """Selective consolidation of short-term memories into long-term.

        New behavior (re-implementation):
        - Keep short-term memories (do NOT clear them).
                - Choose top-k (k=3 by default) memories along three axes:
                        1. Absolute happiness (|h|) highest
                        2. Importance highest
                        3. Max semantic relevance to agent goals (if any goals; skip otherwise)
                            * For each event we compute cosine similarity against each goal embedding
                                and take the MAX across goals (instead of previous mean aggregation).
        - Union these sets (deduplicate by (timestamp, details)).
        - Do NOT insert duplicates already present in long-term (same key).
        - Return list of the events (dict references) that were copied.

        Notes:
        - Embeddings for events and goals are batch-computed & cached.
        - Events lacking numeric fields treat missing values as 0.
        - If short-term < k, we just take all available for that dimension.
        - If agent has no goals, the goal relevance channel is skipped (<= 2k additions).
        """
        DEFAULT_K = 3
        k = DEFAULT_K

        stm, ltm = self._get_stream_lists()
        if not stm:
            return []  # nothing to do

        # --- Prepare embeddings for short-term events (batch) ---
        texts: List[str] = []
        idxs: List[int] = []
        for idx, ev in enumerate(stm):
            if ev.get("_embedding") is None:
                det = str(ev.get("details", ""))
                if det in self._embedding_cache:
                    ev["_embedding"] = self._embedding_cache[det]
                else:
                    texts.append(det)
                    idxs.append(idx)
        if texts:
            batch_embs = self._encode_texts(texts)
            for j, si in enumerate(idxs):
                emb = batch_embs[j]
                stm[si]["_embedding"] = emb
                self._embedding_cache[str(stm[si].get("details", ""))] = emb

        # --- Helper to get key ---
        def _key(ev: Dict[str, Any]):
            return (ev.get("timestamp"), ev.get("details"))

        # --- Build numeric arrays ---
        importance = np.array([float(ev.get("importance", 0) or 0) for ev in stm], dtype=float)
        happiness = np.array([abs(float(ev.get("happiness", 0) or 0)) for ev in stm], dtype=float)

        # --- Select top-k by importance and abs happiness ---
        def top_k_indices(arr: np.ndarray, kk: int):
            """Return top-k indices deterministically.

            Previous implementation used np.argpartition which is fast but NOT stable:
            when multiple elements share identical (or near-identical due to rounding)
            values at the k-th boundary, the subset chosen can vary run-to-run, leading
            to different memory selections even though inputs are unchanged.

            We switch to a stable full argsort (mergesort) on -arr so ties preserve
            original index order, yielding deterministic selection. NaNs (if any)
            are treated as -inf so they sink to the bottom.
            """
            if arr.size == 0 or kk <= 0:
                return []
            kk = min(kk, arr.size)
            # Replace NaN with -inf for consistent ordering
            if np.isnan(arr).any():
                arr = arr.copy()
                arr[np.isnan(arr)] = -np.inf
            order = np.argsort(-arr, kind="mergesort")  # stable
            return order[:kk].tolist()

        idx_imp = top_k_indices(importance, k)
        idx_hap = top_k_indices(happiness, k)

        # --- Goal relevance average (if goals exist) ---
        goals = getattr(self.agent, 'goals', []) or []
        idx_goal: List[int] = []
        goal_relevance_scores: Optional[np.ndarray] = None
        if goals:
            # Encode goals (cache by tuple)
            gkey = tuple(map(str, goals))
            G = self._query_cache.get(gkey)
            if G is None:
                G = self._encode_texts(list(goals))
                self._query_cache[gkey] = G
            if G.size > 0:
                # Event embedding matrix
                E = np.vstack([np.asarray(ev.get("_embedding")) for ev in stm])
                sims = E @ G.T  # shape: (n_events, n_goals)
                # NEW: use MAX across goals instead of MEAN
                goal_relevance_scores = sims.max(axis=1)
                idx_goal = top_k_indices(goal_relevance_scores, k)

        # Debug: print candidate memories with their respective scores
        def _fmt_ev(i: int, score_name: str, score_val: float):
            ev = stm[i]
            # Avoid dumping full embedding in debug; show first 60 chars of details
            det = ev.get('details', '')
            short_det = (det[:57] + '...') if len(det) > 60 else det
            return {
                'idx': i,
                'timestamp': ev.get('timestamp'),
                'details': short_det,
                score_name: round(float(score_val), 4),
            }
        if False:  # Set to True to enable debug printing
            imp_list = [_fmt_ev(i, 'importance', importance[i]) for i in idx_imp]
            hap_list = [_fmt_ev(i, 'abs_happiness', happiness[i]) for i in idx_hap]
            if goal_relevance_scores is not None:
                rel_list = [_fmt_ev(i, 'goal_relevance', goal_relevance_scores[i]) for i in idx_goal]
            else:
                rel_list = []

            print("\n\n[DEBUG] Selected memories by importance:")
            for row in imp_list:
                print("  ", row)
            print("[DEBUG] Selected memories by abs happiness:")
            for row in hap_list:
                print("  ", row)
            if goals:
                print("[DEBUG] Selected memories by goal relevance:")
                for row in rel_list:
                    print("  ", row)
            else:
                print("[DEBUG] Goal relevance skipped (no goals).")
            print()

        # --- Union of candidate indices ---
        cand_indices = set(idx_imp) | set(idx_hap) | set(idx_goal)
        if not cand_indices:
            return []

        candidates = [stm[i] for i in cand_indices]

        # --- Deduplicate within candidates by key ---
        seen_keys = set()
        unique_cands: List[Dict[str, Any]] = []
        for ev in candidates:
            kkey = _key(ev)
            if kkey not in seen_keys:
                seen_keys.add(kkey)
                unique_cands.append(ev)

        # --- Avoid duplicates already in long-term ---
        ltm_existing_keys = { _key(ev) for ev in ltm }
        to_add: List[Dict[str, Any]] = []
        for ev in unique_cands:
            if _key(ev) not in ltm_existing_keys:
                # Copy (shallow) but keep embedding to avoid recompute later
                # You may choose to deep copy; for now shallow copy is fine.
                new_ev = dict(ev)
                to_add.append(new_ev)
                ltm_existing_keys.add(_key(ev))

        if to_add:
            ltm.extend(to_add)
            # persist updated lists (stm unchanged)
            self._set_stream_lists(stm, ltm)

        return to_add

    def clear_short_term(self) -> None:
        _, ltm = self._get_stream_lists()
        self._set_stream_lists([], ltm)
        return None

    def add_long_term_memory(self, event: Dict[str, Any]) -> None:
        """Directly add a memory event to the long-term storage."""
        _, ltm = self._get_stream_lists()
        ltm.append(event)
        # We don't need to set_stream_lists because ltm is a reference to the list in the dict,
        # but for safety/consistency with other methods:
        stm, _ = self._get_stream_lists()
        self._set_stream_lists(stm, ltm)

    def initialize_longterm_embeddings(self, verbose: bool = False) -> None:
        """Batch-encode and store `_embedding` for existing long_term_memory.

        This addresses the case where agents are initialized with pre-filled
        long-term memories so we don't recompute embeddings later.
        """
        _, ltm = self._get_stream_lists()
        if not ltm:
            return None
        texts: List[str] = []
        idxs: List[int] = []
        for idx, ev in enumerate(ltm):
            if ev.get("_embedding") is None:
                det = str(ev.get("details", ""))
                if det in self._embedding_cache:
                    ev["_embedding"] = self._embedding_cache[det]
                else:
                    if det:
                        texts.append(det)
                        idxs.append(idx)
        if not texts:
            return None
        if verbose:
            print(f"Initializing long-term embeddings for {len(texts)} events...")
        embs = self._encode_texts(texts)
        for j, li in enumerate(idxs):
            emb = embs[j]
            ltm[li]["_embedding"] = emb
            self._embedding_cache[str(ltm[li].get("details", ""))] = emb
        # Persist back
        stm, _ = self._get_stream_lists()
        self._set_stream_lists(stm, ltm)
        return None

    # Keep generic retrieve/reflect as placeholders for now
    def retrieve(self, query: Optional[Dict[str, Any]] = None):
        return None

    def reflect(self):
        """Consolidate short-term memories to long-term.
        
        This moves important memories from STM to LTM based on importance,
        happiness, and goal relevance. Insights/reflections are generated
        separately by Agent.daily_reflection().
        """
        return self.move_short_to_long()

    # -------- retrieval helpers --------
    def get_recency(self, event: Dict[str, Any]) -> float:
        """Compute recency score based on sandbox time units.
        Let x be the difference in time between the sandbox current time and the event's timestamp,
        measured in time units (1 unit = `Sandbox.time_unit_minutes` minutes). Then:
            recency_score = 1 / abs(x)

        Handling:
        - If timestamp missing or unparsable -> return 0.0 (no recency information)
                - If x == 0 -> return +inf theoretically; we clamp by returning a large value (e.g., 1e6)
                    to avoid division-by-zero while reflecting extremely recent event.
        - If Sandbox not available -> return 0.0
        """
        try:
            ts_s = str(event.get("timestamp", "")).strip()
            if not ts_s:
                return 0.0

            # Access existing sandbox without creating a new one
            sandbox = Sandbox.get_instance()
            if sandbox is None:
                return 0.0
            # Sandbox stores naive datetime in current_time; tests expose current_time_dt
            current_dt = getattr(sandbox, 'current_time_dt', None)
            if current_dt is None:
                # Fallback: attempt to parse string representation
                current_dt = sandbox.get_datetime()
            if isinstance(current_dt, datetime):
                if current_dt.tzinfo is None:
                    current_dt = current_dt.replace(tzinfo=timezone.utc)
                else:
                    current_dt = current_dt.astimezone(timezone.utc)
            unit_minutes = max(1, int(getattr(sandbox, 'time_unit_minutes', 30)))

            # Parse event timestamp as UTC-aware
            if ts_s.endswith('Z'):
                ts_s2 = ts_s[:-1] + "+00:00"
            else:
                ts_s2 = ts_s
            try:
                ev_dt = datetime.fromisoformat(ts_s2)
                if ev_dt.tzinfo is None:
                    ev_dt = ev_dt.replace(tzinfo=timezone.utc)
                else:
                    ev_dt = ev_dt.astimezone(timezone.utc)
            except Exception:
                return 0.0

            # Compute difference in hours (float)
            diff_minutes = (current_dt - ev_dt).total_seconds() / 60.0
            # x = number of sandbox time-units between current time and event
            x = diff_minutes / unit_minutes

            if x == 0:
                return 1.0  # treat same-unit event as full recency score
            if 0 < x < 1.0:  # less than one unit old
                return 1.0
            return float(1.0 / abs(x))
        except Exception:
            return 0.0
        
        

    def get_relevance(self, event: Dict[str, Any], query: Optional[List[str]] = None) -> float:
        """Compute semantic relevance between an event and query sentences.

        Efficiency improvements:
        - Model is loaded once and cached.
        - Embeddings are normalized and cached to avoid re-encoding.
        - If the event dict contains a precomputed embedding under key `_embedding`, it will be used.
        """

        try:
            if not query:
                return -1.0

            # Event embedding: prefer precomputed one on the event
            details = str(event.get("details", ""))
            ev_emb = event.get("_embedding")
            if ev_emb is None:
                # Try cache by details text
                ev_emb = self._embedding_cache.get(details)
                if ev_emb is None:
                    ev_emb = self._encode_texts([details])[0]
                    self._embedding_cache[details] = ev_emb
            else:
                ev_emb = np.asarray(ev_emb)
                # normalize if not already
                norm = np.linalg.norm(ev_emb)
                if norm > 0:
                    ev_emb = ev_emb / norm

            # query embeddings (matrix: n x d)
            bkey = tuple(map(str, query))
            B = self._query_cache.get(bkey)
            if B is None:
                B = self._encode_texts(list(query))
                self._query_cache[bkey] = B

            if B.size == 0:
                return 1.0

            # Cosine similarity for normalized vectors reduces to dot product
            sims = B @ ev_emb  # shape: (n,)
            return float(np.max(sims)) if sims.size else 1.0
        except Exception as e:
            print("Error in get_relevance:", e)
            return -1.0

    # ---- embedding helpers ----
    def _encode_texts(self, texts: List[str]):
        """Encode a list of texts as normalized numpy embeddings (float32)."""
        if not texts:
            return np.empty((0, 384), dtype=np.float32)  # model dim is 384 for MiniLM-L6-v2
        # Use global Tokenizer (singleton)
        tokenizer = Tokenizer()
        embs = tokenizer.encode(texts, normalize=True, numpy=True, show_progress_bar=False)
        # Ensure float32 for memory/speed
        if embs.dtype != np.float32:
            embs = embs.astype(np.float32, copy=False)
        return embs

    # -------- retrieval methods --------
    def retrieve_recent(self, k: int = 5) -> List[Dict[str, Any]]:
        """Retrieve the k most recent memory events (includes timestamp and meta)."""
        events, origins = self._iter_all_events_with_origin()
        if not events:
            return []
        idxs = list(range(len(events)))
        idxs.sort(key=lambda i: self.get_recency(events[i]), reverse=True)
        top = idxs[: max(0, int(k))]
        return [self._format_event(events[i]) for i in top]

    def retrieve_keysearch(self, keywords: List[str]) -> List[Dict[str, Any]]:
        """Keyword search over all memory events, returning timestamp + meta."""
        if not keywords:
            return []
        kws = [str(k).lower() for k in keywords if str(k).strip()]
        if not kws:
            return []

        results: List[Dict[str, Any]] = []
        seen_keys: set[tuple] = set()
        events, origins = self._iter_all_events_with_origin()
        for ev, origin in zip(events, origins):
            details = str(ev.get("details", ""))
            inv = ev.get("involved_agents", [])
            inv = inv if isinstance(inv, list) else []

            details_l = details.lower()
            inv_l = [str(x).lower() for x in inv]

            hit = any(kw in details_l for kw in kws) or any(
                any(kw in ia for kw in kws) for ia in inv_l
            )
            key = (ev.get("timestamp"), details)
            if hit and details and key not in seen_keys:
                results.append(self._format_event(ev))
                seen_keys.add(key)

        return results

    def retrieve_scorebased(self, k: int = 5, query: Optional[List[str]] = None, *, events_override: Optional[List[Dict[str, Any]]] = None, verbose: bool = False) -> List[Dict[str, Any]]:
        """Return top-k memory events ranked by score = r_c + i + r_e + h (with timestamps)."""

        start_time = perf_counter()

        if events_override is not None:
            events = events_override
            origins = [ev.get("__origin") for ev in events_override]
        else:
            events, origins = self._iter_all_events_with_origin()
        if not events:
            return []

        # Pre-encode all event details in batch (for those not cached), and attach to events
        details_list: List[str] = []
        need_encode_idx: List[int] = []
        #for idx, ev in enumerate(events):
        prep_iter = enumerate(events)
        prep_iter = tqdm.tqdm(prep_iter, desc="Preparing embeddings", total=len(events)) if verbose else prep_iter
        for idx, ev in prep_iter:
            if ev.get("_embedding") is None:
                det = str(ev.get("details", ""))
                # use cache if available
                if det in self._embedding_cache:
                    ev["_embedding"] = self._embedding_cache[det]
                else:
                    details_list.append(det)
                    need_encode_idx.append(idx)
        end_time = perf_counter()
        if verbose:
            print(f"time checkpoint: embedding preparation took {end_time - start_time:.3f}s")

        # Batch encode needed details
        start_time = perf_counter()
        if details_list:
            batch_embs = self._encode_texts(details_list)
            for j, idx in enumerate(need_encode_idx):
                emb = batch_embs[j]
                events[idx]["_embedding"] = emb
                # also cache by details string
                self._embedding_cache[str(events[idx].get("details", ""))] = emb
        end_time = perf_counter()
        if verbose:
            print(f"time checkpoint: embedding encoding took {end_time - start_time:.3f}s")


        # query embeddings once
        start_time = perf_counter()
        B = None
        if query:
            bkey = tuple(map(str, query))
            B = self._query_cache.get(bkey)
            if B is None:
                B = self._encode_texts(list(query))
                self._query_cache[bkey] = B
        end_time = perf_counter()
        if verbose:
            print(f"time checkpoint: query preparation took {end_time - start_time:.3f}s")

        scored: List[Tuple[float, int]] = []


        # Vectorize relevance if query is provided; else default 1.0
        start_time = perf_counter()
        if B is not None and B.size > 0:
            # Build event embedding matrix E (n x d)
            E = np.vstack([np.asarray(ev.get("_embedding")) for ev in events])
            # Cosine similarity for normalized vectors is dot product
            sims = E @ B.T  # shape: (n, m)
            re_all = np.max(sims, axis=1)
        else:
            re_all = np.ones(len(events), dtype=float)
        end_time = perf_counter()
        if verbose:
            print(f"time checkpoint: relevance computation took {end_time - start_time:.3f}s")


        start_time = perf_counter()
        # Build vectors for i, h, rc
        i_all = np.array([float(ev.get("importance", 0) or 0) for ev in events], dtype=float)
        h_all = np.array([abs(float(ev.get("happiness", 0) or 0)) for ev in events], dtype=float)
        rc_all = np.array([float(self.get_recency(ev)) for ev in events], dtype=float)

        # Rank-based normalization helper
        def rank_normalize(arr: np.ndarray) -> np.ndarray:
            n = arr.size
            if n <= 1:
                return np.ones(n, dtype=float)
            # Ordinal ranking (0 to n-1)
            # Use mergesort for stability
            ranks = np.argsort(np.argsort(arr, kind='mergesort'))
            return ranks.astype(float) / (n - 1)

        # Normalize each component to [0, 1] uniform distribution
        i_norm = rank_normalize(i_all)
        h_norm = rank_normalize(h_all)
        rc_norm = rank_normalize(rc_all)
        re_norm = rank_normalize(re_all)

        # Final Score Calculation: Sum of normalized ranks
        # Weights can be applied here if needed (currently all 1.0)
        scores = i_norm + h_norm + rc_norm + re_norm
        
        end_time = perf_counter()
        if verbose:
            print(f"time checkpoint: scoring computation took {end_time - start_time:.3f}s")


        start_time = perf_counter()
        # Collect scored indices (keep score for return payload)
        for idx, score in enumerate(scores.tolist()):
            details = str(events[idx].get("details", ""))
            if os.environ.get("MEMORY_DEBUG") == "1":
                print(f"debug: event details: {details[:60]}")
                print(f"debug: score={score:.4f} i_rank={i_norm[idx]:.3f} h_rank={h_norm[idx]:.3f} rc_rank={rc_norm[idx]:.3f} re_rank={re_norm[idx]:.3f}")
            if details:
                scored.append((float(score), idx))
        end_time = perf_counter()
        if verbose:
            print(f"time checkpoint: scoring collection took {end_time - start_time:.3f}s")

        start_time = perf_counter()
        # Use heap to get top-k without sorting entire list
        import heapq
        k_int = max(0, int(k))
        top_k = heapq.nlargest(k_int, scored, key=lambda x: x[0])
        top_details = [
            self._format_event(
                events[idx]
            )
            for score, idx in top_k
        ]
        end_time = perf_counter()
        if verbose:
            print(f"time checkpoint: top-k selection took {end_time - start_time:.3f}s")

        return top_details

    # -------- general retrieval combining keyword + score-based --------
    def retrieve_general(self, k: int, *, keywords: Optional[List[str]] = None, query: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """General retrieval combining keyword search with score-based ranking."""
        events, origins = self._iter_all_events_with_origin()
        if not events:
            return []

        k = max(1, int(k))
        half_k = max(1, k // 2)

        # No keywords → use score-based across all
        if not keywords:
            return self.retrieve_scorebased(k=k, query=query)

        # Build candidate events via keyword filter (reuse logic from retrieve_keysearch but return events)
        kws = [str(k).lower() for k in keywords if str(k).strip()]
        if not kws:
            return self.retrieve_scorebased(k=k, query=query)

        cand_events: List[Dict[str, Any]] = []
        seen_details = set()
        for ev, origin in zip(events, origins):
            details = str(ev.get("details", ""))
            inv = ev.get("involved_agents", [])
            inv = inv if isinstance(inv, list) else []
            details_l = details.lower()
            inv_l = [str(x).lower() for x in inv]
            hit = any(kw in details_l for kw in kws) or any(
                any(kw in ia for kw in kws) for ia in inv_l
            )
            if hit and details not in seen_details:
                ev_copy = dict(ev)
                ev_copy["__origin"] = origin
                cand_events.append(ev_copy)
                seen_details.add(details)

        n = len(cand_events)
        if n >= k:
            return self.retrieve_scorebased(k=k, query=query, events_override=cand_events)
        if n < half_k:
            return self.retrieve_scorebased(k=k, query=query)
        # half_k <= n < k: return keyword hits directly with timestamps
        return [self._format_event(ev) for ev in cand_events]
    
    # -------- storing memory --------
    def store_memory(self, event: Dict[str, Any]) -> Any:
        """Add a new event to short-term memory."""
        stm, ltm = self._get_stream_lists()
        stm.append(event)
        self._set_stream_lists(stm, ltm)
        # print(f"[MemorySystem] Stored new memory event at {event.get('timestamp')}: {event.get('details', '')[:60]}")
        return event