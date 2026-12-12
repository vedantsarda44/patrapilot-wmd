import os
import asyncio
import logging
import threading
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated, Callable
from uuid import uuid4

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles
from starlette.formparsers import MultiPartParser

from .consultation import LocalChecklist, ProviderError, provider_from_env
from .demo import demo_documents
from .experiments import ExperimentClient, ExperimentDegradedError
from .extraction import ExtractionError, extract
from .knowledge import Knowledge
from .models import CaseCreate, DocumentUpdate, ExperienceRatingUpdate, MessageRequest, ProfileUpdate
from .storage import CaseChanged, CaseNotFound, CaseStore


ROOT = Path(__file__).resolve().parents[2]
FRONTEND_BUILD = ROOT / "frontend" / "dist"
INDIA = timezone(timedelta(hours=5, minutes=30))
MAX_UPLOAD_BYTES = 8 * 1024 * 1024
MAX_DOCUMENTS = 16
MAX_MESSAGES = 40
CASE_EXPIRY_SWEEP_INTERVAL_SECONDS = 60 * 60
UPLOAD_NOTICE_VERSION = "pp-upload-v1"
bearer = HTTPBearer(auto_error=False)
logger = logging.getLogger(__name__)

# The request body limit is also the maximum upload size. Keep Starlette's
# upload spool below that limit in memory so identity files never spill to an
# unencrypted temporary file. The body gate bounds the per-request allocation.
MultiPartParser.spool_max_size = MAX_UPLOAD_BYTES + 16 * 1024


def production_mode():
    return os.environ.get("PATRA_ENV", "development").strip().casefold() in {"prod", "production"}


def privacy_reviewed():
    return os.environ.get("PATRA_PRIVACY_REVIEWED") == "1"


def real_document_uploads_enabled():
    return os.environ.get("PATRA_REAL_DOCUMENTS_ENABLED") == "1" and privacy_reviewed()


def case_token(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]):
    if credentials is None or len(credentials.credentials) > 128:
        raise HTTPException(404, "Case could not be found.")
    return credentials.credentials


async def _sweep_expired_cases(db: CaseStore):
    """Remove expired payloads periodically even while the server stays online."""
    while True:
        await asyncio.sleep(CASE_EXPIRY_SWEEP_INTERVAL_SECONDS)
        try:
            await asyncio.to_thread(db.cleanup_expired)
        except Exception:
            # Do not include case IDs, payloads, or filesystem details in logs.
            logger.error("Expired-case cleanup failed; it will retry next interval.")


Token = Annotated[str, Depends(case_token)]


class BodyLimit:
    def __init__(self, app, upload_slots: int = 2, read_only_preview: bool | None = None,
                 demo_chat_allowed: Callable[[str, str], bool] | None = None,
                 uploads_enabled: bool | None = None):
        self.app = app
        self.upload_slots = asyncio.Semaphore(upload_slots)
        self.read_only_preview = read_only_preview
        self.demo_chat_allowed = demo_chat_allowed
        self.uploads_enabled = (real_document_uploads_enabled()
                                if uploads_enabled is None else uploads_enabled)

    def _preview_write_detail(self, method: str, path: str, *, allow_demo_chat: bool = False):
        """Reject preview writes before FastAPI parses their request bodies."""
        parts = [part for part in path.strip("/").split("/") if part]
        if method == "POST" and parts == ["api", "cases"]:
            return "Case creation is disabled in this read-only preview. Ask a general question or open the fictional example."
        if len(parts) < 3 or parts[:2] != ["api", "cases"]:
            return None

        if len(parts) == 4 and parts[3] == "documents" and method == "POST":
            return "File uploads are disabled in this hosted preview. Use the built-in fictional example."
        if len(parts) == 5 and parts[3] == "documents" and method in {"PATCH", "DELETE"}:
            return "Document changes are disabled in this read-only preview."
        if len(parts) == 3 and method == "DELETE":
            return "Case changes are disabled in this hosted preview."
        if len(parts) == 4 and ((method, parts[3]) in {
                ("PATCH", "profile"), ("PUT", "experience-rating"), ("POST", "chat")}):
            if (method, parts[3]) == ("POST", "chat") and allow_demo_chat:
                return None
            return "Case changes are disabled in this hosted preview."
        return None

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        read_only_preview = self.read_only_preview
        if read_only_preview is None:
            read_only_preview = production_mode() and not self.uploads_enabled
        if read_only_preview:
            method = scope.get("method", "")
            path = scope.get("path", "")
            parts = [part for part in path.strip("/").split("/") if part]
            allow_demo_chat = False
            if (method == "POST" and len(parts) == 4 and parts[:2] == ["api", "cases"]
                    and parts[3] == "chat" and self.demo_chat_allowed):
                authorization = next(
                    (value for name, value in scope.get("headers", []) if name == b"authorization"),
                    b"",
                ).decode("latin-1")
                if authorization.startswith("Bearer "):
                    token = authorization[7:]
                    if len(token) <= 128:
                        allow_demo_chat = self.demo_chat_allowed(parts[2], token)
            denial = self._preview_write_detail(method, path, allow_demo_chat=allow_demo_chat)
            if denial:
                await JSONResponse({"detail": denial}, status_code=403)(scope, receive, send)
                return
        method = scope.get("method", "")
        path = scope.get("path", "")
        parts = [part for part in path.strip("/").split("/") if part]
        if method == "POST" and len(parts) == 4 and parts[:2] == ["api", "cases"] \
                and parts[3] == "documents" and not self.uploads_enabled:
            detail = (
                "Document uploads are disabled until PATRA_REAL_DOCUMENTS_ENABLED=1 "
                "and PATRA_PRIVACY_REVIEWED=1."
            )
            await JSONResponse({"detail": detail}, status_code=403)(scope, receive, send)
            return
        limit = MAX_UPLOAD_BYTES + 16 * 1024 if scope["path"].endswith("/documents") else 48 * 1024
        seen = 0
        too_large = False

        async def bounded_receive():
            nonlocal seen, too_large
            message = await receive()
            seen += len(message.get("body", b""))
            if seen > limit:
                too_large = True
                raise HTTPException(413, "Request body exceeds the permitted size.")
            return message

        async def bounded_send(message):
            if too_large and message["type"] == "http.response.start":
                message = {**message, "status": 413}
            await send(message)

        for name, value in scope.get("headers", []):
            if name == b"content-length" and value.isdigit() and (len(value) > 12 or int(value) > limit):
                await JSONResponse({"detail": "Request body exceeds the permitted size."}, status_code=413)(scope, receive, send)
                return
        if scope.get("method") == "POST" and scope.get("path", "").endswith("/documents"):
            async with self.upload_slots:
                await self.app(scope, bounded_receive, bounded_send)
        else:
            await self.app(scope, bounded_receive, bounded_send)


def create_app(db_path: Path | None = None, today=None, provider=None, experiment=None, knowledge_dir=None):
    is_production = production_mode()
    retention_days = int(os.environ.get("PATRA_CASE_RETENTION_DAYS", "30"))
    db = CaseStore(Path(db_path or os.environ.get("PATRA_DB", ROOT / "data" / "cases.sqlite3")),
                   production=is_production, retention_days=retention_days)
    real_documents_enabled = real_document_uploads_enabled()

    def read_only_demo_chat_allowed(case_id: str, token: str):
        try:
            case, _version = db.read(case_id, token)
        except CaseNotFound:
            return False
        return case.get("read_only_demo") is True

    knowledge = Knowledge(Path(knowledge_dir or ROOT / "knowledge"))
    consultation = provider or provider_from_env()
    preview_consultation = LocalChecklist()
    day = today or (lambda: datetime.now(INDIA).date())
    local_expert_preview = os.environ.get("PATRA_LOCAL_EXPERT_PREVIEW") == "1"
    demo_lock = threading.Lock()
    demo_cache = None

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        if local_expert_preview:
            experiment_mode = (experiment.mode if experiment is not None else
                               os.environ.get("PATRA_EXPERIMENT_MODE", "unconfigured").strip().lower())
            if consultation.mode != "deterministic" or experiment_mode != "unconfigured":
                raise RuntimeError("Local Expert preview requires deterministic consultation and unconfigured experiments.")
        if experiment is None:
            application.state.experiment = ExperimentClient.from_env()
        else:
            application.state.experiment = experiment
        db.initialize()
        cleanup_task = asyncio.create_task(_sweep_expired_cases(db))
        try:
            yield
        finally:
            cleanup_task.cancel()
            await asyncio.gather(cleanup_task, return_exceptions=True)
            close = getattr(application.state.experiment, "close", None)
            if close:
                close()

    application = FastAPI(title="PatraPilot", version="0.2.0", lifespan=lifespan,
                          docs_url=None if is_production else "/docs",
                          redoc_url=None if is_production else "/redoc",
                          openapi_url=None if is_production else "/openapi.json")
    application.add_middleware(
        BodyLimit,
        read_only_preview=is_production and not real_documents_enabled,
        demo_chat_allowed=read_only_demo_chat_allowed,
        uploads_enabled=real_documents_enabled,
    )
    assets = FRONTEND_BUILD / "assets"
    if assets.is_dir():
        application.mount("/assets", StaticFiles(directory=assets), name="frontend-assets")

    @application.get("/", include_in_schema=False)
    def frontend():
        index = FRONTEND_BUILD / "index.html"
        if index.is_file():
            return FileResponse(index)
        return JSONResponse({"app": "PatraPilot", "api_docs": "/docs", "health": "/api/health"})

    @application.middleware("http")
    async def protect_responses(request: Request, call_next):
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; base-uri 'self'; object-src 'none'; frame-ancestors 'none'; "
            "form-action 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: blob:; font-src 'self' data:; connect-src 'self'"
        )
        if is_production and os.environ.get("PATRA_HTTPS_TERMINATED") == "1":
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response

    @application.exception_handler(CaseNotFound)
    async def missing_case(_request, _error):
        return JSONResponse({"detail": "Case could not be found."}, status_code=404)

    @application.exception_handler(CaseChanged)
    async def changed_case(_request, _error):
        return JSONResponse({"detail": "The case changed during consultation. Retry with the updated case."}, status_code=409)

    @application.exception_handler(ProviderError)
    async def unavailable_provider(_request, error):
        return JSONResponse({"detail": str(error)}, status_code=503)

    @application.exception_handler(ExperimentDegradedError)
    async def unavailable_experiment(_request, error):
        return JSONResponse({"detail": str(error)}, status_code=503)

    def document_for(case: dict, document_id: str):
        for document in case["documents"]:
            if document["id"] == document_id:
                return document
        raise HTTPException(404, "Document could not be found.")

    def ensure_mutable(case: dict):
        if is_production and case.get("synthetic_fixture"):
            raise HTTPException(403, "The built-in fictional example is read-only.")
        if is_production and not real_documents_enabled:
            raise HTTPException(403, "Case changes are disabled in this hosted preview.")

    def mutable_case(case_id: str, token: str):
        case, _version = db.read(case_id, token)
        ensure_mutable(case)
        return case

    def build_report(case):
        experiment_client = application.state.experiment
        # The post-hackathon default includes the founder-approved safety-net
        # tips as a separate optional layer. An active experiment still owns
        # the treatment split; unassigned/control cases do not inherit Expert.
        include_recommendations = local_expert_preview or experiment_client.mode == "unconfigured"
        if case.get("synthetic_fixture"):
            if experiment_client.mode == "fixture":
                preview = experiment_client.assignment_for_case(case["id"])
                include_recommendations = preview.variant == "expert"
            elif experiment_client.mode == "flagsmith" and case.get("experiment_enrollment"):
                assignment = case.get("experiment") or {}
                include_recommendations = (
                    consultation.mode != "deterministic"
                    and assignment.get("mode") == "flagsmith"
                    and assignment.get("variant") == "expert"
                    and assignment.get("exposed") is True
                )
        return knowledge.report(case, day(), include_recommendations=include_recommendations)

    def public_assignment(assignment):
        return {key: assignment[key] for key in ("variant", "mode", "exposed") if key in assignment} if assignment else None

    def case_view(case):
        return {"id": case["id"], "documents": case["documents"], "messages": case["messages"],
                "is_demo": case.get("synthetic_fixture", False),
                "experience_rating": case.get("experience_rating"),
                "experiment": public_assignment(case.get("experiment")),
                "profile": build_report(case)["profile"]}

    @application.get("/api/health")
    def health(request: Request):
        return {"status": "ok", "provider_mode": consultation.mode,
                "knowledge_version": knowledge.catalog["version"],
                "verified_source_count": sum(src.get("verification") == "verified" for src in knowledge.sources.values()),
                "experiment_mode": getattr(request.app.state.experiment, "mode", "unknown"),
                "local_expert_preview": local_expert_preview,
                "case_encryption": "AES-256-GCM",
                "case_storage_mode": "encrypted_case_store",
                "case_retention_days": db.retention_days,
                "upload_notice_version": UPLOAD_NOTICE_VERSION,
                "synthetic_only_uploads": not real_documents_enabled,
                "public_preview_read_only": is_production and not real_documents_enabled,
                "read_only_demo_chat": is_production and not real_documents_enabled}

    @application.post("/api/cases", status_code=201)
    def create_case(initial: CaseCreate | None = None):
        initial = initial or CaseCreate()
        if local_expert_preview and initial.enroll_experiment:
            raise HTTPException(422, "Experiment enrollment is disabled in local Expert preview.")
        if is_production and initial.synthetic:
            raise HTTPException(403, "Synthetic cases are created by the built-in fictional example.")
        if is_production and not real_documents_enabled:
            raise HTTPException(403, "Case creation is disabled in this read-only preview. Ask a general question or open the fictional example.")
        if initial.enroll_experiment and not initial.synthetic:
            raise HTTPException(422, "Experiment enrollment requires an explicitly synthetic case.")
        if is_production and not initial.synthetic and initial.fields:
            raise HTTPException(403, "This hosted preview accepts fictional cases only. Use the fictional example or ask a general question.")
        case, token = db.create(initial.fields, synthetic=initial.synthetic, enroll_experiment=initial.enroll_experiment)
        return {**case_view(case), "token": token}

    @application.post("/api/demo", status_code=201)
    def create_demo():
        nonlocal demo_cache
        if is_production:
            with demo_lock:
                if demo_cache is not None:
                    cached_case, cached_token = demo_cache
                    try:
                        # Expiry cleanup can remove the persisted sample while
                        # this process still holds its cached ID and token.
                        # Confirm it is live before returning the cached handle.
                        db.read(cached_case["id"], cached_token)
                    except CaseNotFound:
                        demo_cache = None
                if demo_cache is None:
                    demo_cache = _make_demo_case()
                case, token = demo_cache
        else:
            case, token = _make_demo_case()
        return {**case_view(case), "token": token}

    def _make_demo_case():
        documents = [{**extract(blob), "id": uuid4().hex, "corrections": {}}
                     for blob in demo_documents(day())]
        case, token = db.create({"employment_type": "other", "non_ecr": "yes", "non_ecr_basis": "education",
                                 "citizenship_basis": "birth"}, synthetic=True)

        def seed(current):
            current["documents"].extend(documents)
            current["read_only_demo"] = True

        return db.update(case["id"], token, seed), token

    @application.post("/api/general-chat")
    def general_chat(body: MessageRequest):
        # Public-preview questions are evaluated locally, returned to the
        # current browser, and never written to the case database or sent to a
        # hosted model. Follow-up history is intentionally not retained here.
        report = knowledge.report({"confirmed": {}, "documents": []}, day(), include_recommendations=False)
        history = [turn.model_dump() for turn in (body.history or [])]
        answer = preview_consultation.consult(report, history, body.message)
        answer["sources"] = knowledge.citations(answer["source_ids"])
        answer["experiment"] = None
        return answer

    @application.get("/api/cases/{case_id}")
    def get_case(case_id: str, token: Token):
        case, _version = db.read(case_id, token)
        return case_view(case)

    @application.put("/api/cases/{case_id}/experience-rating")
    def set_experience_rating(case_id: str, token: Token, update: ExperienceRatingUpdate):
        mutable_case(case_id, token)
        case = db.update(case_id, token, lambda current: current.__setitem__("experience_rating", update.rating))
        return {"experience_rating": case["experience_rating"]}

    @application.patch("/api/cases/{case_id}/profile")
    def update_profile(case_id: str, token: Token, update: ProfileUpdate):
        mutable_case(case_id, token)
        return case_view(db.update(case_id, token, lambda case: case["confirmed"].update(update.fields)))

    @application.delete("/api/cases/{case_id}", status_code=204)
    def delete_case(case_id: str, token: Token):
        mutable_case(case_id, token)
        db.delete(case_id, token)
        return Response(status_code=204)

    @application.post("/api/cases/{case_id}/documents", status_code=201)
    def upload(case_id: str, token: Token, file: Annotated[UploadFile, File()],
               upload_notice_acknowledged: Annotated[bool, Form()],
               upload_notice_version: Annotated[str, Form(pattern=r"^[a-z0-9-]{1,32}$")],
               document_type: Annotated[str | None, Form(pattern=r"^[a-z][a-z0-9_]{0,49}$")] = None):
        case, _version = db.read(case_id, token)
        if is_production and case.get("synthetic_fixture"):
            raise HTTPException(403, "The built-in fictional example is read-only.")
        if not real_documents_enabled:
            raise HTTPException(403, "Document uploads are disabled until privacy review is complete.")
        if not upload_notice_acknowledged or upload_notice_version != UPLOAD_NOTICE_VERSION:
            raise HTTPException(422, "Review and acknowledge the current upload notice before processing this file.")
        if len(case["documents"]) >= MAX_DOCUMENTS:
            raise HTTPException(409, "This case has reached the document limit.")
        data = file.file.read(MAX_UPLOAD_BYTES + 1)
        file.file.close()
        if not data:
            raise HTTPException(422, "Upload a non-empty PDF, PNG or JPEG file.")
        if len(data) > MAX_UPLOAD_BYTES:
            raise HTTPException(413, "Each document must be 8 MiB or smaller.")
        try:
            extraction = extract(data, document_type)
        except ExtractionError as exc:
            raise HTTPException(422, str(exc)) from exc
        document = {**extraction, "id": uuid4().hex, "corrections": {},
                    "added_at": datetime.now(timezone.utc).isoformat(),
                    "upload_notice_acknowledgement": {
                        "version": upload_notice_version,
                        "recorded_at": datetime.now(timezone.utc).isoformat(),
                    }}

        def append(current):
            if len(current["documents"]) >= MAX_DOCUMENTS:
                raise HTTPException(409, "This case has reached the document limit.")
            current["documents"].append(document)

        db.update(case_id, token, append)
        return document

    @application.patch("/api/cases/{case_id}/documents/{document_id}")
    def correct_document(case_id: str, document_id: str, token: Token, update: DocumentUpdate):
        mutable_case(case_id, token)
        def patch(case):
            document = document_for(case, document_id)
            document["corrections"].update(update.fields)
            if update.document_type:
                document.setdefault("original_type", document["type"])
                document["type"] = update.document_type
                document["type_method"] = "user_correction"

        current = db.update(case_id, token, patch)
        return document_for(current, document_id)

    @application.delete("/api/cases/{case_id}/documents/{document_id}", status_code=204)
    def delete_document(case_id: str, document_id: str, token: Token):
        mutable_case(case_id, token)
        def remove(case):
            case["documents"].remove(document_for(case, document_id))
            # Prior consultation may quote values from this document.
            case["messages"].clear()

        db.update(case_id, token, remove)
        db.checkpoint()
        return Response(status_code=204)

    @application.get("/api/cases/{case_id}/report")
    def report(case_id: str, token: Token):
        case, _version = db.read(case_id, token)
        return build_report(case)

    @application.post("/api/cases/{case_id}/chat")
    def chat(case_id: str, token: Token, body: MessageRequest, request: Request):
        case, version = db.read(case_id, token)
        if is_production and not real_documents_enabled and case.get("read_only_demo") is True:
            report = build_report(case)
            history = [turn.model_dump() for turn in (body.history or [])]
            answer = preview_consultation.consult(report, history, body.message)
            answer["sources"] = knowledge.citations(answer["source_ids"])
            answer["experiment"] = None
            return answer
        ensure_mutable(case)
        if body.history is not None:
            raise HTTPException(422, "Client history is only accepted for stateless preview chat.")
        if getattr(consultation, "hosted", consultation.mode in {"gemini", "orcarouter"}) and not case.get("synthetic_fixture"):
            raise HTTPException(422, "Hosted consultation is available for explicitly fictional test cases. Document comparison and the checklist are local.")
        assignment = case.get("experiment") if consultation.mode != "deterministic" else None
        if consultation.mode != "deterministic" and assignment is None and case.get("experiment_enrollment"):
            raw_assignment = request.app.state.experiment.assignment_for_case(case_id)
            new_assignment = raw_assignment if isinstance(raw_assignment, dict) else vars(raw_assignment)
            db.update(case_id, token, lambda current: current.setdefault("experiment", new_assignment))
            case, version = db.read(case_id, token)
            assignment = case["experiment"]
        report = build_report(case)
        answer = consultation.consult(report, case["messages"], body.message)
        answer["sources"] = knowledge.citations(answer["source_ids"])
        answer["experiment"] = public_assignment(assignment)

        def remember(current):
            added_at = datetime.now(timezone.utc).isoformat()
            current["messages"].extend([{"role": "user", "content": body.message, "added_at": added_at},
                                        {"role": "assistant", "content": answer["answer"],
                                         "sources": answer["sources"], "mode": answer["mode"], "added_at": added_at}])
            current["messages"] = current["messages"][-MAX_MESSAGES:]

        db.update(case_id, token, remember, version)
        return answer

    return application


app = create_app()
