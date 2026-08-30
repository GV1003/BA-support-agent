from fastapi import (
    FastAPI,
    File,
    HTTPException,
    UploadFile,
)

from . import db

from .auth import (
    login_user,
    register_user,
)

from .chat_service import (
    create_conversation,
    get_user_conversations,
    get_conversation,
    get_messages,
    send_message,
    delete_conversation,
)

from .service import ingest_pdf


# ============================================================
# FASTAPI APPLICATION
# ============================================================

app = FastAPI(
    title="BA Support System",
    version="3.0.0",
    description=(
        "Business Application Support System with "
        "authentication, persistent conversations, "
        "L1 RAG, L2 semantic orchestration and "
        "L3 human support."
    ),
)


# ============================================================
# STARTUP
# ============================================================

@app.on_event("startup")
def startup():

    try:

        db.init_db()

        print(
            "BA Support System database initialized."
        )

    except Exception as exc:

        print(
            f"Database initialization failed: {exc}"
        )


# ============================================================
# HEALTH
# ============================================================

@app.get("/health")
def health():

    return {
        "status": "ok",
        "service": "BA Support System",
        "version": "3.0.0",
    }


# ============================================================
# AUTHENTICATION
# ============================================================


# ------------------------------------------------------------
# REGISTER
# ------------------------------------------------------------

@app.post("/auth/register")
def register_endpoint(
    payload: dict,
):

    username = payload.get(
        "username",
        "",
    )

    password = payload.get(
        "password",
        "",
    )

    if not isinstance(
        username,
        str,
    ):

        raise HTTPException(
            status_code=400,
            detail="Username must be a string.",
        )

    if not isinstance(
        password,
        str,
    ):

        raise HTTPException(
            status_code=400,
            detail="Password must be a string.",
        )

    username = username.strip()

    if not username:

        raise HTTPException(
            status_code=400,
            detail="Username is required.",
        )

    if not password:

        raise HTTPException(
            status_code=400,
            detail="Password is required.",
        )

    try:

        # ----------------------------------------------------
        # Public registration always creates USER.
        #
        # ADMIN and SUPPORT accounts must be created
        # separately by the administrator.
        # ----------------------------------------------------

        user = register_user(
            username=username,
            password=password,
            role="USER",
        )

        return {
            "success": True,
            "user": user,
        }

    except ValueError as exc:

        raise HTTPException(
            status_code=400,
            detail=str(exc),
        )

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail=str(exc),
        )


# ------------------------------------------------------------
# LOGIN
# ------------------------------------------------------------

@app.post("/auth/login")
def login_endpoint(
    payload: dict,
):

    username = payload.get(
        "username",
        "",
    )

    password = payload.get(
        "password",
        "",
    )

    if not isinstance(
        username,
        str,
    ):

        raise HTTPException(
            status_code=400,
            detail="Username must be a string.",
        )

    if not isinstance(
        password,
        str,
    ):

        raise HTTPException(
            status_code=400,
            detail="Password must be a string.",
        )

    user = login_user(
        username.strip(),
        password,
    )

    if user is None:

        raise HTTPException(
            status_code=401,
            detail=(
                "Invalid username, password, "
                "or inactive account."
            ),
        )

    return {
        "success": True,
        "user": user,
    }


# ------------------------------------------------------------
# CURRENT USER
# ------------------------------------------------------------

@app.get(
    "/auth/users/{user_id}"
)
def current_user(
    user_id: int,
):

    user = db.get_user_by_id(
        user_id
    )

    if user is None:

        raise HTTPException(
            status_code=404,
            detail="User not found.",
        )

    return {
        "user": {
            "id": user["id"],
            "username": user["username"],
            "role": user["role"],
            "is_active": bool(
                user["is_active"]
            ),
            "created_at": user[
                "created_at"
            ],
        }
    }


# ============================================================
# USER MANAGEMENT
#
# Mainly used by ADMIN.
# ============================================================


@app.get("/users")
def list_users():

    try:

        return {
            "users":
                db.get_users()
        }

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail=str(exc),
        )


@app.patch(
    "/users/{user_id}/role"
)
def change_user_role(
    user_id: int,
    payload: dict,
):

    role = payload.get(
        "role"
    )

    if not isinstance(
        role,
        str,
    ):

        raise HTTPException(
            status_code=400,
            detail="role must be a string.",
        )

    role = role.upper().strip()

    if role not in {
        "ADMIN",
        "SUPPORT",
        "USER",
    }:

        raise HTTPException(
            status_code=400,
            detail=(
                "Role must be ADMIN, SUPPORT or USER."
            ),
        )

    user = db.get_user_by_id(
        user_id
    )

    if user is None:

        raise HTTPException(
            status_code=404,
            detail="User not found.",
        )

    try:

        db.update_user_role(
            user_id=user_id,
            role=role,
        )

        updated_user = db.get_user_by_id(
            user_id
        )

        return {
            "success": True,
            "user": updated_user,
        }

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail=str(exc),
        )


@app.patch(
    "/users/{user_id}/active"
)
def change_user_status(
    user_id: int,
    payload: dict,
):

    is_active = payload.get(
        "is_active"
    )

    if not isinstance(
        is_active,
        bool,
    ):

        raise HTTPException(
            status_code=400,
            detail=(
                "is_active must be true or false."
            ),
        )

    user = db.get_user_by_id(
        user_id
    )

    if user is None:

        raise HTTPException(
            status_code=404,
            detail="User not found.",
        )

    try:

        db.set_user_active(
            user_id=user_id,
            is_active=is_active,
        )

        return {
            "success": True,
            "message":
                "User status updated.",
        }

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail=str(exc),
        )


# ============================================================
# CONVERSATIONS
# ============================================================


# ------------------------------------------------------------
# CREATE CONVERSATION
# ------------------------------------------------------------

@app.post(
    "/conversations"
)
def create_conversation_endpoint(
    payload: dict,
):

    user_id = payload.get(
        "user_id"
    )

    title = payload.get(
        "title",
        "New Chat",
    )

    if user_id is None:

        raise HTTPException(
            status_code=400,
            detail="user_id is required.",
        )

    try:

        user_id = int(
            user_id
        )

    except (
        TypeError,
        ValueError,
    ):

        raise HTTPException(
            status_code=400,
            detail="user_id must be an integer.",
        )

    user = db.get_user_by_id(
        user_id
    )

    if user is None:

        raise HTTPException(
            status_code=404,
            detail="User not found.",
        )

    try:

        conversation = create_conversation(
            user_id=user_id,
            title=str(
                title
            ),
        )

        return {
            "success": True,
            "conversation": conversation,
            "conversation_id":
                conversation["id"],
        }

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail=str(exc),
        )


# ------------------------------------------------------------
# GET USER CONVERSATIONS
# ------------------------------------------------------------

@app.get(
    "/conversations/user/{user_id}"
)
def user_conversations(
    user_id: int,
):

    user = db.get_user_by_id(
        user_id
    )

    if user is None:

        raise HTTPException(
            status_code=404,
            detail="User not found.",
        )

    try:

        conversations = get_user_conversations(
            user_id
        )

        return {
            "conversations":
                conversations
        }

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail=str(exc),
        )


# ------------------------------------------------------------
# GET ONE CONVERSATION
# ------------------------------------------------------------

@app.get(
    "/conversations/{conversation_id}"
)
def conversation_endpoint(
    conversation_id: int,
    user_id: int,
):

    try:

        conversation = get_conversation(
            conversation_id=conversation_id,
            user_id=user_id,
        )

        if conversation is None:

            raise HTTPException(
                status_code=404,
                detail="Conversation not found.",
            )

        return {
            "conversation":
                conversation
        }

    except HTTPException:

        raise

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail=str(exc),
        )


# ------------------------------------------------------------
# GET MESSAGES
# ------------------------------------------------------------

@app.get(
    "/conversations/"
    "{conversation_id}/messages"
)
def conversation_messages(
    conversation_id: int,
    user_id: int,
):

    try:

        messages = get_messages(
            conversation_id=conversation_id,
            user_id=user_id,
        )

        return {
            "messages":
                messages
        }

    except ValueError as exc:

        raise HTTPException(
            status_code=404,
            detail=str(exc),
        )

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail=str(exc),
        )


# ------------------------------------------------------------
# SEND MESSAGE
# ------------------------------------------------------------

@app.post(
    "/conversations/"
    "{conversation_id}/messages"
)
def conversation_message(
    conversation_id: int,
    payload: dict,
):

    user_id = payload.get(
        "user_id"
    )

    query = payload.get(
        "query",
        "",
    )

    confirmed_agent = payload.get(
        "confirmed_agent"
    )

    if user_id is None:

        raise HTTPException(
            status_code=400,
            detail="user_id is required.",
        )

    try:

        user_id = int(
            user_id
        )

    except (
        TypeError,
        ValueError,
    ):

        raise HTTPException(
            status_code=400,
            detail="user_id must be an integer.",
        )

    if not isinstance(
        query,
        str,
    ):

        raise HTTPException(
            status_code=400,
            detail="query must be a string.",
        )

    query = query.strip()

    if not query:

        raise HTTPException(
            status_code=400,
            detail="Query cannot be empty.",
        )

    if (
        confirmed_agent is not None
        and not isinstance(
            confirmed_agent,
            str,
        )
    ):

        raise HTTPException(
            status_code=400,
            detail=(
                "confirmed_agent must be a string."
            ),
        )

    # --------------------------------------------------------
    # Verify user exists
    # --------------------------------------------------------

    user = db.get_user_by_id(
        user_id
    )

    if user is None:

        raise HTTPException(
            status_code=404,
            detail="User not found.",
        )

    # --------------------------------------------------------
    # Verify conversation belongs to user
    # --------------------------------------------------------

    conversation = db.get_chat_session(
    session_id=conversation_id,
    user_id=user_id,
)

    if conversation is None:

        raise HTTPException(
            status_code=404,
            detail=(
                "Conversation not found "
                "for this user."
            ),
        )

    try:

        result = send_message(
            conversation_id=conversation_id,
            user_id=user_id,
            query=query,
            confirmed_agent=confirmed_agent,
        )

        return result

    except ValueError as exc:

        raise HTTPException(
            status_code=404,
            detail=str(exc),
        )

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail=str(exc),
        )


# ------------------------------------------------------------
# DELETE CONVERSATION
# ------------------------------------------------------------

@app.delete(
    "/conversations/{conversation_id}"
)
def delete_conversation_endpoint(
    conversation_id: int,
    user_id: int,
):

    try:

        deleted = delete_conversation(
            conversation_id=conversation_id,
            user_id=user_id,
        )

        if not deleted:

            raise HTTPException(
                status_code=404,
                detail="Conversation not found.",
            )

        return {
            "success": True,
            "message":
                "Conversation deleted.",
        }

    except HTTPException:

        raise

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail=str(exc),
        )


# ============================================================
# DOCUMENTS / KNOWLEDGE BASE
# ============================================================


@app.post(
    "/documents/upload"
)
async def upload_document(
    file: UploadFile = File(...),
):

    if not file.filename:

        raise HTTPException(
            status_code=400,
            detail="Filename is required.",
        )

    if not file.filename.lower().endswith(
        ".pdf"
    ):

        raise HTTPException(
            status_code=400,
            detail="Only PDF files are supported.",
        )

    try:

        data = await file.read()

        result = ingest_pdf(
            filename=file.filename,
            data=data,
        )

        return result

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail=str(exc),
        )


@app.get("/documents")
def documents():

    try:

        return {
            "documents":
                db.get_documents()
        }

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail=str(exc),
        )


# ============================================================
# STATISTICS
# ============================================================

@app.get("/stats")
def stats():

    try:

        return db.get_stats()

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail=str(exc),
        )


# ============================================================
# INCIDENTS / TICKETS
# ============================================================


# ------------------------------------------------------------
# ALL INCIDENTS
#
# Used by SUPPORT / ADMIN in the current demo.
# ------------------------------------------------------------

@app.get("/incidents")
def incidents(
    status: str | None = None,
):

    try:

        result = db.get_incidents(
            status=status
        )

        return {
            "incidents":
                result
        }

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail=str(exc),
        )


# ------------------------------------------------------------
# USER'S INCIDENTS
# ------------------------------------------------------------

@app.get(
    "/users/{user_id}/incidents"
)
def user_incidents(
    user_id: int,
    status: str = "ALL",
):

    user = db.get_user_by_id(
        user_id
    )

    if user is None:

        raise HTTPException(
            status_code=404,
            detail="User not found.",
        )

    try:

        result = db.get_user_incidents(
            user_id=user_id,
            status=status,
        )

        return {
            "incidents":
                result
        }

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail=str(exc),
        )


# ------------------------------------------------------------
# GET ONE INCIDENT
# ------------------------------------------------------------

@app.get(
    "/incidents/{incident_id}"
)
def incident(
    incident_id: int,
):

    result = db.get_incident(
        incident_id
    )

    if result is None:

        raise HTTPException(
            status_code=404,
            detail="Incident not found.",
        )

    return result


# ------------------------------------------------------------
# RESOLVE INCIDENT
# ------------------------------------------------------------

@app.post(
    "/incidents/{incident_id}/resolve"
)
def resolve_incident_endpoint(
    incident_id: int,
    payload: dict | None = None,
):

    incident_data = db.get_incident(
        incident_id
    )

    if incident_data is None:

        raise HTTPException(
            status_code=404,
            detail="Incident not found.",
        )

    if (
        incident_data.get("status")
        == "RESOLVED"
    ):

        return {
            "success": True,
            "message":
                "Incident is already resolved.",
            "incident":
                incident_data,
        }

    resolved_by = None

    if payload:

        resolved_by = payload.get(
            "resolved_by"
        )

    db.resolve_incident(
        incident_id=incident_id,
        resolved_by=resolved_by,
    )

    return {
        "success": True,
        "message":
            "Incident resolved.",
        "incident_id":
            incident_id,
    }


# ============================================================
# L3 RESOLUTION RECORD
# ============================================================

@app.post(
    "/incidents/"
    "{incident_id}/resolution"
)
def incident_resolution(
    incident_id: int,
    payload: dict,
):

    incident_data = db.get_incident(
        incident_id
    )

    if incident_data is None:

        raise HTTPException(
            status_code=404,
            detail="Incident not found.",
        )

    resolved_by = payload.get(
        "resolved_by"
    )

    agent_name = payload.get(
        "agent_name"
    )

    capability_name = payload.get(
        "capability_name"
    )

    resolution = payload.get(
        "resolution"
    )

    if resolved_by is None:

        raise HTTPException(
            status_code=400,
            detail="resolved_by is required.",
        )

    if not agent_name:

        raise HTTPException(
            status_code=400,
            detail="agent_name is required.",
        )

    if not capability_name:

        raise HTTPException(
            status_code=400,
            detail=(
                "capability_name is required."
            ),
        )

    if not resolution:

        raise HTTPException(
            status_code=400,
            detail="resolution is required.",
        )

    try:

        resolution_id = (
            db.insert_incident_resolution(
                incident_id=incident_id,

                resolved_by=int(
                    resolved_by
                ),

                agent_name=agent_name,

                capability_name=capability_name,

                resolution=resolution,
            )
        )

        return {
            "success": True,
            "resolution_id":
                resolution_id,
        }

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail=str(exc),
        )
