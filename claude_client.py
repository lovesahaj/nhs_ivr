"""
Claude API client helper for the Hospital IVR System.

Provides structured interaction with Claude's API for:
- Diagnostic triage
- Medical history analysis
- Doctor summary generation
- Conversational responses
"""

import json
import os
import asyncio
from typing import Any, Dict, List, Optional

from anthropic import AsyncAnthropic
from anthropic import APIError, InternalServerError, RateLimitError


class ClaudeClient:
    """
    Wrapper for Claude API with specialized methods for IVR tasks.
    """

    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize Claude client.

        Args:
            api_key: Anthropic API key (defaults to ANTHROPIC_API_KEY env var)
        """
        self.api_key = api_key or os.getenv("ANTHROPIC_API_KEY")
        if not self.api_key:
            raise ValueError(
                "ANTHROPIC_API_KEY not found. Set it in .env or pass as parameter."
            )

        self.client = AsyncAnthropic(api_key=self.api_key)
        self.model = "claude-sonnet-4-5-20250929"  # Use the correct model name
        self.max_retries = 3
        self.retry_delay = 2  # seconds

    async def _call_with_retry(self, func, *args, **kwargs):
        """Call Claude API with exponential backoff retry."""
        for attempt in range(self.max_retries):
            try:
                return await func(*args, **kwargs)
            except (InternalServerError, RateLimitError) as e:
                if attempt == self.max_retries - 1:
                    print(f"❌ Claude API failed after {self.max_retries} attempts: {e}")
                    raise

                wait_time = self.retry_delay * (2 ** attempt)
                print(f"⚠️  Claude API error (attempt {attempt + 1}/{self.max_retries}): {e}")
                print(f"   Retrying in {wait_time}s...")
                await asyncio.sleep(wait_time)
            except APIError as e:
                print(f"❌ Claude API error: {e}")
                raise

    async def analyze_symptoms_for_triage(
        self, transcript: List[Dict[str, str]]
    ) -> Dict[str, Any]:
        """
        Analyze patient symptoms and perform triage.

        Args:
            transcript: List of conversation messages

        Returns:
            DiagnosticResult dict with triage level, specialty, flags, etc.
        """
        # Extract patient statements
        symptoms_text = " ".join(
            [msg["text"] for msg in transcript if msg.get("role") == "user"]
        )

        prompt = f"""You are a medical triage AI assistant. Analyze the following patient symptoms and provide a structured triage assessment.

Patient symptoms: {symptoms_text}

Provide your response as valid JSON with this structure:
{{
    "triage_level": "emergency|urgent|routine",
    "suspected_specialty": "cardiology|neurology|orthopedics|general_medicine|pediatrics",
    "red_flags": ["list", "of", "concerning", "symptoms"],
    "emergency_flag": true|false,
    "escalation_reason": "reason if emergency, else null",
    "data_confidence": 0.0-1.0,
    "summary_for_doctor": ["key", "clinical", "points"]
}}

Guidelines:
- EMERGENCY: Chest pain, difficulty breathing, severe bleeding, stroke symptoms
- URGENT: Severe pain, high fever, persistent symptoms
- ROUTINE: Mild symptoms, preventive care
- Be conservative with emergency routing - patient safety first
- Provide clinical reasoning in summary_for_doctor

Respond ONLY with valid JSON, no other text."""

        response = await self._call_with_retry(
            self.client.messages.create,
            model=self.model,
            max_tokens=1024,
            messages=[{"role": "user", "content": prompt}]
        )

        # Parse JSON response
        result_text = response.content[0].text
        try:
            # Try to extract JSON if there's extra text
            if "{" in result_text:
                json_start = result_text.index("{")
                json_end = result_text.rindex("}") + 1
                result_text = result_text[json_start:json_end]

            diagnostic = json.loads(result_text)
            return diagnostic
        except json.JSONDecodeError as e:
            print(f"⚠️  Failed to parse Claude response as JSON: {e}")
            print(f"Raw response: {result_text}")
            # Return safe fallback
            return {
                "triage_level": "routine",
                "suspected_specialty": "general_medicine",
                "red_flags": [],
                "emergency_flag": False,
                "escalation_reason": None,
                "data_confidence": 0.5,
                "summary_for_doctor": [f"Patient reports: {symptoms_text}"],
            }

    async def generate_doctor_summary(
        self, diagnostic: Dict[str, Any], medical_history: Dict[str, Any]
    ) -> str:
        """
        Generate a concise clinician-facing intake summary.

        Args:
            diagnostic: Diagnostic triage result
            medical_history: Patient medical history

        Returns:
            Formatted summary string
        """
        prompt = f"""Generate a concise clinical intake summary for a doctor.

DIAGNOSTIC INFORMATION:
{json.dumps(diagnostic, indent=2)}

MEDICAL HISTORY:
{json.dumps(medical_history, indent=2)}

Create a brief, clinician-friendly summary that includes:
1. Presenting complaint (patient's own words)
2. Red flags (present or absent)
3. Relevant PMH, medications, allergies
4. Triage level and suspected specialty

Format as a single paragraph with pipe-separated sections (e.g., "Presenting complaint: ... | Red flags: ... | PMH: ...")
Keep it concise and clinical."""

        response = await self._call_with_retry(
            self.client.messages.create,
            model=self.model,
            max_tokens=512,
            messages=[{"role": "user", "content": prompt}]
        )

        return response.content[0].text.strip()

    async def generate_conversational_response(
        self, context: str, user_input: str, response_type: str = "general"
    ) -> str:
        """
        Generate natural conversational response for IVR.

        Args:
            context: Conversation context
            user_input: Latest user input
            response_type: Type of response (greeting, question, confirmation, etc.)

        Returns:
            Natural language response
        """
        prompts = {
            "greeting": "Generate a warm, professional greeting for a hospital IVR system. Keep it brief (1-2 sentences).",
            "question": f"Generate a clear, empathetic follow-up question based on: {user_input}. Keep it conversational and brief.",
            "confirmation": f"Generate a confirmation message for: {user_input}. Be reassuring and clear.",
            "general": f"Respond naturally and professionally to: {user_input}",
        }

        prompt = prompts.get(response_type, prompts["general"])

        if context:
            prompt = f"Context: {context}\n\n{prompt}"

        response = await self._call_with_retry(
            self.client.messages.create,
            model=self.model,
            max_tokens=256,
            messages=[{"role": "user", "content": prompt}]
        )

        return response.content[0].text.strip()

    async def extract_medical_info(
        self, conversation: List[Dict[str, str]], info_type: str = "allergies"
    ) -> List[str]:
        """
        Extract specific medical information from conversation.

        Args:
            conversation: Conversation transcript
            info_type: Type of info (allergies, medications, conditions)

        Returns:
            List of extracted items
        """
        transcript_text = "\n".join(
            [f"{msg['role']}: {msg['text']}" for msg in conversation]
        )

        prompt = f"""Extract {info_type} mentioned in this conversation:

{transcript_text}

Provide response as a JSON array of strings. If none mentioned, return empty array [].
Example: ["Penicillin", "Latex"]

Respond ONLY with the JSON array, no other text."""

        response = await self._call_with_retry(
            self.client.messages.create,
            model=self.model,
            max_tokens=256,
            messages=[{"role": "user", "content": prompt}]
        )

        result_text = response.content[0].text.strip()
        try:
            # Extract JSON array
            if "[" in result_text:
                json_start = result_text.index("[")
                json_end = result_text.rindex("]") + 1
                result_text = result_text[json_start:json_end]

            items = json.loads(result_text)
            return items if isinstance(items, list) else []
        except json.JSONDecodeError:
            print(f"⚠️  Failed to parse {info_type} extraction")
            return []
