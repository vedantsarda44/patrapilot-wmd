import os
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated
from uuid import uuid4

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles

from .consultation import ProviderError, provider_from_env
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
bearer = HTTPBearer(auto_error=False)


def case_token(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]):
    if credentials is None or len(credentials.credentials) > 128:
        raise HTTPException(404, "Case could not be found.")
    return credentials.credentials


Token = Annotated[str, Depends(case_token)]


class BodyLimit:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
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
        await self.app(scope, bounded_receive, bounded_send)


def create_app(db_path: Path | None = None, today=None, provider=None, experiment=None, knowledge_dir=None):
    db = CaseStore(Path(db_path or os.environ.get("PATRA_DB", ROOT / "data" / "cases.sqlite3")))
    knowledge = Knowledge(Path(knowledge_dir or ROOT / "knowledge"))
    consultation = provider or provider_from_env()
    day = today or (lambda: datetime.now(INDIA).date())
    local_expert_preview = os.environ.get("PATRA_LOCAL_EXPERT_PREVIEW") == "1"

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
        try:
            yield
        finally:
            close = getattr(application.state.experiment, "close", None)
            if close:
                close()

    application = FastAPI(title="PatraPilot", version="0.1.0", lifespan=lifespan)
    application.add_middleware(BodyLimit)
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

    def build_report(case):
        if local_expert_preview:
            return knowledge.report(case, day(), include_recommendations=True)
        experiment_client = application.state.experiment
        include_recommendations = False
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
                "local_expert_preview": local_expert_preview}

    @application.post("/api/cases", status_code=201)
    def create_case(initial: CaseCreate | None = None):
        initial = initial or CaseCreate()
        if local_expert_preview and initial.enroll_experiment:
            raise HTTPException(422, "Experiment enrollment is disabled in local Expert preview.")
        if initial.enroll_experiment and not initial.synthetic:
            raise HTTPException(422, "Experiment enrollment requires an explicitly synthetic case.")
        case, token = db.create(initial.fields, synthetic=initial.synthetic, enroll_experiment=initial.enroll_experiment)
        return {**case_view(case), "token": token}

    @application.post("/api/demo", status_code=201)
    def create_demo():
        documents = [{**extract(blob), "id": uuid4().hex, "corrections": {}}
                     for blob in demo_documents(day())]
        case, token = db.create({"employment_type": "other", "non_ecr": "yes", "non_ecr_basis": "education",
                                 "citizenship_basis": "birth"}, synthetic=True)

        def seed(current):
            current["documents"].extend(documents)

        return {**case_view(db.update(case["id"], token, seed)), "token": token}

    @application.get("/api/cases/{case_id}")
    def get_case(case_id: str, token: Token):
        case, _version = db.read(case_id, token)
        return case_view(case)

    @application.put("/api/cases/{case_id}/experience-rating")
    def set_experience_rating(case_id: str, token: Token, update: ExperienceRatingUpdate):
        case = db.update(case_id, token, lambda current: current.__setitem__("experience_rating", update.rating))
        return {"experience_rating": case["experience_rating"]}

    @application.patch("/api/cases/{case_id}/profile")
    def update_profile(case_id: str, token: Token, update: ProfileUpdate):
        return case_view(db.update(case_id, token, lambda case: case["confirmed"].update(update.fields)))

    @application.delete("/api/cases/{case_id}", status_code=204)
    def delete_case(case_id: str, token: Token):
        db.delete(case_id, token)
        return Response(status_code=204)

    @application.post("/api/cases/{case_id}/documents", status_code=201)
    def upload(case_id: str, token: Token, file: Annotated[UploadFile, File()],
               document_type: Annotated[str | None, Form(pattern=r"^[a-z][a-z0-9_]{0,49}$")] = None):
        case, _version = db.read(case_id, token)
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
                    "added_at": datetime.now(timezone.utc).isoformat()}

        def append(current):
            if len(current["documents"]) >= MAX_DOCUMENTS:
                raise HTTPException(409, "This case has reached the document limit.")
            current["documents"].append(document)

        db.update(case_id, token, append)
        return document

    @application.patch("/api/cases/{case_id}/documents/{document_id}")
    def correct_document(case_id: str, document_id: str, token: Token, update: DocumentUpdate):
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
        def remove(case):
            case["documents"].remove(document_for(case, document_id))
            # Prior consultation may quote values from this document.
            case["messages"].clear()

        db.update(case_id, token, remove)
        return Response(status_code=204)

    @application.get("/api/cases/{case_id}/report")
    def report(case_id: str, token: Token):
        case, _version = db.read(case_id, token)
        return build_report(case)

    @application.post("/api/cases/{case_id}/chat")
    def chat(case_id: str, token: Token, body: MessageRequest, request: Request):
        case, version = db.read(case_id, token)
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
