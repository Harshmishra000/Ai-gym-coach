
import streamlit as st
import os
import time
import pandas as pd

from services.auth.login_wall import render_login_wall
from services.state.session_defaults import initial_session_defaults
from services.config.workout_config import EXERCISE_OPTIONS
from services.ui.style_loader import (
    load_css,
    inject_local_font,
    inject_webrtc_styles,
)
from services.persistence.exercise_repository import (
    init_db,
    get_users_exercises,
)
from streamlit_webrtc import (
    webrtc_streamer,
    WebRtcMode,
    RTCConfiguration,
)
from services.vision.exercise_video_processor import VideoProcessorClass
from services.tracking.metrics import sync_metrics_update
from groq import Groq
from services.coaching.llm import LLMCoach
from services.coaching.tts import TextToSpeech
from services.coaching.voice_pipeline import VoicePipeline, autoplay_audio


RTC_CONFIGURATION = RTCConfiguration({
    "iceServers": [
        {"urls": ["stun:stun.l.google.com:19302"]},
        {"urls": ["stun:stun1.l.google.com:19302"]},
        {
            "urls": ["turn:standard.relay.metered.ca:80"],
            "username": "openrelayproject",
            "credential": "openrelayproject",
        },
        {
            "urls": ["turn:standard.relay.metered.ca:443"],
            "username": "openrelayproject",
            "credential": "openrelayproject",
        },
        {
            "urls": ["turn:standard.relay.metered.ca:443?transport=tcp"],
            "username": "openrelayproject",
            "credential": "openrelayproject",
        },
    ]
})


def initialize_voice_pipeline():
    if "voice_pipeline" in st.session_state:
        return

    try:
        api_key = os.environ.get("GROQ_API_KEY", "")

        if not api_key:
            try:
                api_key = st.secrets.get("GROQ_API_KEY", "")
            except Exception:
                api_key = ""

        if not api_key:
            st.session_state.voice_pipeline = None
            return

        groq_client = Groq(api_key=api_key)
        llm_coach = LLMCoach(groq_client)
        tts = TextToSpeech()

        st.session_state.voice_pipeline = VoicePipeline(
            llm_coach,
            tts,
        )

    except Exception as e:
        st.session_state.voice_pipeline = None
        print(f"Voice pipeline initialization failed: {e}")


def main():
    st.set_page_config(
        page_icon="🏋️‍♀️",
        page_title="AI Real-time GYM Coach",
        initial_sidebar_state="expanded",
        layout="centered",
    )

    load_css(os.path.join(os.getcwd(), "static", "style.css"))
    inject_local_font(
        os.path.join(os.getcwd(), "static", "AdobeClean.otf"),
        "AdobeClean",
    )

    init_db()

    if not render_login_wall():
        return

    initial_session_defaults()
    initialize_voice_pipeline()

    workout_started = st.session_state.get("workout_started", False)

    with st.sidebar:
        st.title("🏋️‍♂️ Apna AI Coach")

        if st.session_state.get("username"):
            st.caption(f"👤 Login as {st.session_state.username}")

        st.divider()
        st.subheader("Workout Plan")

        if not workout_started:
            plan_exercise = st.selectbox(
                "Exercise",
                options=EXERCISE_OPTIONS,
                key="plan_exercise",
            )

            plan_sets = st.number_input(
                "Sets",
                min_value=1,
                max_value=50,
                key="plan_sets",
                step=1,
            )

            plan_reps = st.number_input(
                "Reps per Set",
                min_value=1,
                max_value=50,
                key="plan_reps",
                step=1,
            )

            start_session_button = st.button(
                "Start Workout",
                use_container_width=True,
                key="start_session_button",
            )

            if start_session_button:
                st.session_state.exercise_type = plan_exercise
                st.session_state.target_sets = int(plan_sets)
                st.session_state.reps_per_set = int(plan_reps)

                st.session_state.reps = 0
                st.session_state.current_set_reps = 0
                st.session_state.sets_completed = 0
                st.session_state.workout_completed = False

                st.session_state.workout_started = True
                st.session_state.set_cycle_started_at = time.time()
                st.session_state.last_saved_sets_completed = 0
                st.session_state.last_notified_sets_completed = 0
                st.session_state.last_notified_workout_complete = False

                st.session_state.audio_to_play = None
                st.session_state.coach_feedback = None

                pipeline = st.session_state.get("voice_pipeline")

                if pipeline:
                    try:
                        result = pipeline.process_event(
                            event="workout_started",
                            exercise=plan_exercise,
                            metrics={},
                        )
                        if result:
                            (
                                st.session_state.audio_to_play,
                                st.session_state.coach_feedback,
                            ) = result
                    except Exception as e:
                        print(f"Workout-start voice error: {e}")

                st.rerun()

        else:
            exercise = st.session_state.get("exercise_type", "")
            sets = st.session_state.get("target_sets", 1)
            reps = st.session_state.get("reps_per_set", 1)

            st.info(f"**{exercise}** -- {sets} Sets / {reps} Reps")

            if st.button(
                "End Workout",
                key="end_session_button",
                use_container_width=True,
            ):
                pipeline = st.session_state.get("voice_pipeline")

                if pipeline:
                    try:
                        result = pipeline.process_event(
                            event="workout_completed",
                            exercise=exercise,
                            metrics={},
                        )
                        if result:
                            (
                                st.session_state.audio_to_play,
                                st.session_state.coach_feedback,
                            ) = result
                    except Exception as e:
                        print(f"Workout-end voice error: {e}")

                st.session_state.workout_started = False
                st.rerun()

        if workout_started:
            st.divider()
            exercise = st.session_state.get("exercise_type", "")
            if st.session_state.get("voice_pipeline") is None:
                st.warning("Voice: OFF (Groq key not found)")
            else:
                st.caption("Voice: ON")
            if st.session_state.get("voice_error"):
                st.error(st.session_state.voice_error)

            st.subheader("Progress")
            st.metric(
                "Total Reps",
                st.session_state.get("reps", 0),
            )
            st.metric(
                "Current Set Reps",
                f"{st.session_state.get('current_set_reps', 0)} / "
                f"{st.session_state.get('reps_per_set', 1)}",
            )
            st.metric(
                "Sets Completed",
                f"{st.session_state.get('sets_completed', 0)} / "
                f"{st.session_state.get('target_sets', 1)}",
            )

            st.divider()

            if exercise == "Squats":
                st.subheader("Squat Metrics")
                st.metric(
                    "Knee Angle",
                    f"{st.session_state.get('knee_angle', 0)}°",
                )
                st.metric(
                    "Back Angle",
                    f"{st.session_state.get('back_angle', 0)}°",
                )
                st.metric(
                    "Depth Status",
                    st.session_state.get("depth_status", "Waiting"),
                )

            elif exercise == "Push-ups":
                st.subheader("Push-up Metrics")
                st.metric(
                    "Elbow Angle",
                    f"{st.session_state.get('elbow_angle', 0)}°",
                )
                st.metric(
                    "Body Alignment",
                    st.session_state.get("body_alignment", "Waiting"),
                )
                st.metric(
                    "Hip Position",
                    st.session_state.get("hip_status", "Waiting"),
                )

            elif exercise == "Biceps Curls (Dumbbell)":
                st.subheader("Curl Metrics")
                st.metric(
                    "Elbow Angle",
                    f"{st.session_state.get('elbow_angle', 0)}°",
                )
                st.metric(
                    "Shoulder Stability",
                    st.session_state.get("shoulder_status", "Waiting"),
                )
                st.metric(
                    "Swing Detection",
                    st.session_state.get("swing_status", "Waiting"),
                )

            elif exercise == "Shoulder Press":
                st.subheader("Shoulder Press Metrics")
                st.metric(
                    "Elbow Angle",
                    f"{st.session_state.get('elbow_angle', 0)}°",
                )
                st.metric(
                    "Arm Extension",
                    st.session_state.get("extension_status", "Waiting"),
                )
                st.metric(
                    "Back Arch",
                    st.session_state.get("back_arch_status", "Waiting"),
                )

            elif exercise == "Lunges":
                st.subheader("Lunge Metrics")
                st.metric(
                    "Front Knee Angle",
                    f"{st.session_state.get('front_knee_angle', 0)}°",
                )
                st.metric(
                    "Torso Angle",
                    f"{st.session_state.get('torso_angle', 0)}°",
                )
                st.metric(
                    "Balance Status",
                    st.session_state.get("balance_status", "Waiting"),
                )

    st.title("AI Real-time GYM Coach")
    st.markdown(
        "#### Real-time pose detection with proactive AI voice coaching"
    )

    if st.session_state.get("audio_to_play"):
        autoplay_audio(st.session_state.audio_to_play)

    if st.session_state.get("coach_feedback"):
        st.success(f"🤖 **Coach:** {st.session_state.coach_feedback}")

    if not workout_started:
        st.markdown(
            """
            <div style="
                border: 10px dashed #444;
                border-radius: 0;
                padding: 48px 32px;
                text-align: center;
                color: #888;
                margin-top: 32px;
                margin-bottom: 32px;
            ">
                <h2 style="color:#ccc; margin-bottom:8px;">
                    👈 Set your workout plan
                </h2>
                <p style="font-size:1.05rem;">
                    Choose your exercise, sets and reps in the sidebar,<br>
                    then click <strong>Start Workout</strong> to activate
                    the camera and AI coach.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    else:
        context = webrtc_streamer(
            key="exercise-analysis",
            mode=WebRtcMode.SENDRECV,
            video_processor_factory=VideoProcessorClass,
            rtc_configuration=RTC_CONFIGURATION,
            media_stream_constraints={
                "video": True,
                "audio": False,
            },
            async_processing=True,
        )

        # Keep the existing metrics synchronization.
        sync_metrics_update(context)
        inject_webrtc_styles()

        # Restore live UI refresh while the camera is running.
        if context.state.playing:
            time.sleep(0.25)
            st.rerun()

    st.divider()
    st.markdown("#### Workout History")

    user_id = st.session_state.get("user_id", 0)

    if isinstance(user_id, int):
        history_rows = get_users_exercises(user_id)

        arr = [
            {
                "Exercise": row["exercise_name"],
                "Reps": row["reps"],
                "Sets": row["sets"],
                "Time (sec)": row["time"],
                "Date": row["created_at"],
            }
            for row in history_rows
        ]

        df = pd.DataFrame(arr)

        if not df.empty:
            df["Date"] = pd.to_datetime(df["Date"]).dt.date

            agg_df = (
                df.groupby(["Exercise", "Date"])
                .agg({
                    "Reps": "sum",
                    "Sets": "sum",
                    "Time (sec)": "sum",
                })
                .reset_index()
            )

            agg_df.index += 1
            st.table(agg_df)
        else:
            st.info("No workout history found.")


if __name__ == "__main__":
    main()
