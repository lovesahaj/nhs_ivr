"""
Type definitions for the Hospital IVR System.
Defines all structured data schemas passed between nodes.
"""

from typing import Any, Dict, List, Literal, Optional, TypedDict

TriageLevel = Literal["emergency", "urgent", "routine"]


class DiagnosticResult(TypedDict):
    """Result from the diagnostic triage agent."""

    triage_level: TriageLevel
    suspected_specialty: Optional[str]
    red_flags: List[str]
    emergency_flag: bool
    escalation_reason: Optional[str]
    data_confidence: float
    summary_for_doctor: List[str]


class MedicalHistory(TypedDict):
    """Medical history collected from the caller."""

    symptoms_free_text: str
    onset: Optional[str]
    duration: Optional[str]
    severe_symptoms: List[str]
    allergies: List[str]
    medications: List[str]
    conditions: List[str]
    recent_procedures: List[str]
    pregnancy: Optional[str]
    safeguarding: Optional[str]
    accessibility_needs: Optional[str]
    preferred_contact: Optional[str]
    summary_for_doctor: List[str]


class Specialist(TypedDict):
    """Specialist information from the hospital system."""

    id: str
    name: str
    location: str
    notes: Optional[str]


class SlotOption(TypedDict):
    """Available appointment slot."""

    slot_id: str
    specialist_id: str
    start_time: str
    end_time: str
    location: str


class Booking(TypedDict):
    """Confirmed booking details."""

    booking_id: str
    specialist_id: str
    slot_id: str
    start_time: str
    location: str
    patient_contact: str


class SessionState(TypedDict):
    """Complete session state for the IVR call."""

    call_id: str
    caller_name: Optional[str]
    callback_number: Optional[str]
    consent_obtained: bool
    transcript: List[Dict[str, Any]]
    diagnostic: Optional[DiagnosticResult]
    medical_history: Optional[MedicalHistory]
    specialists: List[Specialist]
    slot_options: List[SlotOption]
    booking: Optional[Booking]
    doctor_intake_summary: Optional[str]
    discharge_summary: Optional[str]
    emergency_routed: bool
