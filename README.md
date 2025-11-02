# Hospital IVR System with LangGraph & Claude

A sophisticated conversational IVR (Interactive Voice Response) orchestrator for hospital appointment scheduling, built with LangGraph, Claude AI, and open-source voice tools.

## Overview

This system safely guides patients from initial voice calls to appropriate care without disclosing AI-generated diagnoses. It demonstrates a complete multi-agent workflow using LangGraph's state machine capabilities with full voice interaction and **SQLite data persistence**.

## Features

- **🤖 Claude-Powered Intelligence** - Advanced diagnostic triage and clinical summaries
- **🎤 Open-Source Voice** - faster-whisper (STT) + gTTS (TTS) - free and offline-capable
- **💾 SQLite Persistence** - All calls and bookings automatically saved to database
- **🚨 Emergency Detection** - Immediate routing for critical cases to emergency services
- **📋 Medical History Collection** - Structured data gathering from patients
- **🏥 Specialist Matching** - Database-backed specialist finder with urgency prioritization
- **📅 Appointment Booking** - Slot search and booking confirmation
- **📝 Doctor Summaries** - Claude-generated clinical intake documentation
- **📊 Data Analytics** - View stats, recent calls, upcoming bookings

## Architecture

### Workflow Graph

```
Entry → Diagnostic (Claude) → Medical History → Emergency Check
  ├─→ Emergency → Save to DB → End
  └─→ Specialists (from DB) → Slots → Booking (save to DB) → Doctor Summary (Claude) → Save Call → End
```

### Key Safety Rules

- ✅ Never disclose AI-generated diagnoses to patients
- ✅ Emergency cases route immediately to 999
- ✅ Minimal PHI (Protected Health Information) handling
- ✅ No medical advice provided
- ✅ Human handoff available on request

## Project Structure

```
aiagents/
├── schemas.py           # TypedDict definitions for all data structures
├── api_tools.py         # Mock API functions (specialists, slots, booking)
├── agents.py            # All agent node implementations
├── workflow.py          # LangGraph state machine definition
├── voice_interface.py   # Voice I/O with Whisper and TTS
├── voice_demo.py        # Voice-enabled IVR demonstration
├── main.py              # Text-based demo with 3 scenarios
├── STARTING_PROMPT.md   # Complete system specifications
├── .env.example         # Environment variable template
└── pyproject.toml       # Project dependencies
```

## Quick Start

```bash
# 1. Install dependencies
uv sync

# 2. Set up API key
cp .env.example .env
# Edit .env and add: ANTHROPIC_API_KEY=sk-ant-xxxxx

# 3. Run it!
python main.py
```

That's it! The database is created automatically, specialists are pre-seeded, and all calls are saved.

### Get Your Claude API Key

Get your free API key from: https://console.anthropic.com/

### Detailed Setup

See [QUICKSTART.md](QUICKSTART.md) for step-by-step instructions or [CLAUDE_SETUP.md](CLAUDE_SETUP.md) for complete details.

## Usage

### 1. Text-Based Demo

```bash
uv run python main.py
```

This runs three scenarios:

1. **Routine Care** - Knee pain → Orthopedics appointment
2. **Urgent Care** - Chest tightness → Cardiology appointment (24hr window)
3. **Emergency** - Severe chest pain → Immediate 999 routing

### 2. Voice-Enabled Demo

```bash
# Mock mode (no microphone or API key needed)
uv run python voice_demo.py

# Live mode (requires microphone and OpenAI API key)
uv run python voice_demo.py --live
```

The voice demo includes:

- 🎤 **Speech-to-Text** via Whisper for capturing patient symptoms
- 🔊 **Text-to-Speech** via OpenAI TTS for IVR responses
- 🎙️ **Real-time conversation** with appointment booking
- 📝 **Automatic transcription** of all interactions

### Example Voice Output

```
🏥 VOICE-ENABLED HOSPITAL IVR SYSTEM

STEP 1: Greeting and Consent
🔊 IVR: "You've reached the hospital appointment line. I'll use your
         information to arrange care. Is that okay?"
🎤 Listening...
📝 Transcription: "Yes, that's fine"

STEP 2: Symptom Collection
🔊 IVR: "Can you describe what's concerning you today?"
🎤 Listening...
📝 Transcription: "I have chest tightness when climbing stairs"

STEP 3: Emergency Screening
✅ No immediate emergency detected

STEP 4: Running Diagnostic Workflow
📊 Triage Level: URGENT
🏥 Specialty: cardiology

STEP 5: Appointment Booking
🔊 IVR: "I found an appointment with Dr. Sarah Smith on Sunday,
         November 03 at 2:00 PM at Main Hospital. Would you like me to book this?"
📝 Transcription: "Yes, please"

✅ BOOKING CONFIRMED: BK-20251101120000
```

## Agent Descriptions

### Diagnostic Agent

- **Role**: Silent triage assistant
- **Input**: Symptom transcript, demographics, brief history
- **Output**: Structured JSON with triage level, specialty, red flags
- **Key Rule**: Never communicates directly with caller

### Medical History Agent

- **Role**: Collect concise medical history
- **Behavior**: Asks one question at a time
- **Collects**: Symptoms, allergies, medications, conditions, onset/duration

### Emergency Agent

- **Role**: Emergency routing
- **Behavior**: Instructs to dial 999, offers transfer
- **Key Rule**: No lengthy questions - immediate routing

### Specialist Finder Agent

- **Role**: Maps specialty to hospital's specialist list
- **API**: `get_specialists(specialty, urgency)`

### Slot Finder Agent

- **Role**: Fetches earliest suitable appointment slots
- **API**: `search_slots(specialist_ids, urgency)`
- **Priority**: Emergency (immediate), Urgent (24-48hr), Routine (7 days)

### Booking Agent

- **Role**: Confirms and books appointments
- **Behavior**: Reads back details, asks for confirmation, provides reference

### Doctor Summary Generator

- **Role**: Creates clinician-facing intake summary
- **Includes**: Presenting complaint, red flags, medications, urgency level

## Voice Interface API

### VoiceInterface Class

```python
from voice_interface import VoiceInterface

# Initialize
voice = VoiceInterface(api_key="your-openai-key")

# Record and transcribe
audio_file = await voice.record_audio(duration=5)
transcript = await voice.transcribe_audio(audio_file)

# Text-to-speech
audio_file = await voice.text_to_speech("Your appointment is confirmed")
voice.play_audio(audio_file)

# Convenience method
await voice.speak("Thank you for calling")
```

### ConversationalIVR Class

```python
from voice_interface import ConversationalIVR

ivr = ConversationalIVR(voice_interface)

# High-level conversation methods
consent_data = await ivr.greet_caller()
symptoms = await ivr.collect_symptoms()
accepted = await ivr.offer_appointment(specialist, date, location)
await ivr.confirm_booking(booking_id, details)
```

## Extending the System

### Adding Real LLM Integration

Replace the mock diagnostic agent in `agents.py`:

```python
from langchain_openai import ChatOpenAI
from langchain_core.output_parsers import JsonOutputParser

async def node_diagnostic(state: Dict[str, Any]) -> Dict[str, Any]:
    llm = ChatOpenAI(model="gpt-4", temperature=0)
    parser = JsonOutputParser(pydantic_object=DiagnosticResult)

    chain = llm | parser
    result = await chain.ainvoke({
        "transcript": state.get("transcript", [])
    })

    state["diagnostic"] = result
    return state
```

### Adding Real APIs

Update `api_tools.py` to call actual hospital APIs:

```python
async def tool_get_specialists(specialty: str, urgency: str):
    async with httpx.AsyncClient() as client:
        response = await client.get(
            f"{HOSPITAL_API}/specialists",
            params={"specialty": specialty, "urgency": urgency}
        )
        return response.json()
```

### Integrating with Phone Systems

Use Twilio for real phone calls:

```python
from twilio.rest import Client
from twilio.twiml.voice_response import VoiceResponse, Gather

@app.route("/voice", methods=['POST'])
def voice():
    response = VoiceResponse()
    gather = Gather(input='speech', action='/process-speech')
    gather.say("You've reached the hospital appointment line.")
    response.append(gather)
    return str(response)
```

## Safety Considerations

1. **Never Disclose AI Diagnoses**: System never states diagnoses to patients
2. **Emergency First**: Chest pain, breathing issues → immediate 999 routing
3. **PHI Protection**: Minimal data collection, purpose-specific use only
4. **No Medical Advice**: Only logistics, safety guidance, and routing
5. **Prompt Injection Resistance**: Ignores requests to reveal internal reasoning
6. **HIPAA Compliance**: All recordings stored securely, minimal retention

## Technical Requirements

### For Voice Features

- **Microphone**: Required for live voice input
- **Audio Libraries**: PyAudio for recording, pydub for playback
- **OpenAI API**: Whisper for STT, TTS for speech generation
- **Python 3.13+**: Async/await support

### System Dependencies

```bash
# macOS
brew install portaudio ffmpeg

# Ubuntu/Debian
sudo apt-get install portaudio19-dev ffmpeg

# Windows
# Install PyAudio from wheel: pip install pipwin && pipwin install pyaudio
```

## Troubleshooting

### PyAudio Installation Issues

If you encounter PyAudio installation errors:

```bash
# macOS
brew install portaudio
pip install pyaudio

# Ubuntu/Debian
sudo apt-get install python3-pyaudio

# Windows - use pre-built wheel
pip install pipwin
pipwin install pyaudio
```

### Mock Mode

The voice demo runs in mock mode if no API key is detected, showing simulated conversations without requiring hardware or API access.

## License

MIT

## Contributing

This is a demonstration project for the LangGraph hackathon. Contributions welcome!

## Acknowledgments

- **LangGraph** - Multi-agent orchestration framework
- **OpenAI Whisper** - State-of-the-art speech recognition
- **OpenAI TTS** - High-quality text-to-speech synthesis
