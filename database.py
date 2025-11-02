"""
SQLite database module for Hospital IVR System.

Stores:
- Call records (transcripts, diagnostics, outcomes)
- Appointment bookings
- Patient interactions
"""

import sqlite3
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
from contextlib import contextmanager


class IVRDatabase:
    """SQLite database for IVR system data persistence."""

    def __init__(self, db_path: str = "ivr_data.db"):
        """
        Initialize database connection.

        Args:
            db_path: Path to SQLite database file
        """
        self.db_path = Path(db_path)
        self.init_database()

    @contextmanager
    def get_connection(self):
        """Context manager for database connections."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row  # Enable column access by name
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init_database(self):
        """Create database tables if they don't exist."""
        with self.get_connection() as conn:
            cursor = conn.cursor()

            # Calls table - stores each IVR call
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS calls (
                    call_id TEXT PRIMARY KEY,
                    caller_name TEXT,
                    callback_number TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

                    -- Diagnostic info (JSON)
                    triage_level TEXT,
                    suspected_specialty TEXT,
                    emergency_flag BOOLEAN,
                    emergency_routed BOOLEAN,
                    diagnostic_data TEXT,  -- Full JSON

                    -- Medical history (JSON)
                    symptoms TEXT,
                    medical_history TEXT,  -- Full JSON

                    -- Outcome
                    booking_id TEXT,
                    doctor_summary TEXT,

                    -- Full transcript
                    transcript TEXT,  -- JSON array

                    -- Metadata
                    completed_at TIMESTAMP,
                    status TEXT DEFAULT 'in_progress'
                )
            """)

            # Bookings table - stores appointments
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS bookings (
                    booking_id TEXT PRIMARY KEY,
                    call_id TEXT,

                    -- Patient info
                    patient_name TEXT,
                    patient_contact TEXT,

                    -- Appointment details
                    specialist_id TEXT,
                    specialist_name TEXT,
                    slot_id TEXT,
                    appointment_time TIMESTAMP,
                    location TEXT,

                    -- Status
                    status TEXT DEFAULT 'confirmed',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

                    FOREIGN KEY (call_id) REFERENCES calls(call_id)
                )
            """)

            # Specialists table - cache of available specialists
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS specialists (
                    specialist_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    specialty TEXT NOT NULL,
                    location TEXT,
                    notes TEXT,
                    active BOOLEAN DEFAULT 1,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Create indexes for common queries
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_calls_created
                ON calls(created_at)
            """)
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_calls_triage
                ON calls(triage_level)
            """)
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_bookings_appointment
                ON bookings(appointment_time)
            """)

            conn.commit()

    def save_call(self, state: Dict[str, Any]) -> str:
        """
        Save or update a call record.

        Args:
            state: Call state dictionary from workflow

        Returns:
            call_id
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()

            call_id = state.get("call_id")
            diagnostic = state.get("diagnostic") or {}
            med_history = state.get("medical_history") or {}
            booking = state.get("booking") or {}

            # Determine status
            if state.get("emergency_routed"):
                status = "emergency_routed"
            elif booking:
                status = "completed_booked"
            else:
                status = "completed_no_booking"

            cursor.execute("""
                INSERT OR REPLACE INTO calls (
                    call_id, caller_name, callback_number,
                    triage_level, suspected_specialty,
                    emergency_flag, emergency_routed,
                    diagnostic_data, symptoms, medical_history,
                    booking_id, doctor_summary, transcript,
                    completed_at, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                call_id,
                state.get("caller_name"),
                state.get("callback_number"),
                diagnostic.get("triage_level"),
                diagnostic.get("suspected_specialty"),
                diagnostic.get("emergency_flag", False),
                state.get("emergency_routed", False),
                json.dumps(diagnostic),
                med_history.get("symptoms_free_text"),
                json.dumps(med_history),
                booking.get("booking_id"),
                state.get("doctor_intake_summary"),
                json.dumps(state.get("transcript", [])),
                datetime.now().isoformat(),
                status
            ))

            return call_id

    def save_booking(
        self,
        booking_id: str,
        call_id: str,
        patient_name: str,
        patient_contact: str,
        specialist_id: str,
        specialist_name: str,
        slot_id: str,
        appointment_time: str,
        location: str
    ) -> str:
        """
        Save a booking record.

        Args:
            booking_id: Unique booking ID
            call_id: Associated call ID
            patient_name: Patient name
            patient_contact: Patient contact number
            specialist_id: Specialist ID
            specialist_name: Specialist name
            slot_id: Appointment slot ID
            appointment_time: ISO format datetime
            location: Appointment location

        Returns:
            booking_id
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()

            cursor.execute("""
                INSERT OR REPLACE INTO bookings (
                    booking_id, call_id,
                    patient_name, patient_contact,
                    specialist_id, specialist_name,
                    slot_id, appointment_time, location
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                booking_id, call_id,
                patient_name, patient_contact,
                specialist_id, specialist_name,
                slot_id, appointment_time, location
            ))

            return booking_id

    def get_call(self, call_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve a call record.

        Args:
            call_id: Call ID to retrieve

        Returns:
            Call record as dict, or None if not found
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM calls WHERE call_id = ?", (call_id,))
            row = cursor.fetchone()

            if not row:
                return None

            # Convert Row to dict and parse JSON fields
            call = dict(row)
            call["diagnostic_data"] = json.loads(call["diagnostic_data"]) if call["diagnostic_data"] else {}
            call["medical_history"] = json.loads(call["medical_history"]) if call["medical_history"] else {}
            call["transcript"] = json.loads(call["transcript"]) if call["transcript"] else []

            return call

    def get_booking(self, booking_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve a booking record.

        Args:
            booking_id: Booking ID to retrieve

        Returns:
            Booking record as dict, or None if not found
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM bookings WHERE booking_id = ?", (booking_id,))
            row = cursor.fetchone()

            return dict(row) if row else None

    def get_recent_calls(self, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Get recent calls.

        Args:
            limit: Maximum number of calls to return

        Returns:
            List of call records
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM calls
                ORDER BY created_at DESC
                LIMIT ?
            """, (limit,))

            calls = []
            for row in cursor.fetchall():
                call = dict(row)
                call["diagnostic_data"] = json.loads(call["diagnostic_data"]) if call["diagnostic_data"] else {}
                call["medical_history"] = json.loads(call["medical_history"]) if call["medical_history"] else {}
                calls.append(call)

            return calls

    def get_upcoming_bookings(self, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Get upcoming appointment bookings.

        Args:
            limit: Maximum number of bookings to return

        Returns:
            List of booking records
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM bookings
                WHERE appointment_time > datetime('now')
                AND status = 'confirmed'
                ORDER BY appointment_time ASC
                LIMIT ?
            """, (limit,))

            return [dict(row) for row in cursor.fetchall()]

    def get_stats(self) -> Dict[str, Any]:
        """
        Get database statistics.

        Returns:
            Dict with counts and metrics
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()

            # Total calls
            cursor.execute("SELECT COUNT(*) FROM calls")
            total_calls = cursor.fetchone()[0]

            # Calls by triage level
            cursor.execute("""
                SELECT triage_level, COUNT(*)
                FROM calls
                WHERE triage_level IS NOT NULL
                GROUP BY triage_level
            """)
            triage_counts = dict(cursor.fetchall())

            # Emergency routes
            cursor.execute("SELECT COUNT(*) FROM calls WHERE emergency_routed = 1")
            emergency_routes = cursor.fetchone()[0]

            # Total bookings
            cursor.execute("SELECT COUNT(*) FROM bookings")
            total_bookings = cursor.fetchone()[0]

            # Upcoming bookings
            cursor.execute("""
                SELECT COUNT(*) FROM bookings
                WHERE appointment_time > datetime('now')
                AND status = 'confirmed'
            """)
            upcoming_bookings = cursor.fetchone()[0]

            return {
                "total_calls": total_calls,
                "triage_counts": triage_counts,
                "emergency_routes": emergency_routes,
                "total_bookings": total_bookings,
                "upcoming_bookings": upcoming_bookings
            }

    def seed_specialists(self):
        """Seed the database with initial specialist data."""
        specialists = [
            ("card-001", "Dr. Sarah Smith", "cardiology", "Main Hospital - Cardiology Wing", "Senior cardiologist"),
            ("card-002", "Dr. James Wilson", "cardiology", "West Clinic", "Interventional cardiology"),
            ("neuro-001", "Dr. Emily Chen", "neurology", "Main Hospital - Neurology Dept", None),
            ("ortho-001", "Dr. Michael Brown", "orthopedics", "Sports Medicine Center", "Joint specialist"),
            ("gp-001", "Dr. Lisa Taylor", "general_medicine", "Primary Care Clinic", None),
            ("peds-001", "Dr. Anna Martinez", "pediatrics", "Children's Hospital", "General pediatrics"),
        ]

        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.executemany("""
                INSERT OR IGNORE INTO specialists
                (specialist_id, name, specialty, location, notes)
                VALUES (?, ?, ?, ?, ?)
            """, specialists)


# Global database instance
_db_instance = None


def get_database() -> IVRDatabase:
    """Get or create the global database instance."""
    global _db_instance
    if _db_instance is None:
        _db_instance = IVRDatabase()
        # Seed specialists on first run
        _db_instance.seed_specialists()
    return _db_instance
