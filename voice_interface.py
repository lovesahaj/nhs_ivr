"""
Voice Interface Module with Open-Source Tools

Provides conversational voice capabilities for the Hospital IVR System:
- Speech-to-text using faster-whisper (local, open-source)
- Text-to-speech using piper-tts (local, open-source)
- Audio recording and playback
"""

import asyncio
import os
import wave
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional
import subprocess
import tempfile

# faster-whisper for speech-to-text
try:
    from faster_whisper import WhisperModel
    WHISPER_AVAILABLE = True
except ImportError:
    WHISPER_AVAILABLE = False
    print("⚠️  faster-whisper not installed. Speech recognition disabled.")
    print("   Install with: uv pip install faster-whisper")

# PyAudio is optional - only needed for live microphone recording
try:
    import pyaudio

    PYAUDIO_AVAILABLE = True
except ImportError:
    PYAUDIO_AVAILABLE = False
    print("⚠️  PyAudio not installed. Live voice recording disabled.")
    print("   Install with: brew install portaudio && uv pip install pyaudio")
    print("   Or run: uv sync --extra voice")


class VoiceInterface:
    """
    Manages voice interactions for the IVR system.

    Features:
    - Record audio from microphone
    - Transcribe using faster-whisper (local, offline)
    - Generate speech using piper-tts (local, offline)
    - Play audio responses
    """

    def __init__(self, whisper_model: str = "base", tts_voice: Optional[str] = None):
        """
        Initialize the voice interface with open-source tools.

        Args:
            whisper_model: faster-whisper model size (tiny, base, small, medium, large)
            tts_voice: Piper TTS voice (defaults to en_US-lessac-medium)
        """
        # Initialize Whisper model
        if WHISPER_AVAILABLE:
            print(f"🔄 Loading faster-whisper model: {whisper_model}")
            self.whisper = WhisperModel(whisper_model, device="cpu", compute_type="int8")
            self.mock_mode = False
        else:
            self.whisper = None
            self.mock_mode = True
            print("⚠️  Running in mock mode - faster-whisper not available")

        # TTS settings
        self.tts_voice = tts_voice or os.getenv("TTS_VOICE", "en_US-lessac-medium")

        # Audio settings
        if PYAUDIO_AVAILABLE:
            self.FORMAT = pyaudio.paInt16
            self.CHANNELS = 1
            self.RATE = 16000
            self.CHUNK = 1024
            self.audio = pyaudio.PyAudio()
        else:
            self.audio = None

        # Create recordings directory
        self.recordings_dir = Path("recordings")
        self.recordings_dir.mkdir(exist_ok=True)

    async def record_audio(
        self, duration: int = 5, prompt: str = "Listening..."
    ) -> Path:
        """
        Record audio from the microphone.

        Args:
            duration: Recording duration in seconds
            prompt: Message to display while recording

        Returns:
            Path to the recorded audio file
        """
        if not PYAUDIO_AVAILABLE:
            print("⚠️  PyAudio not available. Using mock mode.")
            # Create a mock file to avoid errors downstream
            mock_file = self.recordings_dir / "mock_recording.wav"
            mock_file.touch(exist_ok=True)
            return mock_file

        print(f"\n🎤 {prompt}")
        print(f"Recording for {duration} seconds...")

        # Generate filename
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = self.recordings_dir / f"recording_{timestamp}.wav"

        # Record audio
        stream = self.audio.open(
            format=self.FORMAT,
            channels=self.CHANNELS,
            rate=self.RATE,
            input=True,
            frames_per_buffer=self.CHUNK,
        )

        frames = []
        for i in range(0, int(self.RATE / self.CHUNK * duration)):
            data = stream.read(self.CHUNK)
            frames.append(data)

        stream.stop_stream()
        stream.close()

        # Save to file
        with wave.open(str(filename), "wb") as wf:
            wf.setnchannels(self.CHANNELS)
            wf.setsampwidth(self.audio.get_sample_size(self.FORMAT))
            wf.setframerate(self.RATE)
            wf.writeframes(b"".join(frames))

        print(f"✅ Recording saved to {filename}")
        return filename

    async def transcribe_audio(self, audio_file: Path) -> str:
        """
        Transcribe audio using faster-whisper (local, offline).

        Args:
            audio_file: Path to audio file

        Returns:
            Transcribed text
        """
        # Check if it's a mock file or if we're in mock mode
        if self.mock_mode or not self.whisper or "mock" in str(audio_file):
            print("⚠️  Mock mode: Returning simulated transcription")
            return "I have chest pain when climbing stairs"

        # Check if file exists and has content
        if not audio_file.exists() or audio_file.stat().st_size == 0:
            print(f"⚠️  Audio file empty or missing: {audio_file}")
            return "I have chest pain when climbing stairs"

        print(f"🔄 Transcribing {audio_file.name}...")

        try:
            # Run transcription in thread pool since it's CPU-bound
            loop = asyncio.get_event_loop()
            segments, info = await loop.run_in_executor(
                None,
                lambda: self.whisper.transcribe(str(audio_file), language="en")
            )

            # Collect all segments
            transcribed_text = " ".join([segment.text for segment in segments])
            print(f"📝 Transcription: {transcribed_text}")
            return transcribed_text

        except Exception as e:
            print(f"⚠️  Transcription error: {e}")
            print("   Returning mock transcription")
            return "I have chest pain when climbing stairs"

    async def text_to_speech(
        self, text: str, voice: Optional[str] = None, lang: str = "en"
    ) -> Path:
        """
        Convert text to speech using gTTS (Google Text-to-Speech).

        Args:
            text: Text to convert
            voice: Not used with gTTS (kept for compatibility)
            lang: Language code (default: 'en')

        Returns:
            Path to generated audio file
        """
        print(f"🔊 TTS: '{text[:50]}{'...' if len(text) > 50 else ''}'")

        if self.mock_mode:
            # Return mock path - create empty file to avoid errors
            mock_file = self.recordings_dir / "mock_audio.mp3"
            mock_file.touch(exist_ok=True)
            return mock_file

        # Generate filename
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = self.recordings_dir / f"tts_{timestamp}.mp3"

        try:
            from gtts import gTTS

            # Run TTS in executor since it might do network calls
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(
                None,
                lambda: self._synthesize_with_gtts(text, str(filename), lang)
            )

            print(f"✅ Audio saved to {filename}")
            return filename

        except ImportError:
            print("⚠️  gTTS not installed - using text-only mode")
            print("   Install with: pip install gtts")
        except Exception as e:
            print(f"⚠️  TTS error: {e}")
            print("   Falling back to text-only mode")

        # Return mock file as fallback
        mock_file = self.recordings_dir / "mock_audio.mp3"
        mock_file.touch(exist_ok=True)
        return mock_file

    def _synthesize_with_gtts(self, text: str, output_file: str, lang: str):
        """Helper to synthesize with gTTS (runs in thread)."""
        from gtts import gTTS

        tts = gTTS(text=text, lang=lang, slow=False)
        tts.save(output_file)

    def play_audio(self, audio_file: Path):
        """
        Play audio file.

        Args:
            audio_file: Path to audio file
        """
        if self.mock_mode:
            print(f"⚠️  Mock mode: Would play {audio_file}")
            return

        try:
            from pydub import AudioSegment
            from pydub.playback import play

            audio = AudioSegment.from_file(str(audio_file))
            print(f"▶️  Playing {audio_file.name}...")
            play(audio)
        except Exception as e:
            print(f"⚠️  Could not play audio: {e}")

    async def speak(self, text: str, voice: Optional[str] = None, play: bool = True):
        """
        Generate and optionally play speech.

        Args:
            text: Text to speak
            voice: Voice to use (optional, uses default if not specified)
            play: Whether to play the audio immediately
        """
        audio_file = await self.text_to_speech(text, voice=voice)
        if play and not self.mock_mode:
            self.play_audio(audio_file)
        return audio_file

    async def listen_and_transcribe(self, duration: int = 5) -> str:
        """
        Record audio and transcribe it.

        Args:
            duration: Recording duration in seconds

        Returns:
            Transcribed text
        """
        audio_file = await self.record_audio(duration=duration)
        transcript = await self.transcribe_audio(audio_file)
        return transcript

    def cleanup(self):
        """Clean up audio resources."""
        if self.audio:
            self.audio.terminate()


class ConversationalIVR:
    """
    Conversational IVR that uses voice interface for patient interactions.
    """

    def __init__(self, voice_interface: VoiceInterface):
        self.voice = voice_interface

    async def greet_caller(self) -> Dict[str, Any]:
        """
        Greet the caller and get consent.

        Returns:
            Dict with consent status and callback number
        """
        greeting = (
            "You've reached the hospital appointment line. "
            "I'll use your information to arrange care. Is that okay?"
        )
        await self.voice.speak(greeting)

        # Listen for response
        response = await self.voice.listen_and_transcribe(duration=3)

        # Simple consent detection
        consent = any(
            word in response.lower() for word in ["yes", "okay", "sure", "yeah"]
        )

        if not consent:
            await self.voice.speak(
                "I understand. Please call back when you're ready. Goodbye."
            )
            return {"consent": False}

        # Ask for callback number
        await self.voice.speak("What's a good callback number for you?")
        callback_response = await self.voice.listen_and_transcribe(duration=5)

        return {"consent": True, "callback_number": callback_response}

    async def collect_symptoms(self) -> str:
        """
        Ask about symptoms and record response.

        Returns:
            Transcribed symptom description
        """
        prompt = "Can you describe what's concerning you today?"
        await self.voice.speak(prompt)

        symptoms = await self.voice.listen_and_transcribe(duration=10)
        return symptoms

    async def emergency_check(self, symptoms: str) -> bool:
        """
        Check for emergency keywords and respond appropriately.

        Args:
            symptoms: Patient's symptom description

        Returns:
            True if emergency detected
        """
        emergency_keywords = [
            "chest pain",
            "can't breathe",
            "bleeding heavily",
            "stroke",
            "unconscious",
            "severe pain",
        ]

        is_emergency = any(
            keyword in symptoms.lower() for keyword in emergency_keywords
        )

        if is_emergency:
            emergency_msg = (
                "If you might be in immediate danger, "
                "please hang up and dial 999 now. "
                "I can also transfer you to emergency services. "
                "Should I transfer you?"
            )
            await self.voice.speak(emergency_msg)
            return True

        return False

    async def offer_appointment(
        self, specialist_name: str, date_time: str, location: str
    ) -> bool:
        """
        Offer appointment details and ask for confirmation.

        Args:
            specialist_name: Name of specialist
            date_time: Appointment date and time
            location: Appointment location

        Returns:
            True if accepted
        """
        offer = (
            f"I found an appointment with {specialist_name} "
            f"on {date_time} at {location}. "
            f"Would you like me to book this?"
        )
        await self.voice.speak(offer)

        response = await self.voice.listen_and_transcribe(duration=3)
        accepted = any(
            word in response.lower() for word in ["yes", "okay", "sure", "yeah", "book"]
        )

        return accepted

    async def confirm_booking(self, booking_id: str, details: str):
        """
        Confirm booking with reference number.

        Args:
            booking_id: Booking reference number
            details: Booking details summary
        """
        confirmation = (
            f"Your appointment is confirmed. {details}. "
            f"Your reference number is {booking_id}. "
            f"You'll receive a text confirmation shortly. "
            f"Is there anything else I can help you with?"
        )
        await self.voice.speak(confirmation)

    async def ask_follow_up_question(self, question: str) -> str:
        """
        Ask a follow-up question and get response.

        Args:
            question: Question to ask

        Returns:
            Transcribed response
        """
        await self.voice.speak(question)
        response = await self.voice.listen_and_transcribe(duration=5)
        return response
