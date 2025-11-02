#!/usr/bin/env python3
"""
Helper script to download and set up voice models for piper-tts.

This makes it easier to get started with text-to-speech.
"""

import os
import sys
from pathlib import Path
import subprocess


def download_piper_voice():
    """Download a piper voice model."""
    print("=" * 70)
    print("  Piper TTS Voice Setup")
    print("=" * 70)
    print()

    voices_dir = Path("./voices")
    voices_dir.mkdir(exist_ok=True)

    print("Available voice options:")
    print()
    print("1. en_US-lessac-medium (Default - Good quality American English)")
    print("2. en_US-amy-medium (American English - Female)")
    print("3. en_GB-alan-medium (British English - Male)")
    print("4. Skip - Use text-only mode")
    print()

    choice = input("Select voice [1]: ").strip() or "1"

    voice_map = {
        "1": "en_US-lessac-medium",
        "2": "en_US-amy-medium",
        "3": "en_GB-alan-medium",
    }

    if choice == "4":
        print("✅ Skipping voice download - will use text-only mode")
        return

    voice_name = voice_map.get(choice, "en_US-lessac-medium")

    print(f"\n📥 Downloading {voice_name}...")
    print("   This may take a minute...")

    # Try using piper's download functionality
    try:
        # Method 1: Use piper CLI download
        result = subprocess.run(
            ["piper", "--model", voice_name, "--download-dir", str(voices_dir)],
            input=b"test",  # Dummy input to trigger download
            capture_output=True
        )

        if voices_dir.exists() and list(voices_dir.glob("*.onnx")):
            print(f"✅ Voice model downloaded to {voices_dir}")
            print(f"\n💡 To use this voice, set in .env:")
            print(f"   TTS_VOICE={voice_name}")
            return
        else:
            print("⚠️  Auto-download didn't work, trying manual method...")

    except FileNotFoundError:
        print("⚠️  piper command not found")
    except Exception as e:
        print(f"⚠️  Download error: {e}")

    # Method 2: Manual download instructions
    print("\n" + "=" * 70)
    print("  Manual Download Instructions")
    print("=" * 70)
    print()
    print("1. Visit: https://github.com/rhasspy/piper/releases")
    print(f"2. Download the voice model: {voice_name}.tar.gz")
    print(f"3. Extract to: {voices_dir.absolute()}")
    print()
    print("Or use this command:")
    print()
    print(f"  wget https://github.com/rhasspy/piper/releases/download/v1.2.0/{voice_name}.tar.gz")
    print(f"  tar -xzf {voice_name}.tar.gz -C {voices_dir}")
    print()
    print("=" * 70)


def check_dependencies():
    """Check if required packages are installed."""
    print("Checking dependencies...")
    print()

    checks = {
        "anthropic": "Claude API client",
        "faster_whisper": "Speech-to-text (faster-whisper)",
        "piper": "Text-to-speech (piper-tts)",
    }

    all_good = True

    for package, description in checks.items():
        try:
            __import__(package)
            print(f"✅ {description}: installed")
        except ImportError:
            print(f"❌ {description}: NOT installed")
            print(f"   Install with: pip install {package}")
            all_good = False

    print()

    if not all_good:
        print("⚠️  Some dependencies are missing. Install them with:")
        print("   uv sync")
        print("   or: pip install -r requirements.txt")
        return False

    return True


def check_env():
    """Check if .env file is configured."""
    print("Checking environment configuration...")
    print()

    if not Path(".env").exists():
        print("⚠️  .env file not found")
        print("   Create it with: cp .env.example .env")
        print("   Then add your ANTHROPIC_API_KEY")
        return False

    from dotenv import load_dotenv
    load_dotenv()

    api_key = os.getenv("ANTHROPIC_API_KEY")

    if not api_key or api_key.startswith("sk-ant-your"):
        print("⚠️  ANTHROPIC_API_KEY not configured in .env")
        print("   Get your API key from: https://console.anthropic.com/")
        return False

    print("✅ ANTHROPIC_API_KEY configured")
    print()
    return True


def main():
    """Main setup function."""
    print("\n🏥 Hospital IVR System - Setup Wizard\n")

    # Step 1: Check dependencies
    if not check_dependencies():
        print("\n❌ Please install dependencies first, then run this script again.")
        sys.exit(1)

    # Step 2: Check environment
    env_ok = check_env()

    # Step 3: Download voices
    print()
    download = input("Download voice model for text-to-speech? [Y/n]: ").strip().lower()

    if download != "n":
        download_piper_voice()

    print("\n" + "=" * 70)
    print("  Setup Summary")
    print("=" * 70)
    print()
    print("✅ Dependencies installed")

    if env_ok:
        print("✅ Claude API key configured")
    else:
        print("⚠️  Configure Claude API key in .env file")

    print()
    print("Next steps:")
    print("1. Test the system: python main.py")
    print("2. Try voice demo: python voice_demo.py")
    print("3. Live voice call: python voice_demo.py --live")
    print()
    print("=" * 70)
    print()


if __name__ == "__main__":
    main()
