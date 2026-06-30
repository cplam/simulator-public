"""AgentActivityMixin – activity lifecycle, navigation, and tick handling."""
from __future__ import annotations

import queue
import time as _time
from typing import Any, List
from queue import Queue

from ..AgentTools import AgentTools

from ..Utils import TimeUtils
from ..SimulationLogger import get_logger, ConversationLogger

from ._constants import (
    BUSY_TIMEOUT_SECONDS,
    MODEL
)


class AgentTickingMixin:
    '''Handles per-time ticking and idle-ticking behavior'''
    # ------------------------------------------------------------------
    # Event Buffer methods
    # ------------------------------------------------------------------
    def queue_event(self, event_data: dict) -> None:
        """Add an event to the buffer for processing in handle_continuous_job."""
        if not hasattr(self, 'event_buffer'):
            self.event_buffer = Queue()
        self.event_buffer.put(event_data)

    def clear_conversation_events(self) -> None:
        """Remove all events related to a conversation from the buffer."""
        if not hasattr(self, 'event_buffer'):
            self.event_buffer = Queue()
            return

        with self._lock:
            # Drain the queue completely (thread-safe because under lock)
            temp = []
            while not self.event_buffer.empty():
                event = self.event_buffer.get_nowait()
                temp.append(event)

            # Rebuild: put back only the events we want to keep
            self.event_buffer.queue.clear()
            for e in temp:
                if not e.get('conversation_id'):   # keep only events WITHOUT conversation_id
                    self.event_buffer.put(e)

    def _sort_event_buffer(self) -> None:
        """Reserved for future implementation of priority sorting if needed. Currently, events are processed in FIFO order."""
        pass

    def _dequeue_event(self) -> dict[Any]:
        """ FIFO dequeue an event for processing. Returns empty dict if buffer is empty."""
        return self.event_buffer.get() if hasattr(self, 'event_buffer') and not self.event_buffer.empty() else {}

    # ------------------------------------------------------------------
    # Tick handlers
    # ------------------------------------------------------------------
    def _count_time_passed(self, start_time_str: str) -> float:
        if not start_time_str:
            return 0.0
        t0 = TimeUtils.strptime(start_time_str)
        t1 = TimeUtils.strptime(self.sandbox.get_datetime())
        if t0 and t1:
            return (t1 - t0).total_seconds() / 60.0
        return 0.0

    def handle_job(self) -> None:
        """Called every 30 min – decides next action when idle or handles waiting timeout."""
        with self._lock:
            if self.is_having_conversation():
                print(f"[{self.name}] is having a conversation at {self.sandbox.get_datetime()}")
                return
            if self.is_waiting():
                if self.is_having_conversation():
                    return  # skip waiting checks if currently in a conversation
                start_time = self.activity_state.get('start_time')
                elapsed = self._count_time_passed(start_time)
                print(
                    f"[{self.name}] Has been waiting {elapsed:.1f} min for {', '.join(self.activity_state.get('involved_agents', []))}. Re-evaluating."
                )
                attributes = self.get_profile(get_memory=False)
                attributes['time_passed'] = elapsed
                attributes['agents'] = self.get_activity_state().get('involved_agents', [])
                attributes['person_arrived'] = ", ".join([
                    a for a in self.get_agents_in_same_venue()
                    if a in self.activity_state.get('involved_agents', [])
                ])
                attributes['person_waiting_for'] = ", ".join([
                    a for a in self.activity_state.get('involved_agents', [])
                    if a not in self.get_agents_in_same_venue()
                ])
                attributes['current_activity'] = self.activity_state.get('activity_name')
                # Allow the agent to ask others why they are late
                # print("Invoke conversation at handle_job for waiting state")
                self.invoke(
                    type(self).prompts['handle_waiting'].safe_substitute(**attributes),
                    store_to_memory=False,
                    allow_chatting=True
                )
                return
            if self.is_doing_activity():
                # invoke agents regular within the same venue
                agents_nearby = self.get_agents_in_same_venue()
                if not agents_nearby:
                    return
                newly_seen = []
                for a in agents_nearby:
                    other = self.sandbox.agent_manager.get_agent_by_name(a)
                    if other and self._is_newly_seen(other):
                        newly_seen.append(other)
                if not newly_seen:
                    return
                
                print(f"[{self.name}] Newly seen agents in the same venue: {', '.join(a.name for a in newly_seen)}")
                self._mark_agents_seen(newly_seen)
                self.decide_on_visual_event(newly_seen)
                return
            
    def handle_continuous_job(self) -> None:
        """Called every simulation minute – processes messages, activity progress, movement."""
        # print(f"{self.name} Ticking")
        if self._busy:
            # Timeout protection: force-reset _busy if stuck too long (real-time)
            # print(f"[{self.name}] Currently busy, skipping tick.")
            busy_since = getattr(self, '_busy_since', None)
            if busy_since is not None and _time.monotonic() - busy_since > BUSY_TIMEOUT_SECONDS:
                get_logger().warning(
                    f"[{self.name}] Force-resetting stuck _busy flag "
                    f"(stuck for {_time.monotonic() - busy_since:.1f}s)"
                )
                self._busy = False
            else:
                return
        self._busy = True
        self._busy_since = _time.monotonic()
        try:
            # ──────────────────────────────────────────────────────────
            # Bug #4 FIX: ALWAYS run timeout/range checks first,
            # regardless of buffer state. This prevents zombie convs
            # from surviving because message processing returns early.
            # ──────────────────────────────────────────────────────────
            # self._tick_conversation_timeout()

            # ──────────────────────────────────────────────────────────
            # SECTION 1: Movement step
            # ──────────────────────────────────────────────────────────
            # print(f"[{self.name}]|Tick Movement|", end="")
            self._tick_movement()

            # ──────────────────────────────────────────────────────────
            # SECTION 2: Process pending messages (priority-sorted)
            # ──────────────────────────────────────────────────────────
            if not self.event_buffer.empty():
                # print(f"[{self.name}]|Tick Messages|", end="")
                # Bug #2 FIX: Sort buffer by priority before processing
                self._process_next_event()
                return   # process one message per tick to avoid blocking

            # ──────────────────────────────────────────────────────────
            # SECTION 3: Activity progress / completion
            # ──────────────────────────────────────────────────────────
            if self.activity_state.get('active') and not self.activity_state.get('paused'):
                if self._pending_relationships:
                    for other in self._pending_relationships:
                        self.update_relationship_for(other, source="conversation ended")
                    self._pending_relationships = []
                self._tick_activity_progress()

            # ──────────────────────────────────────────────────────────
            # SECTION 4: Select a new action if idle (after handling messages and activity)
            # ──────────────────────────────────────────────────────────
            if self.is_idle():
                attributes = self.get_profile(get_memory=False)
                get_logger().info(
                    f"[{attributes['time']}] [{self.name}] Deciding next action."
                )
                attributes['extra_context'] = ""
                if self.get_movement_state().get('paused'):
                    attributes['extra_context'] = "You are previously moving towards " + f"[{self.current_venue.get('area','unknown')}: " + f"{self.current_venue.get('facility','unknown')}] for {self.get_movement_state().get('objective','unknown')} before interrupted by a conversation."
                self.invoke(
                    type(self).prompts['handle_job'].safe_substitute(**attributes),
                    store_to_memory=False,
                    allow_chatting=False
                )

            # ──────────────────────────────────────────────────────────
            # SECTION 5: Handle waiting state
            # ──────────────────────────────────────────────────────────
            if self.is_waiting():
                self._tick_waiting_state()
                return

        finally:
            # print(f"[{self.name}]@Tick End@", end="")
            self._busy = False

    # ------------------------------------------------------------------
    # Event handlers
    # ------------------------------------------------------------------

    def _process_next_event(self) -> None:
        """Pop and dispatch one event from event_buffer."""

        self._sort_event_buffer()
        event_data = self._dequeue_event()

        # Parameters required for invokation
        event: str = ""
        involved_agents: List[str] = []

        if not event_data: return
        elif event_data.get('conversation_id'):
            # Process conversation-type event
            if self.is_having_conversation():
                self._process_conversation_event(event_data)
            return
        else:
            # Submit the event details to LLM for decision-making
            # print("Invoke conversation at _process_next_event for non-conversation event")
            self.invoke(event, involved_agents=involved_agents, store_to_memory=False)

    def _process_conversation_event(self, message: dict) -> None:
        # Discard message if not currently in the conversation (could be stale)
        if not self.is_having_conversation():
            return
        
        # print(f"[{self.name}] Processing conversation event: {message}")
        conversation_id: int = message.get('conversation_id')
        sender: str = message['sender']
        recipients: List[str] = message['recipients']
        content: str = message['content']
        timestamp: str = message['timestamp']
        turn: int = message.get('turn', 0)

        # Append recipients and sender other than self to newly seen
        self._mark_agents_seen([sender] + [r for r in recipients if r != self.name])

        # Do the LLM HISTORY PROMPTING invokation
        attributes = self.get_profile(get_memory=False)

        manager = self.sandbox.agent_manager
        conv = manager._conversations_by_id.get(conversation_id, {})
        event = ""

        # Save the conversation message to memory
        other_recipients: List[str] = [r for r in recipients if r != self.name] if recipients else []
        other_recipient_signature = ", ".join(r for r in other_recipients) if other_recipients else None
        attributes['event'] = f"{sender} said to you{' and ' + other_recipient_signature if other_recipient_signature else ''}: \"{content}\""
        self.create_memory_from_event(attributes['event'], involved_agents=[sender] + other_recipients)
        
        attributes['relationship_with_sender'] = f"Relationship with {sender}: " + self.get_relationship_description(sender)

        if self.is_doing_activity():
            attributes['extra_context'] = f" [You are currently doing: {self.activity_state.get('activity_name')}]"
        else:
            attributes['extra_context'] = ""

        # Update conversation turn
        self.conversation_state['turn'] = turn

        

        system = type(self).prompts['system'].safe_substitute(**attributes)
        user = type(self).prompts['reply_others'].safe_substitute(**attributes)
        # print("Allow chatting is enabled in _process_conversation_event, adding conversation tools")
        tools = AgentTools.memory_tools + AgentTools.cot_tools + AgentTools.conversation_tools
        force_toolcall_message = "Call speak_to_others or end_conversation"

        history = manager.get_conversation_history_for_agent(conversation_id, self.name)

        response = MODEL.history_prompting(user=event, system=system, history=history, caller=self.tools, tools=tools, force_toolcall_message=force_toolcall_message)
        if response is None:
            get_logger().warning(
                f"[{self.name}] No response from LLM for conversation event. Forcing leave_conversation."
            )
            self.leave_conversation(reason="Conversation response failed")

    

    # ------------------------------------------------------------------
    # Activity tick helpers
    # ------------------------------------------------------------------
    def _tick_activity_progress(self) -> None:
        """Advance activity timer and complete if elapsed >= duration."""
        start_time = self.activity_state.get('start_time')
        duration = self.activity_state.get('duration', 0)
        if not (start_time and duration > 0):
            return
        t0 = TimeUtils.strptime(start_time)
        t1 = TimeUtils.strptime(self.sandbox.get_datetime())
        if t0 and t1:
            elapsed = (t1 - t0).total_seconds() / 60.0
            if elapsed >= duration:
                self._complete_activity()
                self.activity_state = {
                    'active': False, 'activity_name': None, 'duration': 0, 'start_time': None
                }

    def _tick_waiting_state(self) -> None:
        """Check if required activity partners have arrived."""
        if not self.activity_state.get('involved_agents'):
            self.activity_state['waiting'] = False
            return
        arrived = self.get_agents_in_same_venue()
        if all(a in arrived for a in self.activity_state.get('involved_agents', [])):
            print(f"[{self.name}] All involved agents have arrived. Starting activity.")
            self.activity_state['waiting'] = False
            self._start_activity()
        else:
            self._busy = False