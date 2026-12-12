from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints


FieldName = Literal[
    "applicant_name", "given_name", "surname", "date_of_birth", "father_name", "mother_name", "spouse_name",
    "present_address", "pin", "application_type", "scheme", "appointment_date",
    "appointment_location", "reissue_reason", "employment_type", "marital_status",
    "place_of_birth", "non_ecr", "non_ecr_basis", "address_changed", "particulars_changed",
    "applicant_name_change", "relative_name_change", "rpo_address_jurisdiction",
    "fresh_name_change_type", "reissue_name_change_type", "relative_name_change_type",
    "reissue_particular_change_type",
    "expiry_over_three_years", "citizenship_basis", "minor_situation", "minor_adoption_route",
    "minor_parental_consent", "minor_parent_passport_status", "minor_validity",
    "passport_number_readable", "passport_name_legible", "passport_photo_intact",
    "passport_damaged_beyond_recognition", "old_passport_copy_available",
    "tatkaal_background_screen", "tatkaal_origin_screen", "tatkaal_fresh_category_screen",
    "tatkaal_reissue_change_screen", "tatkaal_minor_annexure_c_screen",
]
FieldValue = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class RequestModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ChatHistoryTurn(RequestModel):
    role: Literal["user", "assistant"]
    content: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]


class ProfileUpdate(RequestModel):
    fields: dict[FieldName, FieldValue | None] = Field(default_factory=dict)


class CaseCreate(ProfileUpdate):
    synthetic: bool = False
    enroll_experiment: bool = False


class DocumentUpdate(ProfileUpdate):
    fields: dict[FieldName | Literal["holder_name", "holder_date_of_birth", "document_address", "objection_code"],
                 FieldValue | None] = Field(default_factory=dict)
    document_type: Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{0,49}$")] | None = None


class MessageRequest(RequestModel):
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=3000)]
    history: list[ChatHistoryTurn] | None = Field(default=None, max_length=6)


class ExperienceRatingUpdate(RequestModel):
    rating: Annotated[int, Field(strict=True, ge=1, le=5)]
