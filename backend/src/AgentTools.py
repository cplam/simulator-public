from typing import List, Optional
# from rpds import List  # Not used, commented out to avoid import error
import math
from .SimulationLogger import get_logger

MEMORY_RETRIEVAL_K = 6

class AgentTools:
    memory_tools = [
        {
            "type": "function",
            "function": {
                "name": "retrieve",
                "description": "Get relevant memories about yourself. (Information listed in the prompt will not be included in the retrieved memories.)",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "array",
                            "items": {
                                "type": "string"
                            },
                            "description": "Query to retrieve relevant memories using a list of keywords or a short phrase",
                        }
                    },
                    "required": ["query"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "get_relationship_status",
                "description": "Get the current relationship status with other agents",
                "parameters": {
                    "type": "object",
                    "properties": {
                    },
                    "required": [],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "plan_todo_list",
                "description": "Add/Remove item from your to-do list. Use this to mark down dates and time of future events, or a reminder that can be done at any time. It should be flexible to allow for adjustments based on daily circumstances. Run this before doing activity",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "updated_todo_list": {
                            "type": "string",
                            "description": "The updated to-do list",
                        },
                    },
                    "required": ["updated_todo_list"],
                },
            },
        }
    ]

    cot_tools = [
        {
            "type": "function",
            "function": {
                "name": "organize_thoughts_chain_of_thoughts",
                "description": "You can use this tool to route the task into smaller sub-tasks and organize your thoughts. This acts as a chain-of-thoughts tools to extract useful information from the prompt and plan your next steps.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "thoughts": {
                            "type": "string",
                            "description": "Your new prompt after organizing your thoughts. State the sub-tasks and the key constraints of the task you have in mind. Also includes the tool name that might be useful",
                        },
                        "extracted_information": {
                            "type": "string",
                            "description": "Extract the useful information in the prompt. Consider emphasizing relevant information from personality, identity, relationships and todo list. here"
                        }
                    },
                    "required": ["thoughts", "extracted_information"],
                },
            },
        }
    ]

    action_tools = [
        {
            "type": "function",
            "function": {
                "name": "do_activity",
                "description": "Start an activity in the current venue. If plans needs to be changed, update the to-do list first before doing activity.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "activity_name": {
                            "type": "string",
                            "description": "Name of the activity to do",
                        },
                        "duration": {
                            "type": "integer",
                            "description": "Duration of the activity in minutes",
                        },
                        "person_required": {
                            "type": "array",
                            "items": {
                                "type": "string"
                            },
                            "description": "Name of the person necessary to start the activity, for example, you will require a name of a friend to play table tennis with, or a name of who you have dated to have a meal together.",
                        }
                    },
                    "required": ["activity_name", "duration"],
                },
            },
        }
    ]

    conversation_tools = [
        {
            "type": "function",
            "function": {
                "name": "speak_to_others",
                "description": "Speak to another person nearby to start or continue a conversation.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "others": {
                            "type": "array",
                            "items": {
                                "type": "string"
                            },
                            "description": "Name of the person/all person to speak to.",
                        },
                        "message": {
                            "type": "string",
                            "description": "What you want to say with 1 to few spoken sentences",
                        },
                    },
                    "required": ["others", "message"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "leave_conversation",
                "description": "Leave a conversation. If no conversation_id is given, leaves the conversation you are currently responding in.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "reason": {
                            "type": "string",
                            "description": "A brief reason why you are leaving this conversation (1 sentence).",
                        }
                    },
                    "required": [],
                },
            }
        }
    ]

    navigation_tools = [
        {
            "type": "function",
            "function": {
                "name": "get_map_info",
                "description": "Returns important area information across the city",
                "parameters": {
                    "type": "object",
                    "properties": {
                    }
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "move_to_area",
                "description": "Move to a specific area in the city such that you can conduct an activity smoothly. If plans needs to be changed, update the to-do list first before moving to a new area.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "area_name": {
                            "type": "string",
                            "description": "The name of the area you want to move to",
                        },
                        "facility_name": {
                            "type": "string",
                            "description": "The name of the facility/furniture you will use within the area.",
                        },
                        "objective": {
                            "type": "string",
                            "description": "The objective or purpose of going to the area/facility",
                        },
                    },
                    "required": ["area_name", "facility_name"],
                }
            }
        }
    ]

    scoring_tools = [
        {
            "type": "function",
            "function": {
                "name": "score_event",
                "description": "Give an icon that best represents this event. Also determine how important and emotionally negative/positive a specific event is to you. This will help you prioritize what to remember and forget, and how to adjust your future plans accordingly.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "icon": {
                            "type": "string",
                            "description": "An emoji that best represents this event. For emample, use 💬 during a chat event",
                        },
                        "importance": {
                            "type": "integer",
                            "description": "How important the event is to you on a scale from 0 (no impact on forgetting) to 10 (highly crucial to remember for making correct decisions)",
                        },
                        "happiness": {
                            "type": "integer",
                            "description": "Your emotional reaction to the event on a scale from 0 (very negative) to 10 (very positive).",
                        }
                    },
                    "required": ["icon", "importance", "happiness"],
                }
            }
        }
    ]

    def __init__(self, agent):
        self.agent = agent

    # ---------- Memory Tools ----------
    def retrieve(self, query: list[str]) -> str:
        return self.agent.retrieve(query=query, k=MEMORY_RETRIEVAL_K)

    def get_relationship_status(self) -> str:
        return self.agent.get_relationship_status()

    def plan_todo_list(self, updated_todo_list: str) -> None:
        return self.agent.update_todo_list(updated_todo_list)

    def organize_thoughts_chain_of_thoughts(self, thoughts: str, extracted_information: str) -> dict:
        prompt = {
            "thoughts": thoughts,
            "extracted_information": extracted_information,
        }
        print(f"[{self.agent.name}] Organized thoughts: \nThoughts: {prompt['thoughts']}\nExtracted Information: {prompt['extracted_information']}")
        return prompt

    # ---------- Action Tools ----------
    def speak_to_others(self, others: List[str], message: str) -> None:
        if not others:
            return "Don't call speak_to_others if you don't have anyone to speak to, or don't want to speak to anyone."
        try: self.agent.speak_to_others(others, message)
        except ValueError as e:
            # Catch [Recipient does not exist error] to LLM
            error_message = str(e)
            get_logger().warning(
                f"[{self.agent.name}] [SPEAK_TO_OTHERS_BLOCKED] {error_message}"
            )
            print(f"[{self.agent.name}] [SPEAK_TO_OTHERS] " + error_message)
            return error_message

    def leave_conversation(self, reason: Optional[str] = None) -> None:
        try: self.agent.leave_conversation(reason)
        except ValueError as e:
            # If accessing null attribute, catch it
            print(f"[{self.agent.name}] [LEAVE_CONVERSATION] " + str(e))
            return "You are not in any conversation. Just start moving or start an activity."

    def do_activity(self, activity_name: str, duration: int, person_required: list = []) -> str | None:
        if person_required:
            if self.agent.name in person_required:
                person_required.remove(self.agent.name)
            if self.agent.is_having_conversation():
                agent_list = []
                for p in person_required:
                    agent = self.agent.sandbox.agent_manager.get_agent_by_name(p)
                    if not agent:
                        print(f"[{self.agent.name}] Required person {p} not found for activity {activity_name}")
                        return f"{p} is not a person name recognized. Call this function again using concrete person name. Available people are: {', '.join(self.agent.sandbox.agent_manager.get_all_agent_names())}"
                    else:
                        agent_list.append(agent)
                for agent in agent_list:
                    agent.do_activity(activity_name, duration, person_required)
                self.agent.do_activity(activity_name, duration, person_required)
                return f"Started {activity_name} for {duration} minutes with {', '.join(person_required)}. You may continue chatting with your conversation partner while doing the activity, or you can end the conversation to focus on the activity."
            else:
                print(f"[{self.agent.name}] [Waiting] Wants to do {activity_name} with {person_required}")
                active_partners: list[str] = []
                conversation_id = self.agent.conversation_state.get("conversation_id")
                if self.agent.conversation_state.get('active') and conversation_id is not None:
                    try:
                        active_partners = list(
                            self.agent.sandbox.agent_manager.get_conversation_participants_by_id(conversation_id)
                        )
                    except Exception:
                        active_partners = []
                known_people = set(getattr(self.agent, "relationships", {}).keys()) | set(active_partners)
                unknown_people = []
                for person in person_required:
                    if not self.agent.sandbox.agent_manager.get_agent_by_name(person):
                        print(f"[{self.agent.name}] Required person {person} not found for activity {activity_name}")
                        return f"{person} is not a person name recognized. Call this function again using concrete person name. Available people are: {', '.join(self.agent.sandbox.agent_manager.get_all_agent_names())}"
                    if person not in known_people:
                        unknown_people.append(person)
                if unknown_people:
                    return (
                        f"Cannot wait for {', '.join(unknown_people)} yet because they are not "
                        f"in {self.agent.name}'s relationship list or active conversation."
                    )

        self.agent.do_activity(activity_name, duration, person_required)

    # ---------- Navigation Tools ----------
    def get_map_info(self):
        areas = self.agent.sandbox.map.get_areas()
        return areas

    def move_to_area(self, area_name: str, facility_name: str, objective: str = "no objective") -> None | str:
        try:
            target_position = self.agent.move_to_area(area_name, facility_name, objective)
            # If currently in a conversation, also move the conversation partner to the same area
            if self.agent.conversation_state.get('active'):
                conversation_id = self.agent.conversation_state.get('conversation_id')
                participants = self.agent.sandbox.agent_manager.get_conversation_participants_by_id(conversation_id)
                if participants:
                    for participant in participants:
                        other = self.agent.sandbox.agent_manager.get_agent_by_name(participant)
                        other.move_to_area(area_name, facility_name, objective, target_position)
                return f"Started moving to {facility_name} in {area_name} with {participants} for {objective}. You are currently in a conversation, you might continue to response to the conversation or end the conversation to stop moving with your partner."
        except Exception as e:
            print(f"[{self.agent.name}] [MOVE_TO_AREA] "+str(e))
            return str(e)
        # print(f"{self.agent.name} moved to area: {area_name}")
        
    def score_event(self, icon: str, importance: int, happiness: int) -> None:
        happiness = (happiness - 5) * 2 # Normalize from (0-10) to (-10-10)
        happiness = max(-10, min(10, happiness)) # Clamp to [-10, 10]
        self.agent.update_action_icon(icon)
        self.agent.score_event(importance, happiness)

    # ---------- Logging ----------
    def store_log(self, log):
        self.agent.store_log(log)
