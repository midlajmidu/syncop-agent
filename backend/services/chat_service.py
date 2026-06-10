from logger import logger
from services.conversation_service import (
    DEFAULT_BOOKING_DATA,
    clear_pending_question,
    get_conversation,
    get_conversation_history,
    get_or_create_conversation,
    is_duplicate_response,
    record_assistant_response,
    reset_booking_state,
    reset_email_state,
    resume_booking_state,
    save_message,
    set_active_flow,
    set_conversation_title,
    set_pending_question,
    set_pending_resume_prompt,
    store_rag_memory,
    suspend_booking_state,
    update_booking_data,
    update_booking_state,
    update_booking_step,
    update_conversation_state,
    update_email_state,
)
from services.conversation_state import (
    build_conversation_state,
    compute_booking_stage,
    get_missing_booking_fields,
    is_availability_query,
    is_continuation_message,
    log_agent_transition,
)
from services.email_agent import initial_email_data, process_email_flow
from services.booking_agent import (
    extract_booking_entities,
    merge_booking_state,
    resolve_slot_selection,
    filter_slots_by_period,
    generate_booking_question,
    generate_slot_prompt,
    generate_confirmation_message,
    generate_success_message,
    detect_confirmation,
    detect_cancellation,
    generate_booking_error,
    _llm,
)
from services.langgraph_service import graph
from services.intent_service import detect_intent
from services.option_resolver import resolve_resume_booking_choice
from services.pending_question_service import (
    answers_pending_question,
    build_pending_question,
    is_email_pending_question,
    resolve_pending_answer,
)
from tools.calendar import (
    get_event_type_names,
    get_event_types_summary,
    get_event_type_uri,
    get_available_slots,
    get_available_slots_range,
    get_raw_slot_time,
    create_scheduling_link,
)
from services.datetime_parser import is_past_date

BOOKING_INTENTS = {
    "booking_start",
    "booking_continue",
    "booking_reply",
    "booking_update",
    "calendar",
    "event_types",
}
DOCUMENT_INTENTS = {"document_query"}
TOOL_INTENTS = {"weather", "datetime"}
EMAIL_INTENTS = {"email_send", "email_reply", "email_modify", "email_confirm"}
CONVERSATIONAL_INTENTS = {"greeting", "identity", "thanks", "goodbye", "human_handoff"}
INTERRUPT_INTENTS = CONVERSATIONAL_INTENTS | DOCUMENT_INTENTS | TOOL_INTENTS | {
    "human_handoff",
    "booking_cancel",
    "email_cancel",
}


def _log_route(
    *,
    question: str,
    intent: str,
    conversation: dict,
    route_selected: str,
    response_source: str,
) -> None:
    logger.info(
        "chat_route",
        extra={
            "QUESTION": question,
            "DETECTED_INTENT": intent,
            "BOOKING_ACTIVE": conversation.get("booking_active", False),
            "BOOKING_STEP": conversation.get("booking_step"),
            "PENDING_QUESTION": conversation.get("pending_question"),
            "SUSPENDED_BOOKING": bool(conversation.get("suspended_booking")),
            "ROUTE_SELECTED": route_selected,
            "FINAL_RESPONSE_SOURCE": response_source,
        },
    )


def _finalize_response(
    conversation_id: str,
    answer: str,
    *,
    question: str,
    intent: str,
    conversation: dict,
    route_selected: str,
    response_source: str,
    prompt_key: str | None = None,
) -> dict:
    if is_duplicate_response(conversation_id, answer, prompt_key=prompt_key):
        logger.info(
            "duplicate_response_prevented",
            extra={"conversation_id": conversation_id, "prompt_key": prompt_key},
        )

    save_message(conversation_id, "assistant", answer)
    record_assistant_response(conversation_id, answer, prompt_key=prompt_key)
    update_conversation_state(conversation_id, {
        "current_intent": intent,
        "last_assistant_response": answer,
    })
    _log_route(
        question=question,
        intent=intent,
        conversation=conversation,
        route_selected=route_selected,
        response_source=response_source,
    )
    return {"answer": answer, "conversation_id": conversation_id}


def _initial_booking_data() -> dict:
    return DEFAULT_BOOKING_DATA.copy()


def _format_collected_summary(booking_data: dict) -> str:
    labels = {
        "event_type": "Meeting type",
        "date": "Date",
        "time": "Time",
        "name": "Name",
        "email": "Email",
    }
    lines = [f"- {label}: {booking_data[key]}" for key, label in labels.items() if booking_data.get(key)]
    return "\n".join(lines) if lines else "- (none collected yet)"


def _activate_booking(conversation_id: str, step: str = "selecting_event_type") -> None:
    update_booking_state(conversation_id, True, step, _initial_booking_data())
    set_active_flow(conversation_id, "booking", "booking_start")


def _activate_email(conversation_id: str) -> None:
    update_email_state(conversation_id, True, "drafting", initial_email_data())
    set_active_flow(conversation_id, "email", "email_send")
    logger.info("EMAIL_INTENT_DETECTED", extra={"conversation_id": conversation_id})


def _generate_resume_prompt(conversation: dict, user_id: str | None = None) -> str:
    suspended = conversation.get("suspended_booking") or {}
    bdata = suspended.get("booking_data", {})
    summary_parts = []
    if bdata.get("event_type"):
        summary_parts.append(f"Meeting type: {bdata['event_type']}")
    if bdata.get("date"):
        summary_parts.append(f"Date: {bdata['date']}")
    if bdata.get("time"):
        summary_parts.append(f"Time: {bdata['time']}")
    summary_text = (
        "\n".join(f"  • {part}" for part in summary_parts)
        if summary_parts
        else "  • (details collected so far)"
    )

    return _llm(
        f"You are the SyncOps booking assistant. The user previously started a booking that was paused.\n\n"
        f"Here is what was collected:\n{summary_text}\n\n"
        f"Ask the user clearly whether they want to continue where they left off or start a completely new booking.\n"
        f"Offer two options only:\n"
        f"1. Continue previous booking\n"
        f"2. Start a new booking",
        user_id=user_id,
    )


def _set_resume_pending_question(conversation_id: str) -> None:
    set_pending_resume_prompt(conversation_id, True)
    set_pending_question(
        conversation_id,
        build_pending_question(
            "resume_booking",
            expected_answers=["continue", "new", "1", "2"],
            options=["Continue previous booking", "Start a new booking"],
        ),
    )


def _handle_resume_choice(
    conversation_id: str,
    question: str,
    conversation: dict,
    history: list[dict],
    user_id: str,
) -> str | None:
    choice = resolve_resume_booking_choice(question)
    if not choice:
        return None

    clear_pending_question(conversation_id)
    set_pending_resume_prompt(conversation_id, False)

    if choice == "continue":
        if resume_booking_state(conversation_id):
            conversation = get_conversation(conversation_id)
            return process_booking_flow(
                conversation_id, question, conversation, history=history, user_id=user_id
            )
        return _llm(
            "You are a helpful booking assistant. The user's previous booking session could not be found. "
            "Inform them apologetically and offer to start a fresh booking.",
            user_id=user_id,
        )

    from database.mongodb import db
    from bson import ObjectId

    db.conversations.update_one(
        {"_id": ObjectId(conversation_id)},
        {"$set": {"suspended_booking": None, "pending_resume_prompt": False}},
    )
    _activate_booking(conversation_id)
    conversation = get_conversation(conversation_id)
    return process_booking_flow(
        conversation_id, question, conversation, history=history, user_id=user_id
    )


def _handle_pending_question_turn(
    conversation_id: str,
    question: str,
    conversation: dict,
    history: list[dict],
    user_id: str,
    pending_question: dict,
) -> str | None:
    if not answers_pending_question(question, pending_question):
        return None

    if is_email_pending_question(pending_question):
        conversation = get_conversation(conversation_id) or conversation
        return process_email_flow(
            conversation_id, question, conversation, history=history, user_id=user_id
        )

    resolution = resolve_pending_answer(question, pending_question)
    if not resolution.get("resolved"):
        return None

    question_type = pending_question.get("type")
    clear_pending_question(conversation_id)
    set_pending_resume_prompt(conversation_id, False)

    if question_type == "resume_booking":
        return _handle_resume_choice(conversation_id, question, conversation, history, user_id)

    conversation = get_conversation(conversation_id)
    booking_data = conversation.get("booking_data", _initial_booking_data())

    if question_type == "event_type_selection":
        booking_data["event_type"] = resolution["value"]
        update_booking_data(conversation_id, booking_data)
        update_booking_step(conversation_id, "collecting_date")
    elif question_type == "slot_selection":
        booking_data["time"] = resolution["value"]
        booking_data["raw_time"] = get_raw_slot_time(
            booking_data.get("raw_slots", []),
            resolution["value"],
        )
        update_booking_data(conversation_id, booking_data)
        update_booking_step(conversation_id, "collecting_name")
    elif question_type == "name_collection":
        booking_data["name"] = resolution["value"]
        update_booking_data(conversation_id, booking_data)
        update_booking_step(conversation_id, "collecting_email")
    elif question_type == "email_collection":
        booking_data["email"] = resolution["value"]
        update_booking_data(conversation_id, booking_data)
        update_booking_step(conversation_id, "confirming")
    elif question_type == "booking_confirmation":
        if resolution["value"] is True:
            conversation = get_conversation(conversation_id)
            return process_booking_flow(
                conversation_id, "yes", conversation, history=history, user_id=user_id
            )
        reset_booking_state(conversation_id)
        return generate_booking_error(
            "The user cancelled the booking confirmation. Confirm the cancellation to the user.",
            user_id=user_id,
        )

    conversation = get_conversation(conversation_id)
    return process_booking_flow(
        conversation_id, question, conversation, history=history, user_id=user_id
    )


def _log_chat_route(question: str, intent: str, route: str, tool_name: str | None = None) -> None:
    print("QUESTION:", question)
    print("DETECTED_INTENT:", intent)
    print("SELECTED_ROUTE:", route)
    print("TOOL_CALLED:", tool_name or "none")


def _invoke_graph(
    question: str,
    user_id: str,
    history: list[dict],
    *,
    intent: str,
    route_label: str,
) -> dict:
    _log_chat_route(
        question,
        intent,
        route_label,
        "get_weather_for_question" if intent == "weather" else (
            "get_current_datetime" if intent == "datetime" else None
        ),
    )
    return graph.invoke(
        {
            "question": question,
            "user_id": user_id,
            "history": history,
            "route": "",
            "answer": "",
        }
    )


def _route_document_query(
    conversation_id: str,
    question: str,
    conversation: dict,
    history: list[dict],
    user_id: str,
    intent: str,
) -> str:
    if conversation.get("booking_active"):
        suspend_booking_state(
            conversation_id,
            conversation.get("booking_step"),
            conversation.get("booking_data", {}),
        )
        conversation["booking_active"] = False

    result = _invoke_graph(
        question,
        user_id,
        history,
        intent=intent,
        route_label="knowledge",
    )
    answer = result.get("answer") or "No answer found"
    store_rag_memory(conversation_id, answer)
    update_conversation_state(conversation_id, {
        "last_answer": answer,
        "last_user_goal": question,
        "suspended_flow": "booking" if conversation.get("suspended_booking") else None,
    })
    return answer


def _route_tool_query(
    conversation_id: str,
    question: str,
    conversation: dict,
    history: list[dict],
    user_id: str,
    intent: str,
) -> str:
    if conversation.get("booking_active"):
        suspend_booking_state(
            conversation_id,
            conversation.get("booking_step"),
            conversation.get("booking_data", {}),
        )
        conversation["booking_active"] = False

    result = _invoke_graph(
        question,
        user_id,
        history,
        intent=intent,
        route_label=intent,
    )
    return result.get("answer") or "No answer found"


def _maybe_suspend_active_booking(conversation_id: str, conversation: dict, intent: str) -> dict:
    if not conversation.get("booking_active"):
        return conversation

    if intent in BOOKING_INTENTS:
        return conversation

    suspend_booking_state(
        conversation_id,
        conversation.get("booking_step"),
        conversation.get("booking_data", {}),
    )
    conversation["booking_active"] = False
    return conversation


def process_booking_flow(
    conversation_id: str,
    question: str,
    conversation: dict,
    history: list[dict] = None,
    user_id: str = None,
) -> str:
    """
    Drive the booking state machine for one user turn.
    """
    history = history or []

    last_assistant_message = None
    for msg in reversed(history):
        if msg["role"] == "assistant":
            last_assistant_message = msg["content"]
            break

    if detect_cancellation(question, last_assistant_message=last_assistant_message, user_id=user_id):
        reset_booking_state(conversation_id)
        clear_pending_question(conversation_id)
        return generate_booking_error(
            "The user cancelled the booking flow. Confirm that it has been cancelled and ask if there is anything else they need.",
            user_id=user_id,
        )

    event_types = get_event_type_names()
    if not event_types:
        return generate_booking_error(
            "Could not retrieve meeting types from Calendly API. Apologise to the user.",
            user_id=user_id,
        )

    booking_data = conversation.get("booking_data", {}) or _initial_booking_data()
    booking_before = dict(booking_data)
    current_step = conversation.get("booking_step")

    # Slot filling: extract on every message unless it's a pure continuation phrase.
    if not is_continuation_message(question):
        new_data = extract_booking_entities(
            question, event_types, last_assistant_message=last_assistant_message, user_id=user_id
        )
        booking_data = merge_booking_state(booking_data, new_data)
    else:
        new_data = {}

    # Persist merged state immediately so nothing is lost between turns.
    stage = compute_booking_stage(booking_data)
    update_booking_data(conversation_id, booking_data)
    update_booking_step(conversation_id, stage)
    update_booking_state(conversation_id, True, stage, booking_data)

    user_intent = detect_intent(
        question,
        booking_active=True,
        pending_question=conversation.get("pending_question"),
    )

    # Availability intelligence: use stored date when user asks about timings.
    if user_intent == "calendar" or (
        is_availability_query(question) and booking_data.get("date")
    ):
        user_intent = "calendar"

    if user_intent == "event_types":
        et_summary = get_event_types_summary()
        if et_summary:
            lines = []
            for i, et in enumerate(et_summary, 1):
                line = f"{i}. **{et['name']}** ({et['duration_minutes']} min)"
                if et.get("description"):
                    line += f" — {et['description']}"
                lines.append(line)
            et_block = "\n".join(lines)
            options = [et["name"] for et in et_summary]
        else:
            et_block = "\n".join(f"- {e}" for e in event_types)
            options = event_types

        set_pending_question(
            conversation_id,
            build_pending_question("event_type_selection", options=options),
        )
        prompt = f"""You are a friendly AI booking assistant.
The user is asking about available meeting types.
Here are all meeting types available to book from Calendly:
{et_block}

Present every meeting type above as a numbered list with its duration (and description if provided).
Ask the user which type they would like to book."""
        return _llm(prompt, user_id=user_id)

    if user_intent == "calendar":
        date_query = new_data.get("date") or booking_data.get("date")
        if not date_query:
            from services.datetime_parser import normalize_date

            date_query = normalize_date(question)

        if date_query:
            from datetime import datetime

            try:
                parsed_d = datetime.strptime(date_query, "%Y-%m-%d")
                friendly_date = parsed_d.strftime("%A, %B %d")
            except Exception:
                friendly_date = date_query

            target_event = booking_data.get("event_type") or (event_types[0] if event_types else "")
            slot_res = get_available_slots(target_event, date_query)
            if slot_res.get("slots"):
                slots_list = slot_res["slots"]
                numbered = "\n".join(f"  {i+1}. {s}" for i, s in enumerate(slots_list))

                booking_data["date"] = date_query
                booking_data["available_slots"] = slots_list
                booking_data["raw_slots"] = slot_res["raw_slots"]
                booking_data["slots_date"] = date_query
                update_booking_data(conversation_id, booking_data)
                update_booking_step(conversation_id, "selecting_slot")
                set_pending_question(
                    conversation_id,
                    build_pending_question("slot_selection", options=slots_list),
                )

                prompt = f"""You are a friendly AI booking assistant.
The user is asking about availability on {friendly_date} for a "{target_event}" meeting.
Calendly shows these available time slots (IST):
{numbered}

List every slot above with its number.
Ask the user which slot they would like to book (by number or time)."""
                return _llm(prompt, user_id=user_id)

            prompt = f"""You are a friendly AI booking assistant.
The user asked about availability on {friendly_date} for a "{target_event}" meeting.
Calendly shows no available slots on that date.
Apologise conversationally and ask them to pick a different date."""
            return _llm(prompt, user_id=user_id)

        prompt = """You are a friendly AI booking assistant.
The user is asking about your calendar availability but did not mention a specific date.
Ask them conversationally which date they would like to check."""
        return _llm(prompt, user_id=user_id)

    if booking_data.get("event_type") and not booking_data.get("event_type_uri"):
        uri = get_event_type_uri(booking_data["event_type"])
        if uri:
            booking_data["event_type_uri"] = uri
        else:
            booking_data["event_type"] = None

    if booking_data.get("date"):
        date_str = booking_data["date"]

        if is_past_date(date_str):
            booking_data["date"] = None
            booking_data["available_slots"] = []
            booking_data["raw_slots"] = []
            booking_data["slots_date"] = None
            booking_data["time"] = None
            booking_data["raw_time"] = None
            update_booking_data(conversation_id, booking_data)
            update_booking_step(conversation_id, "collecting_date")
            return generate_booking_error(
                f"The date provided ({date_str}) is in the past. Ask the user to select a future date.",
                user_id=user_id,
            )

        if not booking_data.get("available_slots") or booking_data.get("slots_date") != date_str:
            slot_res = get_available_slots(booking_data["event_type"] or "", date_str)
            if slot_res.get("error") == "no_slots":
                booking_data["date"] = None
                booking_data["available_slots"] = []
                booking_data["raw_slots"] = []
                booking_data["slots_date"] = None
                booking_data["time"] = None
                booking_data["raw_time"] = None
                update_booking_data(conversation_id, booking_data)
                update_booking_step(conversation_id, "collecting_date")
                return generate_booking_error(
                    f"There are no slots available on the date {date_str}. Ask the user to choose another date.",
                    user_id=user_id,
                )
            if slot_res.get("error"):
                booking_data["date"] = None
                update_booking_data(conversation_id, booking_data)
                update_booking_step(conversation_id, "collecting_date")
                return generate_booking_error(
                    f"There was an error checking availability for {date_str}. Ask the user to choose another date.",
                    user_id=user_id,
                )

            booking_data["available_slots"] = slot_res["slots"]
            booking_data["raw_slots"] = slot_res["raw_slots"]
            booking_data["slots_date"] = date_str

    if (
        current_step == "selecting_slot"
        or new_data.get("time")
        or new_data.get("time_period")
    ) and booking_data.get("available_slots"):
        resolve_input = new_data.get("time") or new_data.get("time_period") or question

        resolved = resolve_slot_selection(
            resolve_input,
            booking_data["available_slots"],
            user_id=user_id,
        )

        if resolved:
            booking_data["needs_time_clarification"] = False
            booking_data["time"] = resolved
            booking_data["raw_time"] = get_raw_slot_time(
                booking_data["raw_slots"],
                resolved,
            )
            clear_pending_question(conversation_id)
            update_booking_data(conversation_id, booking_data)
        else:
            filtered_slots = filter_slots_by_period(
                resolve_input,
                booking_data["available_slots"],
                user_id=user_id,
            )

            if filtered_slots:
                if len(filtered_slots) == 1:
                    booking_data["time"] = filtered_slots[0]
                    booking_data["raw_time"] = get_raw_slot_time(
                        booking_data["raw_slots"],
                        filtered_slots[0],
                    )
                    booking_data["needs_time_clarification"] = False
                    clear_pending_question(conversation_id)
                    update_booking_data(conversation_id, booking_data)
                else:
                    booking_data["available_slots"] = filtered_slots
                    new_raw_slots = []
                    for slot in filtered_slots:
                        raw_s = get_raw_slot_time(booking_data["raw_slots"], slot)
                        if raw_s:
                            new_raw_slots.append(raw_s)
                    booking_data["raw_slots"] = new_raw_slots
                    booking_data["needs_time_clarification"] = True
                    update_booking_data(conversation_id, booking_data)
                    set_pending_question(
                        conversation_id,
                        build_pending_question("slot_selection", options=filtered_slots),
                    )

                    slots_text = "\n".join(f"• {slot}" for slot in filtered_slots)
                    period_prompt = f"""You are a helpful booking assistant.
The user is selecting a time slot. They specified: "{resolve_input}"
Here are the filtered available slots matching their request:
{slots_text}

Respond friendly, acknowledging their requested time period/preference and listing the filtered slots exactly as shown above.
Ask them to choose a specific time from this filtered list to continue.
Do not mention any slots that are not in the filtered list."""
                    return _llm(period_prompt, user_id=user_id)
            else:
                booking_data["time"] = None
                booking_data["raw_time"] = None
                booking_data["needs_time_clarification"] = False
                update_booking_data(conversation_id, booking_data)

    if current_step == "confirming":
        conf = detect_confirmation(question, user_id=user_id)
        if conf is True:
            event_type = booking_data.get("event_type")
            event_type_uri = booking_data.get("event_type_uri")
            date_str = booking_data.get("date")
            time_str = booking_data.get("time")
            name = booking_data.get("name")
            email = booking_data.get("email")
            available_slots = booking_data.get("available_slots", [])

            if (
                not event_type
                or not event_type_uri
                or not date_str
                or not time_str
                or not name
                or not email
                or (available_slots and time_str not in available_slots)
            ):
                booking_data["time"] = None
                booking_data["raw_time"] = None
                booking_data["needs_time_clarification"] = False
                update_booking_data(conversation_id, booking_data)
                update_booking_step(conversation_id, "selecting_slot")
                return generate_booking_error(
                    "Booking details are missing or invalid. Let's make sure we have everything correct. Could you please specify the exact time slot you prefer?",
                    user_id=user_id,
                )

            link_res = create_scheduling_link(booking_data["event_type_uri"])
            if link_res.get("error"):
                return generate_booking_error(
                    "Unable to generate the booking link. Apologise to the user and suggest trying again.",
                    user_id=user_id,
                )
            booking_url = link_res["booking_url"]
            success_reply = generate_success_message(booking_data, booking_url, user_id=user_id)
            reset_booking_state(conversation_id)
            clear_pending_question(conversation_id)
            return success_reply

        if conf is False:
            reset_booking_state(conversation_id)
            clear_pending_question(conversation_id)
            return generate_booking_error(
                "The user cancelled the booking confirmation. Confirm the cancellation to the user.",
                user_id=user_id,
            )

    missing_fields = get_missing_booking_fields(booking_data)

    log_agent_transition(
        question=question,
        intent=user_intent,
        active_flow="booking",
        booking_before=booking_before,
        booking_after=booking_data,
        extracted_fields=new_data,
        missing_fields=missing_fields,
        route="booking_flow",
    )

    if missing_fields:
        next_step = missing_fields[0]
        step_mapping = {
            "event_type": "selecting_event_type",
            "date": "collecting_date",
            "time": "selecting_slot",
            "name": "collecting_name",
            "email": "collecting_email",
        }
        update_booking_step(conversation_id, step_mapping[next_step])

        if next_step == "time":
            set_pending_question(
                conversation_id,
                build_pending_question(
                    "slot_selection",
                    options=booking_data["available_slots"],
                ),
            )
            return generate_slot_prompt(
                booking_data["available_slots"],
                booking_data["date"],
                booking_data["event_type"],
                user_id=user_id,
            )

        if next_step == "event_type":
            et_summary = get_event_types_summary()
            if et_summary:
                lines = []
                for i, et in enumerate(et_summary, 1):
                    line = f"{i}. **{et['name']}** ({et['duration_minutes']} min)"
                    if et.get("description"):
                        line += f" — {et['description']}"
                    lines.append(line)
                et_block = "\n".join(lines)
                options = [et["name"] for et in et_summary]
            else:
                et_block = "\n".join(f"- {e}" for e in event_types)
                options = event_types

            set_pending_question(
                conversation_id,
                build_pending_question("event_type_selection", options=options),
            )
            prompt = f"""You are a friendly AI booking assistant.
The user wants to book a meeting. You need to know which type of meeting they prefer.
Here are all available meeting types from Calendly:
{et_block}

Present every meeting type as a numbered list with its duration (and description if provided).
Ask the user which type they would like to book."""
            return _llm(prompt, user_id=user_id)

        if next_step == "date":
            from datetime import datetime
            from zoneinfo import ZoneInfo

            today_str = datetime.now(ZoneInfo("Asia/Kolkata")).strftime("%Y-%m-%d")
            avail_res = get_available_slots_range(
                booking_data["event_type"], today_str, days_count=7
            )

            if avail_res.get("error") or not avail_res.get("availability"):
                return generate_booking_question(
                    booking_data, missing_fields, event_types, user_id=user_id
                )

            avail_dict = avail_res["availability"]
            dates_block_lines = []
            for d_str, slots in sorted(avail_dict.items()):
                parsed_d = datetime.strptime(d_str, "%Y-%m-%d")
                header = f"📅 {parsed_d.strftime('%A, %B %d')}:"
                slot_items = "  " + " | ".join(slots)
                dates_block_lines.append(f"{header}\n{slot_items}")
            dates_block = "\n".join(dates_block_lines)

            set_pending_question(
                conversation_id,
                build_pending_question("date_selection"),
            )
            prompt = f"""You are a friendly AI booking assistant.
The user wants to book a "{booking_data['event_type']}".
Here is the live slot availability for the next 7 days (all times in IST):

{dates_block}

Show every day and its available slots to the user exactly as listed above.
Ask them which date and time slot works best for them.
Do not omit, summarise or merge any dates or slots."""
            return _llm(prompt, user_id=user_id)

        if next_step == "name":
            set_pending_question(
                conversation_id,
                build_pending_question("name_collection"),
            )
            collected = _format_collected_summary(booking_data)
            return _llm(
                f"You are a friendly booking assistant. The booking already has:\n{collected}\n"
                "Ask only for the user's full name. Do not re-ask for information already collected.",
                user_id=user_id,
            )

        if next_step == "email":
            set_pending_question(
                conversation_id,
                build_pending_question("email_collection"),
            )
            collected = _format_collected_summary(booking_data)
            return _llm(
                f"You are a friendly booking assistant. The booking already has:\n{collected}\n"
                "Ask only for the user's email address. Do not re-ask for information already collected.",
                user_id=user_id,
            )

    update_booking_data(conversation_id, booking_data)
    update_booking_step(conversation_id, "confirming")
    set_pending_question(
        conversation_id,
        build_pending_question(
            "booking_confirmation",
            expected_answers=["yes", "no", "confirm", "cancel"],
        ),
    )
    return generate_confirmation_message(booking_data, user_id=user_id)


def chat(conversation_id: str | None, question: str, user_id: str) -> dict:
    """
    Process one user turn and return the assistant's response.

    Intent is always evaluated on the latest user message before booking logic.
    """
    conversation_id = get_or_create_conversation(conversation_id, user_id)
    save_message(conversation_id, "user", question)

    conversation = get_conversation(conversation_id)
    if conversation and not conversation.get("title"):
        set_conversation_title(conversation_id, question)

    history = get_conversation_history(conversation_id, limit=10)
    pending_question = conversation.get("pending_question")

    intent = detect_intent(
        question,
        booking_active=conversation.get("booking_active", False),
        pending_question=pending_question,
        email_active=conversation.get("email_active", False),
    )
    _log_chat_route(question, intent, "chat_entry")

    pending_answer = None
    if pending_question and intent not in INTERRUPT_INTENTS:
        pending_answer = _handle_pending_question_turn(
            conversation_id,
            question,
            conversation,
            history,
            user_id,
            pending_question,
        )

    if pending_answer is not None:
        return _finalize_response(
            conversation_id,
            pending_answer,
            question=question,
            intent=intent,
            conversation=get_conversation(conversation_id) or conversation,
            route_selected="pending_question",
            response_source="pending_question_resolver",
        )

    if conversation.get("pending_resume_prompt"):
        resume_answer = _handle_resume_choice(
            conversation_id, question, conversation, history, user_id
        )
        if resume_answer is not None:
            return _finalize_response(
                conversation_id,
                resume_answer,
                question=question,
                intent=intent,
                conversation=get_conversation(conversation_id) or conversation,
                route_selected="resume_booking",
                response_source="resume_choice",
            )

        if (
            intent not in DOCUMENT_INTENTS
            and intent not in CONVERSATIONAL_INTENTS
            and intent not in TOOL_INTENTS
            and intent not in EMAIL_INTENTS
            and intent != "general_query"
        ):
            answer = _generate_resume_prompt(conversation, user_id=user_id)
            prompt_key = "resume_booking_prompt"
            if is_duplicate_response(conversation_id, answer, prompt_key=prompt_key):
                answer = "Please reply with 1 to continue your previous booking or 2 to start a new one."
            return _finalize_response(
                conversation_id,
                answer,
                question=question,
                intent=intent,
                conversation=conversation,
                route_selected="resume_booking",
                response_source="resume_prompt",
                prompt_key=prompt_key,
            )

    if intent in CONVERSATIONAL_INTENTS:
        from services.llm_service import generate_conversational_response

        answer = generate_conversational_response(intent, question, user_id=user_id)
        return _finalize_response(
            conversation_id,
            answer,
            question=question,
            intent=intent,
            conversation=conversation,
            route_selected="conversational",
            response_source="conversational_response",
        )

    if intent == "booking_cancel":
        reset_booking_state(conversation_id)
        clear_pending_question(conversation_id)
        answer = generate_booking_error(
            "The user cancelled the booking flow. Confirm that it has been cancelled and ask if there is anything else they need.",
            user_id=user_id,
        )
        return _finalize_response(
            conversation_id,
            answer,
            question=question,
            intent=intent,
            conversation=conversation,
            route_selected="booking_cancel",
            response_source="booking_cancel",
        )

    if intent == "email_cancel":
        reset_email_state(conversation_id)
        clear_pending_question(conversation_id)
        answer = "Okay, I've cancelled the email. Let me know if you'd like to send one later."
        return _finalize_response(
            conversation_id,
            answer,
            question=question,
            intent=intent,
            conversation=conversation,
            route_selected="email_cancel",
            response_source="email_cancel",
        )

    if intent in EMAIL_INTENTS or conversation.get("email_active"):
        if conversation.get("booking_active"):
            suspend_booking_state(
                conversation_id,
                conversation.get("booking_step"),
                conversation.get("booking_data", {}),
            )
        if not conversation.get("email_active"):
            _activate_email(conversation_id)
        conversation = get_conversation(conversation_id)
        answer = process_email_flow(
            conversation_id, question, conversation, history=history, user_id=user_id
        )
        return _finalize_response(
            conversation_id,
            answer,
            question=question,
            intent=intent,
            conversation=get_conversation(conversation_id) or conversation,
            route_selected="email_flow",
            response_source="email_flow",
        )

    if intent in TOOL_INTENTS:
        answer = _route_tool_query(
            conversation_id, question, conversation, history, user_id, intent
        )
        return _finalize_response(
            conversation_id,
            answer,
            question=question,
            intent=intent,
            conversation=get_conversation(conversation_id) or conversation,
            route_selected=intent,
            response_source=f"langgraph_{intent}",
        )

    if intent in DOCUMENT_INTENTS:
        answer = _route_document_query(
            conversation_id, question, conversation, history, user_id, intent
        )
        return _finalize_response(
            conversation_id,
            answer,
            question=question,
            intent=intent,
            conversation=get_conversation(conversation_id) or conversation,
            route_selected="document_query",
            response_source="langgraph_knowledge",
        )

    if intent == "general_query":
        answer = _route_document_query(
            conversation_id, question, conversation, history, user_id, intent
        )
        return _finalize_response(
            conversation_id,
            answer,
            question=question,
            intent=intent,
            conversation=get_conversation(conversation_id) or conversation,
            route_selected="general_query",
            response_source="langgraph_knowledge",
        )

    if intent == "booking_continue":
        if conversation.get("suspended_booking"):
            if resume_booking_state(conversation_id):
                conversation = get_conversation(conversation_id)
                answer = process_booking_flow(
                    conversation_id, question, conversation, history=history, user_id=user_id
                )
                return _finalize_response(
                    conversation_id,
                    answer,
                    question=question,
                    intent=intent,
                    conversation=conversation,
                    route_selected="booking_continue",
                    response_source="booking_flow",
                )
            _set_resume_pending_question(conversation_id)
            answer = _generate_resume_prompt(conversation, user_id=user_id)
            return _finalize_response(
                conversation_id,
                answer,
                question=question,
                intent=intent,
                conversation=conversation,
                route_selected="booking_continue",
                response_source="resume_prompt",
                prompt_key="resume_booking_prompt",
            )

        if conversation.get("booking_active"):
            answer = process_booking_flow(
                conversation_id, question, conversation, history=history, user_id=user_id
            )
            return _finalize_response(
                conversation_id,
                answer,
                question=question,
                intent=intent,
                conversation=conversation,
                route_selected="booking_continue",
                response_source="booking_flow",
            )

    conversation = _maybe_suspend_active_booking(conversation_id, conversation, intent)

    if intent in BOOKING_INTENTS or conversation.get("booking_active"):
        if not conversation.get("booking_active"):
            if conversation.get("suspended_booking") and intent == "booking_start":
                _set_resume_pending_question(conversation_id)
                answer = _generate_resume_prompt(conversation, user_id=user_id)
                return _finalize_response(
                    conversation_id,
                    answer,
                    question=question,
                    intent=intent,
                    conversation=conversation,
                    route_selected="booking_resume_prompt",
                    response_source="resume_prompt",
                    prompt_key="resume_booking_prompt",
                )
            _activate_booking(conversation_id)

        conversation = get_conversation(conversation_id)
        answer = process_booking_flow(
            conversation_id, question, conversation, history=history, user_id=user_id
        )
        return _finalize_response(
            conversation_id,
            answer,
            question=question,
            intent=intent,
            conversation=conversation,
            route_selected="booking_flow",
            response_source="booking_flow",
        )

    result = _invoke_graph(
        question,
        user_id,
        history,
        intent=intent,
        route_label="langgraph_fallback",
    )
    answer = result.get("answer", "No answer found")

    if result.get("route") == "booking":
        if conversation.get("suspended_booking"):
            _set_resume_pending_question(conversation_id)
            answer = _generate_resume_prompt(conversation, user_id=user_id)
            return _finalize_response(
                conversation_id,
                answer,
                question=question,
                intent=intent,
                conversation=conversation,
                route_selected="booking_resume_prompt",
                response_source="resume_prompt",
                prompt_key="resume_booking_prompt",
            )

        _activate_booking(conversation_id)
        conversation = get_conversation(conversation_id)
        answer = process_booking_flow(
            conversation_id, question, conversation, history=history, user_id=user_id
        )

    return _finalize_response(
        conversation_id,
        answer,
        question=question,
        intent=intent,
        conversation=get_conversation(conversation_id) or conversation,
        route_selected=result.get("route", "langgraph"),
        response_source="langgraph",
    )
