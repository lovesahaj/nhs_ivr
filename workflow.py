"""
LangGraph workflow definition for the Hospital IVR System.

Workflow:
Entry → Diagnostic → Med History → Emergency Check → [Emergency | Specialists] → Slots → Booking → Doctor Summary → Save → End
"""

from typing import Any, Dict

from langgraph.graph import END, StateGraph

from agents import (
    emergency_gate,
    node_booking,
    node_diagnostic,
    node_doctor_summary,
    node_emergency,
    node_medical_history,
    node_slots,
    node_specialists,
)
from database import get_database


async def node_save_call(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Save the complete call record to database.
    This runs at the end of every workflow.
    """
    db = get_database()
    call_id = db.save_call(state)
    print(f"💾 Call record saved to database: {call_id}")
    return state


def route_after_emergency(state: Dict[str, Any]) -> str:
    """
    Conditional edge to route to emergency or continue to specialists.
    """
    return "emergency" if state.get("emergency_routed") else "specialists"


def build_ivr_graph() -> StateGraph:
    """
    Builds and compiles the complete IVR workflow graph.

    Returns:
        Compiled LangGraph application
    """
    # Initialize graph
    graph = StateGraph(dict)

    # Add all nodes
    graph.add_node("diagnostic", node_diagnostic)
    graph.add_node("medical_history", node_medical_history)
    graph.add_node("emergency_check", lambda s: emergency_gate(s))
    graph.add_node("emergency", node_emergency)
    graph.add_node("specialists", node_specialists)
    graph.add_node("slots", node_slots)
    graph.add_node("booking", node_booking)
    graph.add_node("doctor_summary", node_doctor_summary)
    graph.add_node("save_call", node_save_call)

    # Define workflow edges
    # Entry point: diagnostic triage
    graph.set_entry_point("diagnostic")

    # Sequential flow: diagnostic → medical_history → emergency_check
    graph.add_edge("diagnostic", "medical_history")
    graph.add_edge("medical_history", "emergency_check")

    # Conditional branch: emergency or normal flow
    graph.add_conditional_edges(
        "emergency_check",
        route_after_emergency,
        {"emergency": "emergency", "specialists": "specialists"},
    )

    # Emergency path: save and end
    graph.add_edge("emergency", "save_call")

    # Normal flow: specialists → slots → booking → doctor_summary → save → END
    graph.add_edge("specialists", "slots")
    graph.add_edge("slots", "booking")
    graph.add_edge("booking", "doctor_summary")
    graph.add_edge("doctor_summary", "save_call")

    # Both paths end after saving
    graph.add_edge("save_call", END)

    # Compile the graph
    app = graph.compile()

    return app


def create_initial_state(
    call_id: str, callback_number: str, caller_name: str = None, transcript: list = None
) -> Dict[str, Any]:
    """
    Creates initial state for a new IVR call.

    Args:
        call_id: Unique identifier for this call
        callback_number: Caller's phone number
        caller_name: Caller's name (optional)
        transcript: Initial transcript entries (optional)

    Returns:
        Initial state dictionary
    """
    return {
        "call_id": call_id,
        "caller_name": caller_name,
        "callback_number": callback_number,
        "consent_obtained": True,  # Assume consent obtained in greeting
        "transcript": transcript or [],
        "diagnostic": None,
        "medical_history": None,
        "specialists": [],
        "slot_options": [],
        "booking": None,
        "doctor_intake_summary": None,
        "discharge_summary": None,
        "emergency_routed": False,
    }
