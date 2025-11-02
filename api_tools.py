"""
API functions for specialist lookup, slot search, and booking.
Now persists data to SQLite database.
"""

from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from schemas import SlotOption, Specialist
from database import get_database


async def tool_get_specialists(
    suspected_specialty: str,
    urgency: str,
) -> List[Specialist]:
    """
    Get specialists from database based on specialty and urgency.
    """
    db = get_database()

    with db.get_connection() as conn:
        cursor = conn.cursor()

        # Query specialists by specialty
        cursor.execute("""
            SELECT specialist_id as id, name, location, notes
            FROM specialists
            WHERE specialty = ? AND active = 1
        """, (suspected_specialty,))

        specialists = [dict(row) for row in cursor.fetchall()]

        # Fallback to general medicine if no specialists found
        if not specialists:
            cursor.execute("""
                SELECT specialist_id as id, name, location, notes
                FROM specialists
                WHERE specialty = 'general_medicine' AND active = 1
            """)
            specialists = [dict(row) for row in cursor.fetchall()]

    return specialists


async def tool_search_slots(
    specialist_ids: List[str], window: Optional[int] = None, urgency: str = "routine"
) -> List[SlotOption]:
    """
    Mock API to search available appointment slots.
    In production, this would query the hospital's scheduling system.
    """
    # Generate mock slots based on urgency
    if urgency == "emergency":
        # Emergency slots available immediately
        hours_offset = 0
    elif urgency == "urgent":
        # Urgent slots within 24-48 hours
        hours_offset = 24
    else:
        # Routine slots within 7 days
        hours_offset = 168

    slots = []
    for idx, spec_id in enumerate(specialist_ids[:3]):  # Limit to 3 specialists
        start_time = datetime.now() + timedelta(hours=hours_offset + (idx * 2))
        end_time = start_time + timedelta(minutes=20)

        slots.append(
            {
                "slot_id": f"slot-{spec_id}-{start_time.strftime('%Y%m%d%H%M')}",
                "specialist_id": spec_id,
                "start_time": start_time.isoformat(),
                "end_time": end_time.isoformat(),
                "location": "Main Hospital - Clinic A"
                if idx == 0
                else f"Clinic {chr(66 + idx)}",
            }
        )

    return slots


async def tool_book(
    slot_id: str,
    patient_profile: Dict[str, Any],
    call_id: Optional[str] = None,
    specialist_id: Optional[str] = None,
    specialist_name: Optional[str] = None,
    appointment_time: Optional[str] = None,
    location: Optional[str] = None
) -> Dict[str, str]:
    """
    Book an appointment and save to database.

    Args:
        slot_id: Slot ID to book
        patient_profile: Dict with patient name and contact
        call_id: Associated call ID
        specialist_id: Specialist ID
        specialist_name: Specialist name
        appointment_time: ISO format datetime
        location: Appointment location

    Returns:
        Dict with booking_id
    """
    db = get_database()

    # Generate a booking ID
    booking_id = f"BK-{datetime.now().strftime('%Y%m%d%H%M%S')}"

    # Save to database
    db.save_booking(
        booking_id=booking_id,
        call_id=call_id or "unknown",
        patient_name=patient_profile.get("name", "Unknown"),
        patient_contact=patient_profile.get("contact", ""),
        specialist_id=specialist_id or "unknown",
        specialist_name=specialist_name or "Unknown",
        slot_id=slot_id,
        appointment_time=appointment_time or datetime.now().isoformat(),
        location=location or "Unknown"
    )

    print(f"💾 Booking saved to database: {booking_id}")

    return {"booking_id": booking_id}
