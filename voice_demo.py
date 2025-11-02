"""
Voice-Enabled IVR Demo

Demonstrates the full conversational IVR workflow with:
- Voice input via Whisper
- Voice output via OpenAI TTS
- Complete appointment booking flow
"""

import asyncio
import os
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv

from voice_interface import VoiceInterface, ConversationalIVR
from workflow import build_ivr_graph, create_initial_state
from typing import Dict, Any


# Load environment variables
load_dotenv()


async def run_voice_ivr_call():
    """
    Run a complete voice-enabled IVR call.

    This demonstrates:
    1. Voice greeting and consent
    2. Symptom collection via voice
    3. Emergency detection
    4. Appointment booking
    5. Voice confirmation
    """
    print("=" * 70)
    print("  🏥 VOICE-ENABLED HOSPITAL IVR SYSTEM")
    print("=" * 70)
    print()

    # Check for API key
    if not os.getenv("OPENAI_API_KEY"):
        print("⚠️  OPENAI_API_KEY not found in environment")
        print("   Running in MOCK MODE for demonstration")
        print("   To enable real voice features:")
        print("   1. Copy .env.example to .env")
        print("   2. Add your OpenAI API key")
        print()

    # Initialize voice interface
    voice = VoiceInterface()
    ivr = ConversationalIVR(voice)

    try:
        # Step 1: Greet and get consent
        print("\n" + "=" * 70)
        print("  STEP 1: Greeting and Consent")
        print("=" * 70)

        consent_data = await ivr.greet_caller()

        if not consent_data.get("consent"):
            print("❌ Consent not obtained. Ending call.")
            return

        callback_number = consent_data.get("callback_number", "+44 7700 900123")
        print(f"✅ Consent obtained. Callback: {callback_number}")

        # Step 2: Collect symptoms
        print("\n" + "=" * 70)
        print("  STEP 2: Symptom Collection")
        print("=" * 70)

        symptoms = await ivr.collect_symptoms()
        print(f"📝 Symptoms: {symptoms}")

        # Step 3: Emergency check
        print("\n" + "=" * 70)
        print("  STEP 3: Emergency Screening")
        print("=" * 70)

        is_emergency = await ivr.emergency_check(symptoms)

        if is_emergency:
            print("🚨 EMERGENCY DETECTED - Routing to emergency services")
            return

        print("✅ No immediate emergency detected")

        # Step 4: Build transcript and run workflow
        print("\n" + "=" * 70)
        print("  STEP 4: Running Diagnostic Workflow")
        print("=" * 70)

        transcript = [
            {"role": "user", "text": symptoms},
            {"role": "assistant", "text": "I understand. Let me find the right care for you."}
        ]

        initial_state = create_initial_state(
            call_id=f"CALL-{datetime.now().strftime('%Y%m%d%H%M%S')}",
            callback_number=callback_number,
            caller_name="Voice Caller",
            transcript=transcript
        )

        # Run the LangGraph workflow
        app = build_ivr_graph()
        final_state = await app.ainvoke(initial_state)

        # Extract booking details
        diagnostic = final_state.get("diagnostic")
        booking = final_state.get("booking")
        specialists = final_state.get("specialists", [])

        print(f"\n📊 Triage Level: {diagnostic['triage_level'].upper()}")
        print(f"🏥 Specialty: {diagnostic.get('suspected_specialty')}")

        # Step 5: Offer appointment
        if booking and specialists:
            print("\n" + "=" * 70)
            print("  STEP 5: Appointment Booking")
            print("=" * 70)

            specialist = next(
                (s for s in specialists if s["id"] == booking["specialist_id"]),
                {"name": "the specialist"}
            )

            start_time = datetime.fromisoformat(booking["start_time"])
            date_time = start_time.strftime("%A, %B %d at %I:%M %p")

            accepted = await ivr.offer_appointment(
                specialist_name=specialist["name"],
                date_time=date_time,
                location=booking["location"]
            )

            if accepted:
                # Step 6: Confirm booking
                print("\n" + "=" * 70)
                print("  STEP 6: Booking Confirmation")
                print("=" * 70)

                details = (
                    f"Your appointment with {specialist['name']} is on "
                    f"{date_time} at {booking['location']}"
                )

                await ivr.confirm_booking(booking["booking_id"], details)

                print(f"\n✅ BOOKING CONFIRMED: {booking['booking_id']}")
                print(f"   Specialist: {specialist['name']}")
                print(f"   Time: {date_time}")
                print(f"   Location: {booking['location']}")
            else:
                print("\n❌ Appointment declined")
                await voice.speak(
                    "I understand. Let me find alternative options for you. "
                    "A member of our team will call you back shortly."
                )

        # Step 7: Collect medical history (optional)
        print("\n" + "=" * 70)
        print("  STEP 7: Additional Medical History (Optional)")
        print("=" * 70)

        med_history_questions = [
            "Do you have any allergies we should know about?",
            "Are you currently taking any medications?",
            "Do you have any existing medical conditions?"
        ]

        history_responses = {}
        for question in med_history_questions[:2]:  # Ask first 2 for demo
            response = await ivr.ask_follow_up_question(question)
            history_responses[question] = response
            print(f"Q: {question}")
            print(f"A: {response}")

        # Print final summary
        print("\n" + "=" * 70)
        print("  CALL SUMMARY")
        print("=" * 70)
        print(f"Call ID: {final_state['call_id']}")
        print(f"Symptoms: {symptoms}")
        print(f"Triage: {diagnostic['triage_level']}")
        print(f"Specialty: {diagnostic.get('suspected_specialty')}")
        if booking:
            print(f"Booking: {booking['booking_id']}")
        print()

        # Thank the caller
        await voice.speak(
            "Thank you for calling. Take care and we'll see you at your appointment. Goodbye."
        )

        print("\n✅ Call completed successfully")

    finally:
        # Cleanup
        voice.cleanup()


async def run_mock_demo():
    """
    Run a mock demo showing what the voice interaction would look like.

    This runs without requiring microphone or API keys.
    """
    print("=" * 70)
    print("  🏥 MOCK VOICE IVR DEMO")
    print("=" * 70)
    print()
    print("This demo simulates a voice conversation without requiring")
    print("a microphone or OpenAI API key.")
    print()

    # Simulated conversation
    conversation = [
        ("IVR", "You've reached the hospital appointment line. I'll use your information to arrange care. Is that okay?"),
        ("Patient", "Yes, that's fine."),
        ("IVR", "What's a good callback number for you?"),
        ("Patient", "It's 07700 900123"),
        ("IVR", "Can you describe what's concerning you today?"),
        ("Patient", "I have chest tightness when I climb stairs. It started about 2 days ago."),
        ("IVR", "I understand. Let me find the right care for you."),
        ("IVR", "I found an appointment with Dr. Sarah Smith on Sunday, November 03 at 2:00 PM at Main Hospital - Cardiology Wing. Would you like me to book this?"),
        ("Patient", "Yes, please book it."),
        ("IVR", "Your appointment is confirmed. Your appointment with Dr. Sarah Smith is on Sunday, November 03 at 2:00 PM at Main Hospital - Cardiology Wing. Your reference number is BK-20251101120000. You'll receive a text confirmation shortly."),
        ("IVR", "Do you have any allergies we should know about?"),
        ("Patient", "Yes, I'm allergic to penicillin."),
        ("IVR", "Are you currently taking any medications?"),
        ("Patient", "I take atorvastatin for cholesterol."),
        ("IVR", "Thank you for calling. Take care and we'll see you at your appointment. Goodbye."),
    ]

    for speaker, message in conversation:
        if speaker == "IVR":
            print(f"\n🤖 IVR: {message}")
            await asyncio.sleep(1)  # Simulate thinking/speaking time
        else:
            print(f"👤 Patient: {message}")
            await asyncio.sleep(0.5)

    print("\n" + "=" * 70)
    print("  ✅ MOCK DEMO COMPLETED")
    print("=" * 70)
    print()
    print("To run with real voice:")
    print("1. Set OPENAI_API_KEY in .env file")
    print("2. Run: uv run python voice_demo.py --live")
    print()


async def main():
    """Main entry point."""
    import sys

    if "--live" in sys.argv:
        print("\n🎤 Running LIVE voice demo")
        print("This will use your microphone and OpenAI APIs\n")
        await run_voice_ivr_call()
    else:
        print("\n📺 Running MOCK demo")
        print("Use --live flag for real voice interaction\n")
        await run_mock_demo()


if __name__ == "__main__":
    asyncio.run(main())
