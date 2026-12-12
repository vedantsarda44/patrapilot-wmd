"""Stateless, same-origin API for the public Vercel preview.

The API exposes health, local checklist chat, and a fixed fictional walkthrough.
It does not create arbitrary cases, accept uploads, initialize the SQLite
store, or call a hosted model.
"""

from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.consultation import LocalChecklist  # noqa: E402
from backend.app.knowledge import Knowledge  # noqa: E402
from backend.app.models import MessageRequest  # noqa: E402


INDIA = timezone(timedelta(hours=5, minutes=30))
UPLOAD_NOTICE_VERSION = "pp-upload-v1"
MAX_REQUEST_BODY_BYTES = 16 * 1024
DEMO_CASE_ID = "public-fictional-example"
DEMO_TOKEN = "read-only-fictional-preview"
WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def _today():
    return datetime.now(INDIA).date()


class GeneralChatBodyLimit:
    """Reject oversized chat bodies before FastAPI parses JSON into memory."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        path = _canonical_path(scope.get("path", ""))
        is_chat_path = path in {"/general-chat", "/cases/public-fictional-example/chat"}
        if scope.get("type") != "http" or scope.get("method") != "POST" or not is_chat_path:
            await self.app(scope, receive, send)
            return

        for name, value in scope.get("headers", []):
            if name == b"content-length" and value.isdigit():
                if len(value) > 8 or int(value) > MAX_REQUEST_BODY_BYTES:
                    await JSONResponse(
                        {"detail": "Message request body is too large."}, status_code=413
                    )(scope, receive, send)
                    return

        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            body.extend(message.get("body", b""))
            if len(body) > MAX_REQUEST_BODY_BYTES:
                await JSONResponse(
                    {"detail": "Message request body is too large."}, status_code=413
                )(scope, receive, send)
                return
            if not message.get("more_body", False):
                break

        replay_body = bytes(body)
        replayed = False

        async def replay_receive():
            nonlocal replayed
            if not replayed:
                replayed = True
                return {"type": "http.request", "body": replay_body, "more_body": False}
            return {"type": "http.disconnect"}

        await self.app(scope, replay_receive, send)


def _canonical_path(path):
    if path.startswith("/api/"):
        return path[4:]
    if path == "/api":
        return "/"
    return path


class PublicPreviewGate:
    """Reject every case mutation before request-body parsing starts."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        path = _canonical_path(scope.get("path", ""))
        parts = [part for part in path.strip("/").split("/") if part]
        method = scope.get("method", "")
        is_stateless_chat = (
            method == "POST"
            and len(parts) == 3
            and parts[0] == "cases"
            and parts[2] == "chat"
        )
        is_case_write = bool(parts and parts[0] == "cases" and method in WRITE_METHODS)
        if scope.get("type") == "http" and is_case_write and not is_stateless_chat:
            await JSONResponse(
                {"detail": "This public preview is read-only. Case changes and file uploads are disabled."},
                status_code=403,
            )(scope, receive, send)
            return
        await self.app(scope, receive, send)


class ApiPrefixNormalizer:
    """Accept Vercel's stripped function path or the original /api-prefixed path."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        path = scope.get("path", "")
        if scope.get("type") == "http" and path.startswith("/api/"):
            scope = {**scope, "path": path[4:], "raw_path": path[4:].encode("utf-8")}
        await self.app(scope, receive, send)


def create_preview_app(knowledge=None, checklist=None, today=None):
    knowledge = knowledge or Knowledge(ROOT / "knowledge")
    checklist = checklist or LocalChecklist()
    today = today or _today

    application = FastAPI(
        title="PatraPilot public preview",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )

    @application.middleware("http")
    async def prevent_caching(_request, call_next):
        response = await call_next(_request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        return response

    def health():
        return {
            "status": "ok",
            "provider_mode": checklist.mode,
            "knowledge_version": knowledge.catalog["version"],
            "verified_source_count": sum(
                source.get("verification") == "verified"
                for source in knowledge.sources.values()
            ),
            "experiment_mode": "unconfigured",
            "local_expert_preview": False,
            "case_encryption": "not_applicable",
            "case_storage_mode": "stateless",
            "case_retention_days": 0,
            "upload_notice_version": UPLOAD_NOTICE_VERSION,
            "synthetic_only_uploads": True,
            "public_preview_read_only": True,
            "read_only_demo_chat": True,
        }

    application.add_api_route("/health", health, methods=["GET"], include_in_schema=False)

    def demo_case():
        # Reuse the existing, explicitly fictional local example. Only extracted
        # fields are returned; generated PDF bytes are discarded in memory.
        from backend.app.demo import demo_documents
        from backend.app.extraction import extract

        day = today()
        documents = [
            {**extract(blob), "id": f"fictional-document-{index + 1}", "corrections": {}}
            for index, blob in enumerate(demo_documents(day))
        ]
        case = {
            "id": DEMO_CASE_ID,
            "confirmed": {
                "employment_type": "other",
                "non_ecr": "yes",
                "non_ecr_basis": "education",
                "citizenship_basis": "birth",
            },
            "documents": documents,
            "messages": [],
            "synthetic_fixture": True,
            "experience_rating": None,
            "experiment": None,
        }
        return case

    def report_for(case):
        return knowledge.report(case, today(), include_recommendations=False)

    def case_view(case):
        return {
            "id": case["id"],
            "documents": case["documents"],
            "messages": [],
            "is_demo": True,
            "experience_rating": None,
            "experiment": None,
            "profile": report_for(case)["profile"],
        }

    def authenticated_demo(case_id: str, authorization: str | None):
        token = authorization[7:] if authorization and authorization.startswith("Bearer ") else None
        if case_id != DEMO_CASE_ID or token != DEMO_TOKEN:
            raise HTTPException(404, "Case could not be found.")
        return demo_case()

    def start_demo():
        return {**case_view(demo_case()), "token": DEMO_TOKEN}

    application.add_api_route(
        "/demo", start_demo, methods=["POST"], status_code=201, include_in_schema=False
    )

    def get_case(case_id: str, authorization: str | None = Header(default=None)):
        return case_view(authenticated_demo(case_id, authorization))

    def get_report(case_id: str, authorization: str | None = Header(default=None)):
        return report_for(authenticated_demo(case_id, authorization))

    def chat_case(body: MessageRequest, case_id: str, authorization: str | None = Header(default=None)):
        case = authenticated_demo(case_id, authorization)
        history = [turn.model_dump() for turn in (body.history or [])]
        answer = checklist.consult(report_for(case), history, body.message)
        answer["sources"] = knowledge.citations(answer["source_ids"])
        answer["experiment"] = None
        return answer

    application.add_api_route(
        "/cases/{case_id}", get_case, methods=["GET"], include_in_schema=False
    )
    application.add_api_route(
        "/cases/{case_id}/report", get_report, methods=["GET"], include_in_schema=False
    )
    application.add_api_route(
        "/cases/{case_id}/chat", chat_case, methods=["POST"], include_in_schema=False
    )

    def general_chat(body: MessageRequest):
        report = knowledge.report(
            {"confirmed": {}, "documents": []},
            today(),
            include_recommendations=False,
        )
        history = [turn.model_dump() for turn in (body.history or [])]
        answer = checklist.consult(report, history, body.message)
        answer["sources"] = knowledge.citations(answer["source_ids"])
        answer["experiment"] = None
        return answer

    application.add_api_route(
        "/general-chat", general_chat, methods=["POST"], include_in_schema=False
    )

    application.frontend(
        "/",
        directory=ROOT / "frontend" / "dist",
        fallback="index.html",
    )

    # Keep the exported entrypoint a FastAPI instance for Vercel's FastAPI
    # preset. Starlette places the most recently added middleware outermost.
    application.add_middleware(GeneralChatBodyLimit)
    application.add_middleware(PublicPreviewGate)
    application.add_middleware(ApiPrefixNormalizer)
    return application


app = create_preview_app()
