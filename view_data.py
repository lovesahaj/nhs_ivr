#!/usr/bin/env python3
"""
Utility script to view data saved in the IVR database.

Usage:
    python view_data.py              # Show all data
    python view_data.py stats        # Show statistics
    python view_data.py calls        # Show recent calls
    python view_data.py bookings     # Show upcoming bookings
    python view_data.py call <ID>    # Show specific call
"""

import sys
from datetime import datetime
from database import get_database


def print_header(title: str):
    """Print a formatted header."""
    print("\n" + "=" * 70)
    print(f"  {title}")
    print("=" * 70)


def show_stats():
    """Display database statistics."""
    db = get_database()
    stats = db.get_stats()

    print_header("DATABASE STATISTICS")
    print(f"Total Calls: {stats['total_calls']}")
    print(f"Emergency Routes: {stats['emergency_routes']}")
    print(f"Total Bookings: {stats['total_bookings']}")
    print(f"Upcoming Bookings: {stats['upcoming_bookings']}")

    print("\nTriage Breakdown:")
    for level, count in stats['triage_counts'].items():
        print(f"  {level.upper()}: {count}")


def show_recent_calls(limit: int = 10):
    """Display recent calls."""
    db = get_database()
    calls = db.get_recent_calls(limit=limit)

    print_header(f"RECENT CALLS (Last {len(calls)})")

    if not calls:
        print("No calls found.")
        return

    for call in calls:
        print(f"\n📞 Call ID: {call['call_id']}")
        print(f"   Patient: {call['caller_name'] or 'Unknown'}")
        print(f"   Contact: {call['callback_number']}")
        print(f"   Date: {call['created_at']}")
        print(f"   Triage: {call['triage_level'] or 'N/A'}")
        print(f"   Specialty: {call['suspected_specialty'] or 'N/A'}")
        print(f"   Symptoms: {call['symptoms'] or 'N/A'}")

        if call['emergency_routed']:
            print(f"   🚨 EMERGENCY ROUTED")
        elif call['booking_id']:
            print(f"   ✅ Booked: {call['booking_id']}")

        print(f"   Status: {call['status']}")


def show_call_details(call_id: str):
    """Display detailed information for a specific call."""
    db = get_database()
    call = db.get_call(call_id)

    if not call:
        print(f"❌ Call not found: {call_id}")
        return

    print_header(f"CALL DETAILS: {call_id}")

    print("\n📋 BASIC INFO")
    print(f"Patient: {call['caller_name'] or 'Unknown'}")
    print(f"Contact: {call['callback_number']}")
    print(f"Created: {call['created_at']}")
    print(f"Completed: {call['completed_at']}")
    print(f"Status: {call['status']}")

    print("\n🏥 DIAGNOSTIC")
    print(f"Triage Level: {call['triage_level']}")
    print(f"Specialty: {call['suspected_specialty']}")
    print(f"Emergency Flag: {call['emergency_flag']}")
    print(f"Emergency Routed: {call['emergency_routed']}")

    diag = call.get('diagnostic_data', {})
    if diag.get('red_flags'):
        print(f"Red Flags: {', '.join(diag['red_flags'])}")
    if diag.get('escalation_reason'):
        print(f"Escalation: {diag['escalation_reason']}")

    print("\n📝 MEDICAL HISTORY")
    print(f"Symptoms: {call['symptoms'] or 'N/A'}")

    med_hist = call.get('medical_history', {})
    if med_hist.get('allergies'):
        print(f"Allergies: {', '.join(med_hist['allergies'])}")
    if med_hist.get('medications'):
        print(f"Medications: {', '.join(med_hist['medications'])}")
    if med_hist.get('conditions'):
        print(f"Conditions: {', '.join(med_hist['conditions'])}")

    if call['booking_id']:
        print("\n✅ BOOKING")
        booking = db.get_booking(call['booking_id'])
        if booking:
            print(f"Booking ID: {booking['booking_id']}")
            print(f"Specialist: {booking['specialist_name']}")
            print(f"Time: {booking['appointment_time']}")
            print(f"Location: {booking['location']}")
            print(f"Status: {booking['status']}")

    if call['doctor_summary']:
        print("\n👨‍⚕️ DOCTOR SUMMARY")
        print(call['doctor_summary'])

    transcript = call.get('transcript', [])
    if transcript:
        print("\n💬 TRANSCRIPT")
        for msg in transcript:
            role = "Patient" if msg.get('role') == 'user' else "IVR"
            print(f"{role}: {msg.get('text', '')}")


def show_upcoming_bookings(limit: int = 10):
    """Display upcoming appointment bookings."""
    db = get_database()
    bookings = db.get_upcoming_bookings(limit=limit)

    print_header(f"UPCOMING BOOKINGS ({len(bookings)})")

    if not bookings:
        print("No upcoming bookings.")
        return

    for booking in bookings:
        appt_time = datetime.fromisoformat(booking['appointment_time'])
        print(f"\n📅 {appt_time.strftime('%Y-%m-%d %H:%M')}")
        print(f"   Booking: {booking['booking_id']}")
        print(f"   Patient: {booking['patient_name']}")
        print(f"   Contact: {booking['patient_contact']}")
        print(f"   Specialist: {booking['specialist_name']}")
        print(f"   Location: {booking['location']}")
        print(f"   Status: {booking['status']}")


def show_all_data():
    """Show all data summary."""
    show_stats()
    print()
    show_recent_calls(limit=5)
    print()
    show_upcoming_bookings(limit=5)


def main():
    """Main CLI entry point."""
    if len(sys.argv) < 2:
        show_all_data()
        return

    command = sys.argv[1].lower()

    if command == "stats":
        show_stats()
    elif command == "calls":
        limit = int(sys.argv[2]) if len(sys.argv) > 2 else 10
        show_recent_calls(limit=limit)
    elif command == "bookings":
        limit = int(sys.argv[2]) if len(sys.argv) > 2 else 10
        show_upcoming_bookings(limit=limit)
    elif command == "call":
        if len(sys.argv) < 3:
            print("Usage: python view_data.py call <call_id>")
            sys.exit(1)
        show_call_details(sys.argv[2])
    else:
        print(f"Unknown command: {command}")
        print("\nUsage:")
        print("  python view_data.py              # Show all data")
        print("  python view_data.py stats        # Show statistics")
        print("  python view_data.py calls [N]    # Show N recent calls")
        print("  python view_data.py bookings [N] # Show N upcoming bookings")
        print("  python view_data.py call <ID>    # Show specific call")
        sys.exit(1)


if __name__ == "__main__":
    main()
