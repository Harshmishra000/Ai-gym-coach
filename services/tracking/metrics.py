
import streamlit as st
import time

from services.config.workout_config import METRICS_FIELDS
from services.persistence.exercise_repository import add_exercise


def _process_voice_event(
    event,
    exercise,
    metrics,
    cooldown_key,
    cooldown_seconds,
):
    pipeline = st.session_state.get("voice_pipeline")

    if not pipeline:
        return

    now = time.time()
    last_call = st.session_state.get(cooldown_key, 0)

    if now - last_call < cooldown_seconds:
        return

    st.session_state[cooldown_key] = now

    try:
        result = pipeline.process_event(
            event=event,
            exercise=exercise,
            metrics=metrics,
        )

        if result:
            st.session_state.audio_to_play = result[0]
            st.session_state.coach_feedback = result[1]

    except Exception as e:
        print(f"Voice event '{event}' failed: {e}")
        st.session_state.voice_error = f"{event} failed: {e}"


def sync_metrics_update(context):
    if context is None:
        return

    if not getattr(context.state, "playing", False):
        return

    processor = getattr(context, "video_processor", None)

    if processor is None:
        return

    exercise = st.session_state.get("exercise_type")

    if not exercise:
        return

    try:
        processor.set_exercise(exercise)
        latest_metrics = processor.get_latest_metrics()

        if not isinstance(latest_metrics, dict):
            return

        reps = max(0, int(latest_metrics.get("reps", 0) or 0))
    except Exception as e:
        print(f"Metrics read failed: {e}")
        return

    st.session_state.reps = reps

    fields = METRICS_FIELDS.get(exercise, {})
    for key, default in fields.items():
        st.session_state[key] = latest_metrics.get(key, default)

    reps_per_set = max(
        0, int(st.session_state.get("reps_per_set", 0) or 0)
    )
    target_sets = max(
        0, int(st.session_state.get("target_sets", 0) or 0)
    )

    if reps_per_set > 0 and target_sets > 0:
        sets_completed = min(reps // reps_per_set, target_sets)
        current_set_reps = (
            0 if sets_completed >= target_sets else reps % reps_per_set
        )
        workout_completed = sets_completed >= target_sets
    else:
        sets_completed = 0
        current_set_reps = reps
        workout_completed = False

    st.session_state.sets_completed = sets_completed
    st.session_state.current_set_reps = current_set_reps
    st.session_state.workout_completed = workout_completed

    last_saved = int(
        st.session_state.get("last_saved_sets_completed", 0) or 0
    )

    if (
        reps_per_set > 0
        and target_sets > 0
        and sets_completed > last_saved
    ):
        newly_completed = sets_completed - last_saved
        now = time.time()
        started_at = st.session_state.get("set_cycle_started_at", now)
        duration = max(0, now - started_at)
        user_id = st.session_state.get("user_id", 0)

        try:
            add_exercise(
                user_id,
                exercise,
                newly_completed * reps_per_set,
                newly_completed,
                duration,
            )

            st.session_state.last_saved_sets_completed = sets_completed
            st.session_state.set_cycle_started_at = now

            _process_voice_event(
                "set_completed",
                exercise,
                latest_metrics,
                "last_set_voice_at",
                2,
            )

        except Exception as e:
            print(f"Saving completed sets failed: {e}")

    if (
        workout_completed
        and not st.session_state.get(
            "last_notified_workout_complete", False
        )
    ):
        st.session_state.last_notified_workout_complete = True

        _process_voice_event(
            "workout_completed",
            exercise,
            latest_metrics,
            "last_workout_voice_at",
            2,
        )

    if not latest_metrics.get("pose_detected", True):
        _process_voice_event(
            "no_pose_detected",
            exercise,
            {
                "issue": (
                    "No pose detected! Please step into the camera frame."
                )
            },
            "last_no_pose_voice_at",
            10,
        )
        return

    _process_voice_event(
        "ongoing_form_check",
        exercise,
        latest_metrics,
        "last_form_check_at",
        5,
    )
