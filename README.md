---
title: AI Gym Coach
emoji: 🏋️
colorFrom: blue
colorTo: green
sdk: docker
app_port: 7860
pinned: false
---

# 🏋️ AI Gym Coach

A real-time AI workout coach that watches your exercise through the webcam, counts your reps and corrects your form with voice feedback.

## Features

- Real-time pose detection with MediaPipe (33 body landmarks)
- Rep counting for 5 exercises: squats, push-ups, biceps curls, shoulder press and lunges
- Form checks, such as squat depth and back angle
- Spoken coaching tips using an LLM (Groq) and text-to-speech (gTTS)
- Sets, reps and workout history saved per user

## Tech Stack

Python, Streamlit, streamlit-webrtc, MediaPipe, OpenCV, Groq API, gTTS, SQLite, Docker

## Run Locally

```bash
git clone https://github.com/Harshmishra000/Ai-gym-coach.git
cd Ai-gym-coach
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
streamlit run main.py
```

Set the `GROQ_API_KEY` environment variable to enable voice coaching.

## Author

Harsh Mishra · [GitHub](https://github.com/Harshmishra000)
