"""Data models: the rulebook, the facts extracted from an application, and check results.

Models sent to the model as schemas (Rule, Rulebook, ApplicationFacts, Judgment) are strict-schema
friendly for OpenAI structured outputs: no free-form dicts, no non-null defaults, and dates as ISO
strings validated in code.
"""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

CheckType = Literal[
    "field_present",  # `field` must have a value
    "fields_equal",  # `field` and `other_field` must match (case/space-insensitive)
    "date_within_days_before",  # `field` date is 0..`days` days before `other_field` date
    "date_after",  # `field` date is strictly after `other_field` date
    "value_in_set",  # `field` value is one of `allowed_values`
    "list_contains",  # list at `field` contains `allowed_values[0]`
]
Status = Literal["pass", "fail", "refer", "not_applicable"]
Recommendation = Literal["approve", "reject", "refer"]


# ---------------------------------------------------------------- rulebook
class Rule(BaseModel):
    id: str = Field(description="Stable rule identifier, e.g. R01")
    clause: str = Field(description="Exact clause or section reference in the source regulation")
    title: str
    requirement: str = Field(description="The requirement as stated in the source, in plain words")
    source_quote: str = Field(description="Verbatim text copied from the source that this rule is based on")
    mode: Literal["deterministic", "judgment"] = Field(
        description="deterministic if a plain code check is enough; judgment if it needs reading and interpretation"
    )
    check: Optional[CheckType] = Field(default=None, description="Required when mode is deterministic")
    field: Optional[str] = Field(default=None, description="Dotted path into ApplicationFacts")
    other_field: Optional[str] = None
    days: Optional[int] = None
    allowed_values: Optional[list[str]] = None
    applies_if_field: Optional[str] = Field(default=None, description="Rule applies only when this field...")
    applies_if_in: Optional[list[str]] = Field(default=None, description="...has one of these values")
    blocking: bool = Field(description="True if a failure should lead to a reject recommendation")
    illustrative: bool = Field(description="True for demo rules not taken from a real regulation")


class Rulebook(BaseModel):
    source: str = Field(description="Title and version of the source regulation")
    reviewed: bool = Field(description="Set to true only after a human has checked every rule")
    reviewed_by: Optional[str] = Field(default=None, description="Name of the person who approved the rules")
    reviewed_on: Optional[str] = Field(default=None, description="ISO date of approval")
    rules: list[Rule]


# ---------------------------------------------------------------- application facts
class Shipment(BaseModel):
    importer: Optional[str] = None
    country_of_origin: Optional[str] = None
    product_category: Optional[str] = Field(default=None, description="meat, poultry, dairy, produce or bakery")
    arrival_date: Optional[str] = Field(default=None, description="ISO date YYYY-MM-DD")


class HealthCertificate(BaseModel):
    number: Optional[str] = None
    issuing_country: Optional[str] = Field(default=None, description="Country name in English")
    issue_date: Optional[str] = Field(default=None, description="ISO date YYYY-MM-DD")
    product_description: Optional[str] = None


class HalalCertificate(BaseModel):
    number: Optional[str] = None
    issuer: Optional[str] = None


class Invoice(BaseModel):
    consignee: Optional[str] = None
    product_description: Optional[str] = None


class Label(BaseModel):
    languages: list[str] = Field(description="ISO 639-1 codes of the languages printed on the label, e.g. ['en', 'ar']")
    claims: list[str]
    expiry_date: Optional[str] = Field(default=None, description="ISO date YYYY-MM-DD")


class ApplicationFacts(BaseModel):
    application_id: str
    shipment: Shipment
    health_certificate: Optional[HealthCertificate] = None
    halal_certificate: Optional[HalalCertificate] = None
    invoice: Optional[Invoice] = None
    label: Optional[Label] = None


# ---------------------------------------------------------------- results
class Judgment(BaseModel):
    verdict: Literal["pass", "fail", "unsure"]
    evidence_quote: str = Field(description="Short verbatim quote from the documents that supports the verdict")
    reason: str = Field(description="One sentence")


class RuleResult(BaseModel):
    rule_id: str
    clause: str
    status: Status
    evidence: str
    mode: Literal["deterministic", "judgment"]


class Usage(BaseModel):
    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    seconds: float = 0.0
    errors: int = 0
    served: dict[str, int] = Field(default_factory=dict, description="Model snapshot the provider served -> calls")

    def add(self, other: "Usage") -> None:
        self.calls += other.calls
        self.input_tokens += other.input_tokens
        self.output_tokens += other.output_tokens
        self.seconds += other.seconds
        self.errors += other.errors
        for name, n in other.served.items():
            self.served[name] = self.served.get(name, 0) + n


class Report(BaseModel):
    decision_id: str
    application_id: str
    recommendation: Recommendation
    security_flags: list[str] = Field(default_factory=list)
    results: list[RuleResult]
    rulebook_version: str
    model: Optional[str] = Field(default=None, description="Model name as configured")
    model_served: Optional[str] = Field(default=None, description="Exact snapshot(s) the provider reported serving")
    checked_at: str
    documents_sha256: str
    usage: Usage = Field(default_factory=Usage)
