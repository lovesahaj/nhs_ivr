"""
Hospital IVR System - Main Entry Point

Demonstrates the complete workflow:
1. Greeting and consent
2. Diagnostic triage (silent)
3. Medical history collection
4. Emergency screening
5. Specialist matching
6. Appointment booking
7. Doctor summary generation
"""

import asyncio
from datetime import datetime
from typing import Any, Dict

from workflow import build_ivr_graph, create_initial_state


def print_section(title: str):
    """Print a formatted section header."""
    print("\n" + "=" * 70)
    print(f"  {title}")
    print("=" * 70)


def print_state_summary(state: Dict[str, Any]):
    """Print a summary of the current state."""
    print_section("CALL SUMMARY")
    print(f"Call ID: {state.get('call_id')}")
    print(f"Caller: {state.get('caller_name', 'Unknown')}")
    print(f"Contact: {state.get('callback_number')}")
    print(f"Emergency Routed: {state.get('emergency_routed')}")

    if state.get("diagnostic"):
        print_section("DIAGNOSTIC TRIAGE (Internal)")
        diag = state["diagnostic"]
        print(f"Triage Level: {diag['triage_level'].upper()}")
        print(f"Suspected Specialty: {diag.get('suspected_specialty', 'N/A')}")
        print(f"Emergency Flag: {diag['emergency_flag']}")
        if diag.get("red_flags"):
            print(f"Red Flags: {', '.join(diag['red_flags'])}")
        print(f"Confidence: {diag['data_confidence']:.0%}")

    if state.get("medical_history"):
        print_section("MEDICAL HISTORY")
        hist = state["medical_history"]
        print(f"Symptoms: {hist['symptoms_free_text']}")
        print(f"Onset: {hist.get('onset', 'N/A')}")
        print(f"Duration: {hist.get('duration', 'N/A')}")
        if hist.get("allergies"):
            print(f"Allergies: {', '.join(hist['allergies'])}")
        if hist.get("medications"):
            print(f"Medications: {', '.join(hist['medications'])}")
        if hist.get("conditions"):
            print(f"Conditions: {', '.join(hist['conditions'])}")

    if state.get("specialists"):
        print_section("MATCHED SPECIALISTS")
        for spec in state["specialists"]:
            print(f"• {spec['name']} ({spec['id']}) - {spec['location']}")

    if state.get("slot_options"):
        print_section("AVAILABLE SLOTS")
        for slot in state["slot_options"][:3]:  # Show first 3
            start = datetime.fromisoformat(slot["start_time"])
            print(f"• {start.strftime('%Y-%m-%d %H:%M')} - {slot['location']}")

    if state.get("booking"):
        print_section("BOOKING CONFIRMATION")
        booking = state["booking"]
        print(f"Booking ID: {booking['booking_id']}")
        start = datetime.fromisoformat(booking["start_time"])
        print(f"Appointment: {start.strftime('%A, %B %d, %Y at %I:%M %p')}")
        print(f"Location: {booking['location']}")
        print(f"Contact: {booking['patient_contact']}")

    if state.get("doctor_intake_summary"):
        print_section("DOCTOR INTAKE SUMMARY")
        print(state["doctor_intake_summary"])


async def run_example_call(scenario: str = "routine"):
    """
    Run an example IVR call scenario.

    Args:
        scenario: Type of scenario to run ("routine", "urgent", or "emergency")
    """
    # Build the graph
    app = build_ivr_graph()

    # Define scenarios
    scenarios = {
        "routine": {
            "transcript": [
                {"role": "user", "text": "I have knee pain when I walk"},
                {
                    "role": "assistant",
                    "text": "I can help arrange care. When did this start?",
                },
                {"role": "user", "text": "About a week ago"},
            ],
            "caller_name": "John Smith",
        },
        "urgent": {
            "transcript": [
                {"role": "user", "text": "I have chest tightness when climbing stairs"},
                {
                    "role": "assistant",
                    "text": "I understand. I'll help arrange urgent care.",
                },
                {"role": "user", "text": "It started about 2 days ago"},
            ],
            "caller_name": "Sarah Johnson",
        },
        "emergency": {
            "transcript": [
                {
                    "role": "user",
                    "text": "I have severe chest pain and can't breathe properly",
                },
                {
                    "role": "assistant",
                    "text": "I'm routing you to emergency services immediately.",
                },
            ],
            "caller_name": "Robert Williams",
        },
    }

    scenario_data = scenarios.get(scenario, scenarios["routine"])

    print_section(f"STARTING IVR CALL - {scenario.upper()} SCENARIO")

    # Create initial state
    initial_state = create_initial_state(
        call_id=f"CALL-{datetime.now().strftime('%Y%m%d%H%M%S')}",
        callback_number="+44 7700 900123",
        caller_name=scenario_data["caller_name"],
        transcript=scenario_data["transcript"],
    )

    print(f"\nCaller: {initial_state['caller_name']}")
    print(f"Contact: {initial_state['callback_number']}")
    print("\nTranscript:")
    for msg in initial_state["transcript"]:
        role = "Patient" if msg["role"] == "user" else "IVR"
        print(f"  {role}: {msg['text']}")

    # Run the workflow
    print_section("PROCESSING WORKFLOW")
    print("Running diagnostic triage...")
    final_state = await app.ainvoke(initial_state)

    # Print results
    print_state_summary(final_state)

    # Print voice interaction examples
    if not final_state.get("emergency_routed"):
        print_section("EXAMPLE IVR VOICE INTERACTION")
        print("IVR: 'You've reached the hospital appointment line. I'll use your")
        print("     information to arrange care. Is that okay?'")
        print("Patient: 'Yes'")
        print()
        print("IVR: 'Can you describe what's concerning you today?'")
        print(f"Patient: '{scenario_data['transcript'][0]['text']}'")
        print()
        if final_state.get("booking"):
            booking = final_state["booking"]
            start = datetime.fromisoformat(booking["start_time"])
            spec_name = next(
                (
                    s["name"]
                    for s in final_state["specialists"]
                    if s["id"] == booking["specialist_id"]
                ),
                "the specialist",
            )
            print(f"IVR: 'I found an appointment with {spec_name} on")
            print(
                f"     {start.strftime('%A, %B %d at %I:%M %p')} at {booking['location']}."
            )
            print("     Would you like me to book this?'")
            print("Patient: 'Yes, please'")
            print()
            print(f"IVR: 'Your appointment is confirmed. Your reference number is")
            print(
                f"     {booking['booking_id']}. You'll receive a text confirmation shortly.'"
            )

    print("\n" + "=" * 70)
    print("  WORKFLOW COMPLETE")
    print("=" * 70 + "\n")

    return final_state


async def main():
    """Main entry point."""
    print("\n🏥 Hospital IVR System - Demonstration\n")

    # Run different scenarios
    print("Running 3 different scenarios...\n")

    # Scenario 1: Routine care
    await run_example_call("routine")

    print("\n" + "▼" * 70)
    print("  Moving to next scenario...")
    print("▼" * 70 + "\n")

    # Scenario 2: Urgent care
    await run_example_call("urgent")

    print("\n" + "▼" * 70)
    print("  Moving to final scenario...")
    print("▼" * 70 + "\n")

    # Scenario 3: Emergency
    await run_example_call("emergency")

    print("\n✅ All scenarios completed!\n")


if __name__ == "__main__":
    asyncio.run(main())
