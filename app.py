# app.py
import streamlit as st
import tempfile
import os
import subprocess
import uuid
import requests
from pathlib import Path

# Local TTS
import pyttsx3
import soundfile as sf

st.set_page_config(page_title="Voice Cloning (safe demo)", layout="centered")

st.title("Voice cloning demo — safe template")
st.write(
    "Upload a WAV/MP3 sample (your own voice). This app **requires explicit consent** before attempting to clone. "
    "By default it will use local TTS (no cloning) so you can test. Integration hooks for ElevenLabs / Resemble / Coqui are included."
)

# ====== Upload sample ======
st.header("1) Upload voice sample (WAV or MP3)")
uploaded = st.file_uploader("Upload a recording of the voice to clone (WAV/MP3). Prefer clean audio, >5s.", type=["wav", "mp3", "m4a", "ogg"])
if uploaded:
    # save to temp file
    tmp_dir = Path(tempfile.gettempdir()) / "voice_clone_demo"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    sample_path = tmp_dir / f"sample_{uuid.uuid4().hex}.wav"
    # write uploaded bytes to a file then convert to wav if needed using ffmpeg (if available)
    uploaded_bytes = uploaded.getvalue()
    raw_path = tmp_dir / f"raw_{uuid.uuid4().hex}{Path(uploaded.name).suffix}"
    raw_path.write_bytes(uploaded_bytes)

    # Try to convert to WAV using ffmpeg if not wav
    if raw_path.suffix.lower() != ".wav":
        try:
            out = str(sample_path)
            # Note: requires ffmpeg installed on the machine
            subprocess.run(
                ["ffmpeg", "-y", "-i", str(raw_path), "-ar", "22050", "-ac", "1", out],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except Exception as e:
            st.error("Conversion to WAV failed. Make sure ffmpeg is installed on your system.")
            st.stop()
    else:
        raw_path.replace(sample_path)

    st.audio(str(sample_path))
else:
    sample_path = None

# ====== Consent and backend selection ======
st.header("2) Consent & backend")
consent = st.checkbox("I confirm I have explicit permission from the person whose voice is in the uploaded sample to use this sample for voice cloning.", value=False)
backend = st.radio("Choose backend", ("Local TTS (no cloning)", "ElevenLabs (API key required)", "Resemble (API key required)", "Coqui local (self-hosted)"))

st.markdown("**Warning:** Do not use this tool to impersonate people without clear, informed consent. Respect laws & platform terms of service.")

# ====== Text to speak ======
st.header("3) Text to synthesize")
text_to_speak = st.text_area("Text to synthesize", value="Hello — this is a voice cloning demo. Replace this text.", height=120)

# ====== Run button ======
if st.button("Synthesize"):
    if backend != "Local TTS (no cloning)" and not consent:
        st.error("You must confirm consent before using remote cloning backends.")
        st.stop()

    if not text_to_speak.strip():
        st.error("Please enter some text to synthesize.")
        st.stop()

    output_file = Path(tempfile.gettempdir()) / f"cloned_out_{uuid.uuid4().hex}.wav"

    if backend == "Local TTS (no cloning)":
        st.info("Using local pyttsx3 (this is NOT voice cloning — it will use your machine's TTS voice).")
        try:
            engine = pyttsx3.init()
            # Optional: set voice properties (leave defaults)
            engine.save_to_file(text_to_speak, str(output_file))
            engine.runAndWait()
            st.success("Local TTS done.")
            st.audio(str(output_file))
        except Exception as e:
            st.error(f"Local TTS failed: {e}")

    elif backend == "ElevenLabs (API key required)":
        st.info("ElevenLabs example: create an instant voice clone (requires ElevenLabs API key and account). See docs in the app text below.")
        api_key = st.text_input("ELEVENLABS_API_KEY", type="password")
        if not api_key:
            st.error("Please enter your ElevenLabs API key.")
            st.stop()

        # Example: Instant Voice Cloning / Synthesis flow (pseudo/illustrative).
        # See ElevenLabs docs for exact current endpoints and required parameters:
        # https://elevenlabs.io/docs/cookbooks/voices/instant-voice-cloning and API reference.
        # This example demonstrates the typical flow: upload voice sample -> create/clone voice -> synthesize text -> download clip.
        try:
            headers = {"xi-api-key": api_key}
            st.write("Uploading audio and requesting an instant clone... (example)")

            # NOTE: The exact endpoints and payloads change — consult ElevenLabs docs.
            # The code below is illustrative and may need small adjustments to match the provider's exact fields.
            with open(sample_path, "rb") as f:
                files = {"file": ("sample.wav", f, "audio/wav")}
                # Example endpoint: create instant voice clone (replace with current endpoint from docs)
                create_voice_url = "https://api.elevenlabs.io/v1/voices/ivc"  # illustrative
                r = requests.post(create_voice_url, headers=headers, files=files)
                r.raise_for_status()
                resp = r.json()
                # resp expected to contain an id or voice_key
                voice_id = resp.get("voice_id") or resp.get("id") or resp.get("voice_key")
                if not voice_id:
                    st.error("Could not obtain voice id from ElevenLabs response. See logs.")
                    st.write(resp)
                    st.stop()

            # Now synthesize using created voice
            synth_url = f"https://api.elevenlabs.io/v1/voices/{voice_id}/synthesize"  # illustrative
            payload = {"text": text_to_speak}
            r2 = requests.post(synth_url, headers=headers, json=payload)
            r2.raise_for_status()
            # Many APIs return audio bytes directly
            with open(output_file, "wb") as out_f:
                out_f.write(r2.content)

            st.success("Synthesis complete (ElevenLabs).")
            st.audio(str(output_file))
        except Exception as e:
            st.error(f"ElevenLabs call failed (see details). Exception: {e}")

        st.markdown(
            "ElevenLabs docs: Instant Voice Cloning & API reference. Make sure to follow their consent/license rules. "
            "See: https://elevenlabs.io/docs/overview"
        )

    elif backend == "Resemble (API key required)":
        st.info("Resemble example: requires API key. See Resemble docs for creating voices and synth calls.")
        api_key = st.text_input("RESEMBLE_API_KEY", type="password", key="res_api")
        if not api_key:
            st.error("Please enter your Resemble API key.")
            st.stop()

        try:
            # Example flow: upload sample to create voice, then synthesize.
            headers = {"Authorization": f"Token {api_key}"}
            st.write("Uploading sample and creating voice (example)...")
            with open(sample_path, "rb") as f:
                files = {"file": ("sample.wav", f, "audio/wav")}
                # illustrative endpoint:
                create_voice_url = "https://api.resemble.ai/v1/projects/YOUR_PROJECT_ID/voices"  # replace / adjust
                r = requests.post(create_voice_url, headers=headers, files=files)
                r.raise_for_status()
                resp = r.json()
                voice_id = resp.get("voice", {}).get("id") or resp.get("id")
                if not voice_id:
                    st.error("Could not obtain voice id from Resemble response. See logs.")
                    st.write(resp)
                    st.stop()

            # Synthesize (illustrative)
            synth_url = f"https://api.resemble.ai/v1/clips"  # replace with correct endpoint
            payload = {
                "voice": voice_id,
                "data": {"text": text_to_speak}
            }
            r2 = requests.post(synth_url, headers=headers, json=payload)
            r2.raise_for_status()
            resp2 = r2.json()
            # Typically you get back a URL to download generated audio -> fetch it
            audio_url = resp2.get("download_url") or resp2.get("url")
            if audio_url:
                audio_resp = requests.get(audio_url)
                audio_resp.raise_for_status()
                with open(output_file, "wb") as out_f:
                    out_f.write(audio_resp.content)
                st.success("Synthesis complete (Resemble).")
                st.audio(str(output_file))
            else:
                st.write("Resemble response:", resp2)
                st.error("Could not find audio URL in response.")
        except Exception as e:
            st.error(f"Resemble call failed: {e}")

        st.markdown("Resemble docs: https://www.resemble.ai/api/ and Quick Start for details.")

    elif backend == "Coqui local (self-hosted)":
        st.info("Coqui TTS local: this option assumes you have a Coqui TTS server running (self-hosted) that supports cloning.")
        coqui_url = st.text_input("Coqui TTS server URL (e.g. http://localhost:5002/)", value="http://localhost:5002/")
        if not coqui_url:
            st.error("Enter your Coqui TTS server URL.")
            st.stop()

        try:
            # Example: POST sample to Coqui/YourTTS endpoint then synthesize using returned speaker id
            # This is illustrative; check your Coqui server API endpoints and payloads.
            st.write("Uploading to Coqui server and requesting synthesis (example)...")
            with open(sample_path, "rb") as f:
                files = {"file": ("sample.wav", f, "audio/wav")}
                r = requests.post(f"{coqui_url.rstrip('/')}/clone", files=files, timeout=60)
                r.raise_for_status()
                resp = r.json()
                speaker_id = resp.get("speaker_id") or resp.get("id")
                if not speaker_id:
                    st.error("Coqui server did not return a speaker id. See response.")
                    st.write(resp)
                    st.stop()

            synth_resp = requests.post(f"{coqui_url.rstrip('/')}/synthesize", json={"speaker_id": speaker_id, "text": text_to_speak}, timeout=120)
            synth_resp.raise_for_status()
            with open(output_file, "wb") as out_f:
                out_f.write(synth_resp.content)
            st.success("Synthesis complete (Coqui local).")
            st.audio(str(output_file))
        except Exception as e:
            st.error(f"Coqui/local call failed: {e}")

    else:
        st.error("Unknown backend selected.")
