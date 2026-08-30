import os
from typing import Any

import requests
import streamlit as st
from dotenv import load_dotenv


# ============================================================
# ENVIRONMENT
# ============================================================

load_dotenv()

API_URL = os.getenv(
    "BA_API_URL",
    "http://localhost:8000",
).strip().rstrip("/")


# ============================================================
# PAGE CONFIG
# ============================================================

st.set_page_config(
    page_title="BA Support System",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)


# ============================================================
# CSS
# ============================================================

st.markdown(
    """
    <style>

    .main-title {
        font-size: 32px;
        font-weight: 700;
        margin-bottom: 4px;
    }

    .sub-title {
        color: #777;
        margin-bottom: 20px;
    }

    .ticket-card {
        padding: 16px;
        border-radius: 12px;
        border: 1px solid #ff4b4b;
        background: #fff5f5;
        margin: 10px 0;
    }

    .l1-card {
        padding: 12px 16px;
        border-radius: 10px;
        border: 1px solid #21a366;
        background: #f3fff7;
        margin: 10px 0;
    }

    .l2-card {
        padding: 12px 16px;
        border-radius: 10px;
        border: 1px solid #4c78dd;
        background: #f4f7ff;
        margin: 10px 0;
    }

    .confirmation-card {
        padding: 16px;
        border-radius: 12px;
        border: 1px solid #e6a700;
        background: #fffaf0;
        margin: 10px 0;
    }

    .guardrail-card {
        padding: 12px 16px;
        border-radius: 10px;
        border: 1px solid #999;
        background: #f7f7f7;
        margin: 10px 0;
    }

    .conversation-card {
        padding: 14px;
        border-radius: 10px;
        border: 1px solid #ddd;
        margin: 8px 0;
    }

    </style>
    """,
    unsafe_allow_html=True,
)


# ============================================================
# API HELPERS
# ============================================================

def api_get(
    path: str,
    **kwargs: Any,
):
    return requests.get(
        f"{API_URL}{path}",
        timeout=60,
        **kwargs,
    )


def api_post(
    path: str,
    **kwargs: Any,
):
    return requests.post(
        f"{API_URL}{path}",
        timeout=180,
        **kwargs,
    )


def api_patch(
    path: str,
    **kwargs: Any,
):
    return requests.patch(
        f"{API_URL}{path}",
        timeout=60,
        **kwargs,
    )


def api_delete(
    path: str,
    **kwargs: Any,
):
    return requests.delete(
        f"{API_URL}{path}",
        timeout=60,
        **kwargs,
    )


def safe_json(
    response: requests.Response,
) -> dict:
    try:
        data = response.json()

        if isinstance(data, dict):
            return data

        return {
            "data": data
        }

    except Exception:
        return {
            "detail": response.text
        }


# ============================================================
# SESSION STATE
# ============================================================

DEFAULT_PAGE = "💬 Support Chat"

if "logged_in" not in st.session_state:
    st.session_state.logged_in = False

if "user" not in st.session_state:
    st.session_state.user = None

if "page" not in st.session_state:
    st.session_state.page = DEFAULT_PAGE

if "conversation_id" not in st.session_state:
    st.session_state.conversation_id = None

if "messages" not in st.session_state:
    st.session_state.messages = []

if "pending_confirmation" not in st.session_state:
    st.session_state.pending_confirmation = None


# ============================================================
# SESSION RESET HELPERS
# ============================================================

def logout() -> None:

    st.session_state.logged_in = False
    st.session_state.user = None
    st.session_state.page = DEFAULT_PAGE
    st.session_state.conversation_id = None
    st.session_state.messages = []
    st.session_state.pending_confirmation = None


def reset_current_chat() -> None:

    st.session_state.conversation_id = None
    st.session_state.messages = []
    st.session_state.pending_confirmation = None


# ============================================================
# LOGIN
# ============================================================

def render_login() -> None:

    st.markdown(
        '<div class="main-title">🛡️ BA Support System</div>',
        unsafe_allow_html=True,
    )

    st.markdown(
        '<div class="sub-title">'
        "Business Application Support Platform"
        "</div>",
        unsafe_allow_html=True,
    )

    st.divider()

    login_tab, register_tab = st.tabs(
        [
            "🔐 Login",
            "📝 Create Account",
        ]
    )

    # ========================================================
    # LOGIN
    # ========================================================

    with login_tab:

        st.subheader("Sign in")

        username = st.text_input(
            "Username",
            key="login_username",
        )

        password = st.text_input(
            "Password",
            type="password",
            key="login_password",
        )

        if st.button(
            "Login",
            type="primary",
            width="stretch",
        ):

            if not username.strip():
                st.error("Username is required.")
                return

            if not password:
                st.error("Password is required.")
                return

            try:

                response = api_post(
                    "/auth/login",
                    json={
                        "username": username.strip(),
                        "password": password,
                    },
                )

                data = safe_json(response)

                if response.ok:

                    user = data.get("user")

                    if not user:
                        st.error(
                            "Login succeeded but no user was returned."
                        )
                        return

                    st.session_state.logged_in = True
                    st.session_state.user = user
                    st.session_state.page = DEFAULT_PAGE
                    st.session_state.conversation_id = None
                    st.session_state.messages = []
                    st.session_state.pending_confirmation = None

                    st.rerun()

                else:

                    st.error(
                        data.get(
                            "detail",
                            "Invalid username or password.",
                        )
                    )

            except requests.RequestException as exc:

                st.error(
                    f"FastAPI is unavailable: {exc}"
                )

    # ========================================================
    # REGISTER
    # ========================================================

    with register_tab:

        st.subheader("Create account")

        st.caption(
            "Public registration creates a USER account."
        )

        register_username = st.text_input(
            "Username",
            key="register_username",
        )

        register_password = st.text_input(
            "Password",
            type="password",
            key="register_password",
        )

        register_confirm = st.text_input(
            "Confirm password",
            type="password",
            key="register_confirm",
        )

        if st.button(
            "Create Account",
            width="stretch",
        ):

            if not register_username.strip():
                st.error("Username is required.")
                return

            if not register_password:
                st.error("Password is required.")
                return

            if register_password != register_confirm:
                st.error("Passwords do not match.")
                return

            try:

                response = api_post(
                    "/auth/register",
                    json={
                        "username":
                            register_username.strip(),
                        "password":
                            register_password,
                    },
                )

                data = safe_json(response)

                if response.ok:

                    st.success(
                        "Account created successfully. "
                        "You can now log in."
                    )

                else:

                    st.error(
                        data.get(
                            "detail",
                            "Registration failed.",
                        )
                    )

            except requests.RequestException as exc:

                st.error(
                    f"FastAPI is unavailable: {exc}"
                )


# ============================================================
# LOGIN GATE
# ============================================================

if not st.session_state.logged_in:

    render_login()

    st.stop()


# ============================================================
# CURRENT USER
# ============================================================

user = st.session_state.user

user_id = int(
    user["id"]
)

username = user.get(
    "username",
    "User",
)

role = str(
    user.get(
        "role",
        "USER",
    )
).upper()


# ============================================================
# NAVIGATION
# ============================================================

if role == "USER":

    navigation = [
        "💬 Support Chat",
        "🕘 My Conversations",
        "🎫 My Tickets",
        "📚 Knowledge Base",
    ]

elif role == "SUPPORT":

    navigation = [
        "💬 Support Chat",
        "🎫 Support Tickets",
        "📚 Knowledge Base",
    ]

elif role == "ADMIN":

    navigation = [
        "📊 Dashboard",
        "💬 Support Chat",
        "🎫 Tickets",
        "👥 Users",
        "🕘 Conversations",
        "📚 Knowledge Base",
    ]

else:

    st.error("Unsupported account role.")
    st.stop()


if st.session_state.page not in navigation:
    st.session_state.page = navigation[0]


# ============================================================
# SIDEBAR
# ============================================================

with st.sidebar:

    st.title("🛡️ BA Support")

    st.caption(
        f"User: **{username}**"
    )

    st.caption(
        f"Role: **{role}**"
    )

    st.divider()

    st.session_state.page = st.radio(
        "Navigation",
        navigation,
        index=navigation.index(
            st.session_state.page
        ),
    )

    st.divider()

    st.subheader("System Status")

    # --------------------------------------------------------
    # Health
    # --------------------------------------------------------

    try:

        response = api_get("/health")

        if response.ok:
            st.success("🟢 API Online")
        else:
            st.error("🔴 API Error")

    except requests.RequestException:
        st.error("🔴 API Offline")

    # --------------------------------------------------------
    # Statistics
    # --------------------------------------------------------

    try:

        response = api_get("/stats")

        if response.ok:

            stats = safe_json(response)

            st.caption(
                f"Users: {stats.get('users', 0)}"
            )

            st.caption(
                f"Conversations: "
                f"{stats.get('chat_sessions', 0)}"
            )

            st.caption(
                f"Support cases: "
                f"{stats.get('support_cases', 0)}"
            )

            st.caption(
                f"Open tickets: "
                f"{stats.get('open_incidents', 0)}"
            )

            st.caption(
                f"Learned cases: "
                f"{stats.get('learned_cases', 0)}"
            )

    except requests.RequestException:
        pass

    st.divider()

    if st.button(
        "🚪 Logout",
        width="stretch",
    ):

        logout()
        st.rerun()


# ============================================================
# CONVERSATION FUNCTIONS
# ============================================================

def create_conversation() -> bool:

    try:

        response = api_post(
            "/conversations",
            json={
                "user_id": user_id,
                "title": "New Chat",
            },
        )

        data = safe_json(response)

        if not response.ok:

            st.error(
                data.get(
                    "detail",
                    "Unable to create conversation.",
                )
            )

            return False

        conversation_id = data.get(
            "conversation_id"
        )

        if conversation_id is None:

            conversation = data.get(
                "conversation"
            )

            if conversation:
                conversation_id = conversation.get(
                    "id"
                )

        if conversation_id is None:

            st.error(
                "Backend did not return a conversation ID."
            )

            return False

        st.session_state.conversation_id = int(
            conversation_id
        )

        st.session_state.messages = []

        st.session_state.pending_confirmation = None

        return True

    except requests.RequestException as exc:

        st.error(
            f"Unable to create conversation: {exc}"
        )

        return False


def load_conversation(
    conversation_id: int,
) -> bool:

    try:

        response = api_get(
            f"/conversations/"
            f"{conversation_id}/messages",
            params={
                "user_id": user_id
            },
        )

        data = safe_json(response)

        if not response.ok:

            st.error(
                data.get(
                    "detail",
                    "Unable to load conversation.",
                )
            )

            return False

        st.session_state.conversation_id = int(
            conversation_id
        )

        st.session_state.messages = data.get(
            "messages",
            [],
        )

        st.session_state.pending_confirmation = None

        return True

    except requests.RequestException as exc:

        st.error(
            f"Unable to load conversation: {exc}"
        )

        return False


def get_conversations() -> list[dict]:

    try:

        response = api_get(
            f"/conversations/user/{user_id}"
        )

        data = safe_json(response)

        if not response.ok:

            st.error(
                data.get(
                    "detail",
                    "Unable to load conversations.",
                )
            )

            return []

        return data.get(
            "conversations",
            [],
        )

    except requests.RequestException as exc:

        st.error(
            f"Unable to load conversations: {exc}"
        )

        return []


def send_message(
    query: str,
    confirmed_agent: str | None = None,
) -> dict | None:

    query = query.strip()

    if not query:
        return None

    conversation_id = (
        st.session_state.conversation_id
    )

    if conversation_id is None:

        if not create_conversation():
            return None

        conversation_id = (
            st.session_state.conversation_id
        )

    try:

        payload = {
            "user_id": user_id,
            "query": query,
        }

        if confirmed_agent:
            payload["confirmed_agent"] = confirmed_agent

        response = api_post(
            f"/conversations/"
            f"{conversation_id}/messages",
            json=payload,
        )

        data = safe_json(response)

        if not response.ok:

            st.error(
                data.get(
                    "detail",
                    "Support request failed.",
                )
            )

            return None

        return data

    except requests.RequestException as exc:

        st.error(
            f"FastAPI is unavailable: {exc}"
        )

        return None


# ============================================================
# NORMALIZE DATABASE MESSAGE
# ============================================================

def normalize_message(
    message: dict,
) -> dict:

    role_name = message.get(
        "role",
        "assistant",
    )

    if role_name not in {
        "user",
        "assistant",
        "system",
    }:

        role_name = "assistant"

    metadata = message.get(
        "metadata",
        {},
    )

    if isinstance(
        metadata,
        str,
    ):

        try:
            import json

            metadata = json.loads(metadata)
        except Exception:
            metadata = {}

    if not isinstance(
        metadata,
        dict,
    ):

        metadata = {}

    return {
        "role": role_name,
        "content": message.get(
            "content",
            "",
        ),
        "level": message.get(
            "level"
        ),
        "route": message.get(
            "route",
            [],
        ),
        "metadata": metadata,
    }


# ============================================================
# RENDER MESSAGE
# ============================================================

def render_message(
    message: dict,
) -> None:

    message = normalize_message(
        message
    )

    role_name = message["role"]
    content = message["content"]
    level = message.get("level")
    route = message.get("route", [])
    metadata = message.get("metadata", {})

    with st.chat_message(
        role_name
    ):

        if content:
            st.markdown(
                content
            )

        # ----------------------------------------------------
        # L1
        # ----------------------------------------------------

        if level == "L1":

            st.markdown(
                """
                <div class="l1-card">
                🟢 <b>L1 Resolution</b><br>
                Answered from the Knowledge Base.
                </div>
                """,
                unsafe_allow_html=True,
            )

        # ----------------------------------------------------
        # L2
        # ----------------------------------------------------

        elif level == "L2":

            agents = (
                ", ".join(route)
                if route
                else "AI support agents"
            )

            st.markdown(
                f"""
                <div class="l2-card">
                🤖 <b>L2 AI Resolution</b><br>
                Investigated by: <b>{agents}</b>
                </div>
                """,
                unsafe_allow_html=True,
            )

        # ----------------------------------------------------
        # L3
        # ----------------------------------------------------

        elif level == "L3":

            incident_id = metadata.get(
                "incident_id"
            )

            if incident_id:

                st.markdown(
                    f"""
                    <div class="ticket-card">

                    🚨 <b>Human Support Ticket</b><br><br>

                    <b>Ticket:</b> #{incident_id}<br>
                    <b>Status:</b> OPEN<br>
                    <b>Priority:</b> HIGH

                    </div>
                    """,
                    unsafe_allow_html=True,
                )

        # ----------------------------------------------------
        # CONFIRMATION
        # ----------------------------------------------------

        elif level == "CONFIRMATION_REQUIRED":

            confirmation = metadata.get(
                "confirmation",
                {},
            )

            if confirmation:

                st.markdown(
                    f"""
                    <div class="confirmation-card">

                    🤖 <b>Agent Confirmation Required</b><br><br>

                    {confirmation.get(
                        "question",
                        "Please confirm the suggested support agent."
                    )}

                    </div>
                    """,
                    unsafe_allow_html=True,
                )

        # ----------------------------------------------------
        # CONVERSATION
        # ----------------------------------------------------

        elif level == "CONVERSATION":

            pass

        # ----------------------------------------------------
        # GUARDRAIL
        # ----------------------------------------------------

        elif level == "GUARDRAIL":

            st.markdown(
                """
                <div class="guardrail-card">

                🛡️ <b>Outside Supported Domain</b><br>

                This request is outside the supported
                BA Support System domain.

                </div>
                """,
                unsafe_allow_html=True,
            )


# ============================================================
# SUPPORT CHAT
# ============================================================

if st.session_state.page == "💬 Support Chat":

    st.markdown(
        '<div class="main-title">💬 Support Assistant</div>',
        unsafe_allow_html=True,
    )

    st.markdown(
        '<div class="sub-title">'
        "Ask naturally. Your conversation is stored "
        "in SQLite and can be reopened later."
        "</div>",
        unsafe_allow_html=True,
    )

    # --------------------------------------------------------
    # Chat toolbar
    # --------------------------------------------------------

    c1, c2 = st.columns(
        [
            4,
            1,
        ]
    )

    with c1:

        if st.session_state.conversation_id:

            st.caption(
                "Current conversation: "
                f"#{st.session_state.conversation_id}"
            )

    with c2:

        if st.button(
            "＋ New Chat",
            width="stretch",
        ):

            if create_conversation():
                st.rerun()

    st.divider()

    # --------------------------------------------------------
    # Create initial conversation
    # --------------------------------------------------------

    if st.session_state.conversation_id is None:

        if create_conversation():
            st.rerun()

    # --------------------------------------------------------
    # Display stored conversation
    # --------------------------------------------------------

    for message in st.session_state.messages:

        render_message(
            message
        )

    # --------------------------------------------------------
    # Chat input
    # --------------------------------------------------------

    query = st.chat_input(
        "Describe your support issue..."
    )

    if query:

        normalized_query = query.strip().lower()

        # ====================================================
        # HANDLE CONFIRMATION IN CHAT
        # ====================================================

        pending = (
            st.session_state.pending_confirmation
        )

        if (
            pending
            and normalized_query
            in {
                "yes",
                "yeah",
                "yep",
                "yup",
                "ok",
                "okay",
                "sure",
                "continue",
                "go ahead",
                "correct",
                "right",
            }
        ):

            original_query = pending.get(
                "query",
                "",
            )

            agent = pending.get(
                "agent"
            )

            result = send_message(
                original_query,
                confirmed_agent=agent,
            )

            if result:

                # Backend conversation already stores
                # the original query + assistant answer.
                #
                # Reload from SQLite instead of appending
                # duplicate messages locally.

                load_conversation(
                    st.session_state.conversation_id
                )

                st.session_state.pending_confirmation = None

                st.rerun()

        else:

            # =================================================
            # SEND NORMAL MESSAGE
            # =================================================

            with st.chat_message(
                "user"
            ):

                st.markdown(
                    query
                )

            with st.chat_message(
                "assistant"
            ):

                with st.spinner(
                    "🤖 Investigating..."
                ):

                    result = send_message(
                        query
                    )

                    if result is None:
                        st.stop()

                    answer = result.get(
                        "answer",
                        "",
                    )

                    level = result.get(
                        "level",
                        "UNKNOWN",
                    )

                    route = result.get(
                        "route",
                        [],
                    )

                    if answer:

                        st.markdown(
                            answer
                        )

                    # ------------------------------------------------
                    # L1
                    # ------------------------------------------------

                    if level == "L1":

                        st.success(
                            "🟢 Resolved by L1 Knowledge Base"
                        )

                    # ------------------------------------------------
                    # L2
                    # ------------------------------------------------

                    elif level == "L2":

                        st.success(
                            "🤖 Resolved by L2 AI Support"
                        )

                        if route:

                            st.caption(
                                "Agents: "
                                + ", ".join(route)
                            )

                    # ------------------------------------------------
                    # L3
                    # ------------------------------------------------

                    elif level == "L3":

                        incident_id = result.get(
                            "incident_id"
                        )

                        if incident_id:

                            st.error(
                                f"🚨 Support ticket "
                                f"#{incident_id} created."
                            )

                    # ------------------------------------------------
                    # Confirmation
                    # ------------------------------------------------

                    elif level == "CONFIRMATION_REQUIRED":

                        confirmation = result.get(
                            "confirmation",
                            {},
                        )

                        if confirmation:

                            st.warning(
                                confirmation.get(
                                    "question",
                                    "Please confirm the suggested agent.",
                                )
                            )

                            st.session_state.pending_confirmation = {
                                "query":
                                    query,

                                "agent":
                                    confirmation.get(
                                        "agent"
                                    ),

                                "capability":
                                    confirmation.get(
                                        "capability"
                                    ),

                                "question":
                                    confirmation.get(
                                        "question"
                                    ),
                            }

                    # ------------------------------------------------
                    # Conversation
                    # ------------------------------------------------

                    elif level == "CONVERSATION":

                        pass

                    # ------------------------------------------------
                    # Guardrail
                    # ------------------------------------------------

                    elif level == "GUARDRAIL":

                        st.info(
                            "🛡️ This request is outside "
                            "the supported BA Support domain."
                        )

            # ----------------------------------------------------
            # IMPORTANT:
            #
            # Do not manually append the messages.
            #
            # Backend already saved:
            # user message
            # assistant message
            #
            # Reload the conversation from SQLite.
            # ----------------------------------------------------

            load_conversation(
                st.session_state.conversation_id
            )

            # ----------------------------------------------------
            # Store confirmation state if needed
            # ----------------------------------------------------

            if (
                result.get("level")
                == "CONFIRMATION_REQUIRED"
            ):

                confirmation = result.get(
                    "confirmation",
                    {},
                )

                if confirmation:

                    st.session_state.pending_confirmation = {
                        "query":
                            query,

                        "agent":
                            confirmation.get(
                                "agent"
                            ),

                        "capability":
                            confirmation.get(
                                "capability"
                            ),

                        "question":
                            confirmation.get(
                                "question"
                            ),
                    }

            st.rerun()


# ============================================================
# MY CONVERSATIONS
# ============================================================

elif st.session_state.page == "🕘 My Conversations":

    st.markdown(
        '<div class="main-title">🕘 My Conversations</div>',
        unsafe_allow_html=True,
    )

    st.markdown(
        '<div class="sub-title">'
        "All conversations are stored in SQLite."
        "</div>",
        unsafe_allow_html=True,
    )

    conversations = get_conversations()

    if not conversations:

        st.info(
            "No conversations found."
        )

        if st.button(
            "＋ Start New Chat",
            type="primary",
            width="stretch",
        ):

            if create_conversation():

                st.session_state.page = (
                    "💬 Support Chat"
                )

                st.rerun()

    else:

        for conversation in conversations:

            conversation_id = conversation.get(
                "id"
            )

            title = conversation.get(
                "title",
                "New Chat",
            )

            updated_at = conversation.get(
                "updated_at",
                "",
            )

            with st.container(
                border=True
            ):

                c1, c2, c3 = st.columns(
                    [
                        4,
                        2,
                        1,
                    ]
                )

                with c1:

                    st.write(
                        f"**{title}**"
                    )

                    st.caption(
                        f"Conversation #{conversation_id}"
                    )

                with c2:

                    st.caption(
                        f"Updated: {updated_at}"
                    )

                with c3:

                    if st.button(
                        "Open",
                        key=(
                            f"open_chat_"
                            f"{conversation_id}"
                        ),
                        width="stretch",
                    ):

                        if load_conversation(
                            int(
                                conversation_id
                            )
                        ):

                            st.session_state.page = (
                                "💬 Support Chat"
                            )

                            st.rerun()


# ============================================================
# USER TICKETS
# ============================================================

elif st.session_state.page == "🎫 My Tickets":

    st.markdown(
        '<div class="main-title">🎫 My Support Tickets</div>',
        unsafe_allow_html=True,
    )

    st.markdown(
        '<div class="sub-title">'
        "Tickets created when automated support "
        "cannot resolve an issue."
        "</div>",
        unsafe_allow_html=True,
    )

    status = st.selectbox(
        "Status",
        [
            "ALL",
            "OPEN",
            "RESOLVED",
        ],
        key="user_ticket_status",
    )

    try:

        response = api_get(
            f"/users/{user_id}/incidents",
            params={
                "status": status
            },
        )

        data = safe_json(
            response
        )

        if not response.ok:

            st.error(
                data.get(
                    "detail",
                    "Unable to load tickets.",
                )
            )

        else:

            incidents = data.get(
                "incidents",
                [],
            )

            if not incidents:

                st.info(
                    "No tickets found."
                )

            else:

                for incident in incidents:

                    incident_id = incident.get(
                        "id"
                    )

                    incident_status = incident.get(
                        "status",
                        "UNKNOWN",
                    )

                    severity = incident.get(
                        "severity",
                        "UNKNOWN",
                    )

                    with st.expander(
                        f"🎫 #{incident_id} — "
                        f"{incident_status} — "
                        f"{severity}"
                    ):

                        c1, c2, c3 = st.columns(
                            3
                        )

                        c1.metric(
                            "Ticket",
                            f"#{incident_id}",
                        )

                        c2.metric(
                            "Priority",
                            severity,
                        )

                        c3.metric(
                            "Status",
                            incident_status,
                        )

                        st.divider()

                        st.subheader(
                            "Issue"
                        )

                        st.write(
                            incident.get(
                                "query",
                                "",
                            )
                        )

                        st.subheader(
                            "AI Agents"
                        )

                        st.write(
                            incident.get(
                                "selected_agents",
                                [],
                            )
                        )

                        st.subheader(
                            "Diagnostic Findings"
                        )

                        findings = incident.get(
                            "findings",
                            [],
                        )

                        if findings:

                            st.json(
                                findings
                            )

                        else:

                            st.info(
                                "No diagnostic findings."
                            )

                        st.caption(
                            "Created: "
                            + str(
                                incident.get(
                                    "created_at",
                                    "",
                                )
                            )
                        )

    except requests.RequestException as exc:

        st.error(
            f"Unable to load tickets: {exc}"
        )


# ============================================================
# SUPPORT TICKET QUEUE
# ============================================================

elif st.session_state.page == "🎫 Support Tickets":

    st.markdown(
        '<div class="main-title">🎫 Support Ticket Queue</div>',
        unsafe_allow_html=True,
    )

    st.markdown(
        '<div class="sub-title">'
        "Human support queue."
        "</div>",
        unsafe_allow_html=True,
    )

    status = st.selectbox(
        "Status",
        [
            "OPEN",
            "RESOLVED",
            "ALL",
        ],
        key="support_ticket_status",
    )

    try:

        response = api_get(
            "/incidents",
            params=(
                {}
                if status == "ALL"
                else {
                    "status": status
                }
            ),
        )

        data = safe_json(
            response
        )

        if not response.ok:

            st.error(
                data.get(
                    "detail",
                    "Unable to load tickets.",
                )
            )

        else:

            incidents = data.get(
                "incidents",
                [],
            )

            if not incidents:

                st.info(
                    "No tickets found."
                )

            else:

                for incident in incidents:

                    incident_id = incident.get(
                        "id"
                    )

                    incident_status = incident.get(
                        "status",
                        "UNKNOWN",
                    )

                    severity = incident.get(
                        "severity",
                        "UNKNOWN",
                    )

                    with st.expander(
                        f"#{incident_id} | "
                        f"{incident_status} | "
                        f"{severity}"
                    ):

                        st.write(
                            "**User:**",
                            incident.get(
                                "user_id",
                                "N/A",
                            ),
                        )

                        st.write(
                            "**Issue:**",
                            incident.get(
                                "query",
                                "",
                            ),
                        )

                        st.write(
                            "**Agents:**",
                            incident.get(
                                "selected_agents",
                                [],
                            ),
                        )

                        st.subheader(
                            "AI Findings"
                        )

                        findings = incident.get(
                            "findings",
                            [],
                        )

                        if findings:

                            st.json(
                                findings
                            )

                        else:

                            st.info(
                                "No findings."
                            )

                        if incident_status == "OPEN":

                            if st.button(
                                "✅ Resolve",
                                key=(
                                    f"support_resolve_"
                                    f"{incident_id}"
                                ),
                                width="stretch",
                            ):

                                try:

                                    resolve_response = api_post(
                                        f"/incidents/"
                                        f"{incident_id}/resolve",
                                        json={
                                            "resolved_by":
                                                user_id
                                        },
                                    )

                                    resolve_data = safe_json(
                                        resolve_response
                                    )

                                    if resolve_response.ok:

                                        st.success(
                                            "Ticket resolved."
                                        )

                                        st.rerun()

                                    else:

                                        st.error(
                                            resolve_data.get(
                                                "detail",
                                                "Unable to resolve ticket.",
                                            )
                                        )

                                except requests.RequestException as exc:

                                    st.error(
                                        str(exc)
                                    )

    except requests.RequestException as exc:

        st.error(
            f"Unable to load support tickets: {exc}"
        )


# ============================================================
# ADMIN DASHBOARD
# ============================================================

elif st.session_state.page == "📊 Dashboard":

    st.markdown(
        '<div class="main-title">📊 Admin Dashboard</div>',
        unsafe_allow_html=True,
    )

    try:

        response = api_get(
            "/stats"
        )

        data = safe_json(
            response
        )

        if not response.ok:

            st.error(
                data.get(
                    "detail",
                    "Unable to load dashboard.",
                )
            )

        else:

            c1, c2, c3, c4 = st.columns(
                4
            )

            c1.metric(
                "Users",
                data.get(
                    "users",
                    0,
                ),
            )

            c2.metric(
                "Conversations",
                data.get(
                    "chat_sessions",
                    0,
                ),
            )

            c3.metric(
                "Open Tickets",
                data.get(
                    "open_incidents",
                    0,
                ),
            )

            c4.metric(
                "Learned Cases",
                data.get(
                    "learned_cases",
                    0,
                ),
            )

            st.divider()

            c5, c6, c7 = st.columns(
                3
            )

            c5.metric(
                "Documents",
                data.get(
                    "documents",
                    0,
                ),
            )

            c6.metric(
                "PDF Chunks",
                data.get(
                    "chunks",
                    0,
                ),
            )

            c7.metric(
                "Support Cases",
                data.get(
                    "support_cases",
                    0,
                ),
            )

    except requests.RequestException as exc:

        st.error(
            str(exc)
        )


# ============================================================
# ADMIN USERS
# ============================================================

elif st.session_state.page == "👥 Users":

    st.markdown(
        '<div class="main-title">👥 User Management</div>',
        unsafe_allow_html=True,
    )

    try:

        response = api_get(
            "/users"
        )

        data = safe_json(
            response
        )

        if not response.ok:

            st.error(
                data.get(
                    "detail",
                    "Unable to load users.",
                )
            )

        else:

            users = data.get(
                "users",
                [],
            )

            if not users:

                st.info(
                    "No users found."
                )

            else:

                role_options = [
                    "USER",
                    "SUPPORT",
                    "ADMIN",
                ]

                for item in users:

                    uid = item.get(
                        "id"
                    )

                    current_role = str(
                        item.get(
                            "role",
                            "USER",
                        )
                    ).upper()

                    active = bool(
                        item.get(
                            "is_active",
                            1,
                        )
                    )

                    if current_role not in role_options:
                        current_role = "USER"

                    with st.container(
                        border=True
                    ):

                        c1, c2, c3, c4 = st.columns(
                            [
                                2,
                                2,
                                2,
                                1,
                            ]
                        )

                        with c1:

                            st.write(
                                f"**{item.get('username', '')}**"
                            )

                            st.caption(
                                f"ID: {uid}"
                            )

                        with c2:

                            selected_role = st.selectbox(
                                "Role",
                                role_options,
                                index=role_options.index(
                                    current_role
                                ),
                                key=(
                                    f"user_role_"
                                    f"{uid}"
                                ),
                            )

                        with c3:

                            selected_active = st.checkbox(
                                "Active",
                                value=active,
                                key=(
                                    f"user_active_"
                                    f"{uid}"
                                ),
                            )

                        with c4:

                            if st.button(
                                "Save",
                                key=(
                                    f"save_user_"
                                    f"{uid}"
                                ),
                                width="stretch",
                            ):

                                try:

                                    role_response = api_patch(
                                        f"/users/"
                                        f"{uid}/role",
                                        json={
                                            "role":
                                                selected_role
                                        },
                                    )

                                    active_response = api_patch(
                                        f"/users/"
                                        f"{uid}/active",
                                        json={
                                            "is_active":
                                                selected_active
                                        },
                                    )

                                    if (
                                        role_response.ok
                                        and active_response.ok
                                    ):

                                        st.success(
                                            "User updated."
                                        )

                                        st.rerun()

                                    else:

                                        st.error(
                                            "Unable to update user."
                                        )

                                except requests.RequestException as exc:

                                    st.error(
                                        str(exc)
                                    )

    except requests.RequestException as exc:

        st.error(
            f"Unable to load users: {exc}"
        )


# ============================================================
# ADMIN CONVERSATIONS
# ============================================================

elif st.session_state.page == "🕘 Conversations":

    st.markdown(
        '<div class="main-title">🕘 Conversations</div>',
        unsafe_allow_html=True,
    )

    st.markdown(
        '<div class="sub-title">'
        "Administrator conversation overview."
        "</div>",
        unsafe_allow_html=True,
    )

    conversations = get_conversations()

    if conversations:

        st.dataframe(
            conversations,
            width="stretch",
        )

    else:

        st.info(
            "No conversations found."
        )


# ============================================================
# ADMIN TICKETS
# ============================================================

elif st.session_state.page == "🎫 Tickets":

    st.markdown(
        '<div class="main-title">🎫 All Support Tickets</div>',
        unsafe_allow_html=True,
    )

    status = st.selectbox(
        "Status",
        [
            "ALL",
            "OPEN",
            "RESOLVED",
        ],
        key="admin_ticket_status",
    )

    try:

        response = api_get(
            "/incidents",
            params=(
                {}
                if status == "ALL"
                else {
                    "status":
                        status
                }
            ),
        )

        data = safe_json(response)

        if not response.ok:

            st.error(
                data.get(
                    "detail",
                    "Unable to load tickets.",
                )
            )

        else:

            incidents = data.get(
                "incidents",
                [],
            )

            if not incidents:

                st.info(
                    "No tickets found."
                )

            else:

                for incident in incidents:

                    incident_id = incident.get(
                        "id"
                    )

                    incident_status = incident.get(
                        "status",
                        "UNKNOWN",
                    )

                    severity = incident.get(
                        "severity",
                        "UNKNOWN",
                    )

                    with st.expander(
                        f"🎫 #{incident_id} — "
                        f"{incident_status} — "
                        f"{severity}"
                    ):

                        st.write(
                            "**User:**",
                            incident.get(
                                "user_id",
                                "N/A",
                            ),
                        )

                        st.write(
                            "**Issue:**",
                            incident.get(
                                "query",
                                "",
                            ),
                        )

                        st.write(
                            "**Agents:**",
                            incident.get(
                                "selected_agents",
                                [],
                            ),
                        )

                        st.subheader(
                            "Diagnostic Findings"
                        )

                        findings = incident.get(
                            "findings",
                            [],
                        )

                        if findings:

                            st.json(
                                findings
                            )

                        else:

                            st.info(
                                "No findings."
                            )

                        if incident_status == "OPEN":

                            if st.button(
                                "✅ Resolve",
                                key=(
                                    f"admin_resolve_"
                                    f"{incident_id}"
                                ),
                                width="stretch",
                            ):

                                response = api_post(
                                    f"/incidents/"
                                    f"{incident_id}/resolve",
                                    json={
                                        "resolved_by":
                                            user_id
                                    },
                                )

                                if response.ok:

                                    st.success(
                                        "Ticket resolved."
                                    )

                                    st.rerun()

                                else:

                                    st.error(
                                        response.text
                                    )

    except requests.RequestException as exc:

        st.error(
            f"Unable to load tickets: {exc}"
        )


# ============================================================
# KNOWLEDGE BASE
# ============================================================

elif st.session_state.page == "📚 Knowledge Base":

    st.markdown(
        '<div class="main-title">📚 Knowledge Base</div>',
        unsafe_allow_html=True,
    )

    st.markdown(
        '<div class="sub-title">'
        "Upload support PDFs for L1 semantic retrieval."
        "</div>",
        unsafe_allow_html=True,
    )

    uploaded = st.file_uploader(
        "Upload PDF",
        type=["pdf"],
    )

    if uploaded:

        st.info(
            f"Selected: {uploaded.name}"
        )

        if st.button(
            "🚀 Index PDF",
            type="primary",
            width="stretch",
        ):

            with st.spinner(
                "Extracting PDF and generating embeddings..."
            ):

                try:

                    response = api_post(
                        "/documents/upload",
                        files={
                            "file": (
                                uploaded.name,
                                uploaded.getvalue(),
                                "application/pdf",
                            )
                        },
                    )

                    data = safe_json(
                        response
                    )

                    if response.ok:

                        st.success(
                            f"✅ {data.get('filename', uploaded.name)} "
                            f"indexed successfully."
                        )

                        st.write(
                            "Chunks:",
                            data.get(
                                "chunks",
                                0,
                            ),
                        )

                    else:

                        st.error(
                            data.get(
                                "detail",
                                "PDF indexing failed.",
                            )
                        )

                except requests.RequestException as exc:

                    st.error(
                        f"FastAPI unavailable: {exc}"
                    )

    st.divider()

    st.subheader(
        "📄 Indexed Documents"
    )

    try:

        response = api_get(
            "/documents"
        )

        data = safe_json(
            response
        )

        if response.ok:

            documents = data.get(
                "documents",
                [],
            )

            if documents:

                st.dataframe(
                    documents,
                    width="stretch",
                )

            else:

                st.info(
                    "No documents indexed yet."
                )

        else:

            st.error(
                data.get(
                    "detail",
                    "Unable to load documents.",
                )
            )

    except requests.RequestException as exc:

        st.warning(
            f"FastAPI unavailable: {exc}"
        )
