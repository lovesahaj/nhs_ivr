"""
Agent node implementations for the Hospital IVR System.
Each agent has a specific role in the workflow.
"""

from typing import Any, Dict
import os

from api_tools import tool_book, tool_get_specialists, tool_search_slots
from schemas import DiagnosticResult, MedicalHistory
from claude_client import ClaudeClient

# Initialize Claude client (will be used by agents that need LLM)
_claude_client = None

def get_claude_client() -> ClaudeClient:
    """Get or create Claude client singleton."""
    global _claude_client
    if _claude_client is None:
        _claude_client = ClaudeClient()
    return _claude_client

# ============================================================================
# Diagnostic Agent (Internal Only - Silent Triage)
# ============================================================================


async def node_diagnostic(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Silent triage assistant that analyzes symptoms and routes to specialty.

    This agent:
    - Analyzes caller's symptom transcript using Claude
    - Determines triage level (emergency/urgent/routine)
    - Identifies suspected specialty
    - Flags red flags and emergencies
    - Never communicates directly with caller

    Uses Claude API with structured JSON output for reliable triage.
    """
    # Get transcript from state
    transcript = state.get("transcript", [])

    # Check if we have API key, otherwise fall back to rule-based
    try:
        claude = get_claude_client()

        # Use Claude for intelligent triage
        print("🤖 Using Claude for diagnostic triage...")
        diagnostic = await claude.analyze_symptoms_for_triage(transcript)

    except ValueError as e:
        # Fallback to rule-based if no API key
        print(f"⚠️  {e}")
        print("   Falling back to rule-based triage...")

        symptoms_text = " ".join(
            [t.get("text", "") for t in transcript if t.get("role") == "user"]
        )

        # Simple rule-based triage as fallback
        emergency_keywords = [
            "chest pain",
            "can't breathe",
            "bleeding heavily",
            "stroke",
            "unconscious",
        ]
        urgent_keywords = [
            "severe pain",
            "high fever",
            "chest tightness",
            "difficulty breathing",
        ]

        emergency_flag = any(
            keyword in symptoms_text.lower() for keyword in emergency_keywords
        )
        is_urgent = any(keyword in symptoms_text.lower() for keyword in urgent_keywords)

        # Determine triage level
        if emergency_flag:
            triage_level = "emergency"
        elif is_urgent:
            triage_level = "urgent"
        else:
            triage_level = "routine"

        # Determine specialty based on symptoms
        if any(
            word in symptoms_text.lower() for word in ["chest", "heart", "palpitations"]
        ):
            specialty = "cardiology"
        elif any(
            word in symptoms_text.lower() for word in ["headache", "dizziness", "numbness"]
        ):
            specialty = "neurology"
        elif any(
            word in symptoms_text.lower() for word in ["joint", "back", "knee", "shoulder"]
        ):
            specialty = "orthopedics"
        else:
            specialty = "general_medicine"

        # Build diagnostic result
        diagnostic: DiagnosticResult = {
            "triage_level": triage_level,
            "suspected_specialty": specialty,
            "red_flags": ["Chest discomfort on exertion"]
            if "chest" in symptoms_text.lower()
            else [],
            "emergency_flag": emergency_flag,
            "escalation_reason": "Potential cardiac emergency"
            if emergency_flag and "chest" in symptoms_text.lower()
            else None,
            "data_confidence": 0.75,
            "summary_for_doctor": [f"Patient reports: {symptoms_text[:100]}..."]
            if symptoms_text
            else [],
        }

    state["diagnostic"] = diagnostic
    return state


# ============================================================================
# Medical History Agent
# ============================================================================


async def node_medical_history(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Collects concise medical history from the caller.

    Asks one question at a time and gathers:
    - Current symptoms in caller's words
    - Onset and duration
    - Allergies, medications, conditions
    - Relevant medical history

    In production, this would be an interactive LLM conversation.
    """
    # Mock history collection - In production, this would be gathered through
    # multi-turn conversation with the caller

    # For demo, we'll use mock data
    medical_history: MedicalHistory = {
        "symptoms_free_text": "Chest tightness when climbing stairs, started 2 days ago",
        "onset": "2 days ago",
        "duration": "Intermittent, occurs with exertion",
        "severe_symptoms": [],
        "allergies": ["Penicillin"],
        "medications": ["Atorvastatin 20mg daily"],
        "conditions": ["Hypertension"],
        "recent_procedures": [],
        "pregnancy": None,
        "safeguarding": None,
        "accessibility_needs": None,
        "preferred_contact": state.get("callback_number", ""),
        "summary_for_doctor": [
            "HTN managed with medication",
            "On statin therapy",
            "Known penicillin allergy",
        ],
    }

    state["medical_history"] = medical_history
    return state


# ============================================================================
# Emergency Agent
# ============================================================================


async def node_emergency(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Handles emergency routing.

    Instructs caller to:
    - Hang up and dial 999 if in immediate danger
    - Provides safety guidance
    - Does not delay with lengthy questions
    """
    # In production, this would trigger:
    # 1. Voice message: "If you might be in immediate danger, please hang up and dial 999 now."
    # 2. Offer to transfer to emergency services if available
    # 3. Log the emergency escalation

    print("\n🚨 EMERGENCY ROUTING TRIGGERED")
    print(
        "Voice message: 'If you might be in immediate danger, please hang up and dial 999 now.'"
    )
    print("Offering transfer to emergency services...\n")

    state["emergency_routed"] = True
    return state


# ============================================================================
# Emergency Check Gate
# ============================================================================


def emergency_gate(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Checks if emergency routing is needed based on diagnostic result.
    """
    diag = state.get("diagnostic")
    if diag and (diag.get("emergency_flag") or diag.get("triage_level") == "emergency"):
        state["emergency_routed"] = True
    else:
        state["emergency_routed"] = False
    return state


# ============================================================================
# Specialist Finder Agent
# ============================================================================


async def node_specialists(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Maps suspected specialty to hospital's specialist list via API.
    """
    diagnostic = state.get("diagnostic")
    if not diagnostic:
        return state

    specialty = diagnostic.get("suspected_specialty", "general_medicine")
    urgency = diagnostic.get("triage_level", "routine")

    specialists = await tool_get_specialists(specialty, urgency)
    state["specialists"] = specialists

    return state


# ============================================================================
# Slot Finder Agent
# ============================================================================


async def node_slots(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Fetches earliest suitable appointment slots via API.
    """
    specialists = state.get("specialists", [])
    if not specialists:
        return state

    diagnostic = state.get("diagnostic")
    urgency = diagnostic.get("triage_level", "routine") if diagnostic else "routine"

    specialist_ids = [s["id"] for s in specialists]
    slots = await tool_search_slots(specialist_ids, urgency=urgency)

    state["slot_options"] = slots

    return state


# ============================================================================
# Booking/Confirmation Agent
# ============================================================================


async def node_booking(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Confirms slot with caller and books via API.

    In production:
    - Reads back specialist name, date/time, location
    - Asks: "Would you like me to book this?"
    - On confirmation, creates booking
    - Provides booking reference
    """
    slots = state.get("slot_options", [])
    specialists = state.get("specialists", [])

    if not slots:
        print("⚠️  No slots available")
        return state

    # For demo, auto-select first slot
    selected_slot = slots[0]

    # Get specialist info
    specialist = next(
        (s for s in specialists if s["id"] == selected_slot["specialist_id"]),
        {"id": selected_slot["specialist_id"], "name": "Unknown"}
    )

    # Book the appointment with full details
    patient_profile = {
        "name": state.get("caller_name"),
        "contact": state.get("callback_number"),
    }

    booking_result = await tool_book(
        slot_id=selected_slot["slot_id"],
        patient_profile=patient_profile,
        call_id=state.get("call_id"),
        specialist_id=selected_slot["specialist_id"],
        specialist_name=specialist.get("name"),
        appointment_time=selected_slot["start_time"],
        location=selected_slot["location"]
    )

    # Create booking record in state
    state["booking"] = {
        "booking_id": booking_result["booking_id"],
        "specialist_id": selected_slot["specialist_id"],
        "slot_id": selected_slot["slot_id"],
        "start_time": selected_slot["start_time"],
        "location": selected_slot["location"],
        "patient_contact": state.get("callback_number", ""),
    }

    # In production, would offer SMS/email confirmation
    print(f"\n✅ Booking confirmed: {booking_result['booking_id']}")

    return state


# ============================================================================
# Doctor Summary Generator
# ============================================================================


async def node_doctor_summary(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Generates a concise clinician-facing intake summary using Claude.

    Includes:
    - Presenting complaint (caller's words)
    - Key context and onset
    - Red flags present/absent
    - Medications/allergies
    - Relevant PMH
    - Urgency level
    """
    diagnostic = state.get("diagnostic")
    med_history = state.get("medical_history")
    booking = state.get("booking")

    if not diagnostic or not med_history:
        return state

    # Try to use Claude for better summary generation
    try:
        claude = get_claude_client()
        print("🤖 Using Claude to generate doctor summary...")
        summary = await claude.generate_doctor_summary(diagnostic, med_history)

    except ValueError:
        # Fallback to template-based summary
        print("⚠️  Generating summary without Claude...")

        # Build summary
        summary_parts = []

        # Presenting complaint
        summary_parts.append(f"Presenting complaint: {med_history['symptoms_free_text']}")

        # Red flags
        if diagnostic.get("red_flags"):
            summary_parts.append(f"Red flags: {', '.join(diagnostic['red_flags'])}")
        else:
            summary_parts.append("Red flags: None identified")

        # Medical history
        if med_history.get("conditions"):
            summary_parts.append(f"PMH: {', '.join(med_history['conditions'])}")

        if med_history.get("medications"):
            summary_parts.append(f"Medications: {', '.join(med_history['medications'])}")

        if med_history.get("allergies"):
            summary_parts.append(f"Allergies: {', '.join(med_history['allergies'])}")

        # Urgency
        summary_parts.append(f"Urgency: {diagnostic['triage_level']}")
        summary_parts.append(
            f"Routed to: {diagnostic.get('suspected_specialty', 'general medicine')}"
        )

        summary = " | ".join(summary_parts)

    state["doctor_intake_summary"] = summary

    return state


# ============================================================================
# Discharge Summary Generator
# ============================================================================


async def node_discharge_summary(
    state: Dict[str, Any], doctor_report: str, test_results: str = ""
) -> Dict[str, Any]:
    """
    Creates a patient-friendly discharge summary after clinician visit.

    Rules:
    - Include ONLY clinician-documented diagnoses
    - Use plain language
    - No new diagnoses or speculation
    - Provide next steps and warning signs

    This would typically be called AFTER the doctor's appointment.
    """
    # In production, this would use an LLM to convert medical jargon
    # to patient-friendly language while preserving accuracy

    summary = f"""
DISCHARGE SUMMARY

Diagnosis: {doctor_report}

{f"Test Results: {test_results}" if test_results else ""}

Next Steps:
- Follow medication instructions as prescribed
- Schedule follow-up appointment as directed
- Contact clinic if symptoms worsen

Warning Signs - Seek immediate care if:
- Symptoms significantly worsen
- New severe symptoms develop
- Any concerns about your condition

Questions? Contact your care team at the number provided.
    """.strip()

    state["discharge_summary"] = summary
    return state
