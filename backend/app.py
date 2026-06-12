from datetime import datetime
from pathlib import Path
from typing import List, Optional

import chromadb
from chromadb.utils import embedding_functions
from fastapi import FastAPI
from pydantic import BaseModel, Field


app = FastAPI(
    title="Insurance Claim Agent API",
    description="RAG-based insurance claim validation API using ChromaDB",
    version="1.0.0",
)

# -------------------------------------------------------------------
# ChromaDB setup
# -------------------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = BASE_DIR.parent
KB_DIR = PROJECT_DIR / "knowledge_base"

client = chromadb.Client()
embedding_function = embedding_functions.DefaultEmbeddingFunction()

collection = client.get_or_create_collection(
    name="insurance_kb",
    embedding_function=embedding_function,
)


def load_knowledge_base() -> None:
    if not KB_DIR.exists():
        print(f"Knowledge base folder not found: {KB_DIR}")
        return

    docs = []
    ids = []

    for index, file_path in enumerate(KB_DIR.glob("*.md")):
        content = file_path.read_text(encoding="utf-8")

        if content.strip():
            docs.append(content)
            ids.append(f"doc_{index}_{file_path.stem}")

    if not docs:
        print("No markdown files found in knowledge_base folder.")
        return

    existing_count = collection.count()

    if existing_count == 0:
        collection.add(documents=docs, ids=ids)
        print(f"Loaded {len(docs)} documents into ChromaDB.")
    else:
        print(f"ChromaDB already contains {existing_count} documents.")


load_knowledge_base()


# -------------------------------------------------------------------
# Request model
# -------------------------------------------------------------------

class ClaimData(BaseModel):
    claim_id: Optional[str] = ""
    policy_number: Optional[str] = ""
    claimant_name: Optional[str] = ""
    phone: Optional[str] = ""
    email: Optional[str] = ""
    vehicle_number: Optional[str] = ""
    incident_date: Optional[str] = ""
    submission_date: Optional[str] = ""
    claim_type: Optional[str] = ""
    estimated_amount_lkr: Optional[float] = 0
    incident_location: Optional[str] = ""
    description: Optional[str] = ""
    detected_exclusion_terms: List[str] = Field(default_factory=list)
    missing_fields: List[str] = Field(default_factory=list)
    confidence_score: Optional[float] = 0.0


# -------------------------------------------------------------------
# Static business rules
# -------------------------------------------------------------------

COVERAGE_LIMITS = {
    "accident_damage": 500000,
    "theft": 1200000,
    "flood_damage": 700000,
    "fire_damage": 900000,
    "third_party_damage": 300000,
}

KNOWN_POLICIES = {
    "POL-1001": {
        "name": "Kavindhya Perera",
        "vehicle": "CAB-1234",
        "status": "Active",
    },
    "POL-1002": {
        "name": "Nimal Fernando",
        "vehicle": "WP-7788",
        "status": "Active",
    },
    "POL-1003": {
        "name": "Ayesha Silva",
        "vehicle": "CAD-9090",
        "status": "Active",
    },
    "POL-9999": {
        "name": "Test Expired",
        "vehicle": "EX-1111",
        "status": "Expired",
    },
}


REQUIRED_FIELDS = [
    "policy_number",
    "claimant_name",
    "vehicle_number",
    "incident_date",
    "submission_date",
    "claim_type",
    "estimated_amount_lkr",
]


# -------------------------------------------------------------------
# Helper functions
# -------------------------------------------------------------------

def retrieve_rag_evidence(claim: ClaimData) -> List[str]:
    query = (
        f"{claim.claim_type} "
        f"{claim.policy_number} "
        f"{claim.vehicle_number} "
        f"{claim.description}"
    )

    try:
        results = collection.query(query_texts=[query], n_results=3)
        documents = results.get("documents", [[]])[0]

        evidence = []
        for doc in documents:
            evidence.append(doc[:300].replace("\n", " "))

        return evidence

    except Exception as error:
        return [f"RAG retrieval failed: {str(error)}"]


def calculate_days_between(start_date: str, end_date: str) -> Optional[int]:
    try:
        start = datetime.strptime(start_date, "%Y-%m-%d").date()
        end = datetime.strptime(end_date, "%Y-%m-%d").date()
        return (end - start).days
    except ValueError:
        return None


def get_critical_missing_fields(missing_fields: List[str]) -> List[str]:
    return [field for field in missing_fields if field in REQUIRED_FIELDS]


# -------------------------------------------------------------------
# API endpoints
# -------------------------------------------------------------------

@app.get("/")
def root():
    return {
        "message": "Insurance Claim Agent API",
        "docs": "/docs",
        "validate_endpoint": "/validate-claim",
    }


@app.get("/health")
def health_check():
    return {
        "status": "running",
        "message": "Insurance Claim Agent API is active",
        "knowledge_base_path": str(KB_DIR),
        "knowledge_base_exists": KB_DIR.exists(),
        "documents_in_chroma": collection.count(),
    }


@app.post("/validate-claim")
def validate_claim(claim: ClaimData):
    reasons = []
    rag_evidence = retrieve_rag_evidence(claim)

    if claim.confidence_score < 0.85:
        reasons.append(f"Low confidence score: {claim.confidence_score}")

    critical_missing_fields = get_critical_missing_fields(claim.missing_fields)

    if critical_missing_fields:
        reasons.append(
            f"Missing required fields: {', '.join(critical_missing_fields)}"
        )

    policy = KNOWN_POLICIES.get(claim.policy_number)

    if not policy:
        reasons.append(f"Policy number {claim.policy_number} not found")
    else:
        rag_evidence.append(
            f"{claim.policy_number} found. Policy status: {policy['status']}."
        )

        if policy["status"] == "Expired":
            reasons.append(f"Policy {claim.policy_number} is expired")

        if claim.vehicle_number and claim.vehicle_number != policy["vehicle"]:
            reasons.append(
                f"Vehicle {claim.vehicle_number} does not match policy. "
                f"Expected vehicle: {policy['vehicle']}."
            )

    coverage_limit = COVERAGE_LIMITS.get(claim.claim_type)

    if coverage_limit:
        if claim.estimated_amount_lkr > coverage_limit:
            reasons.append(
                f"Claim amount LKR {claim.estimated_amount_lkr:,.0f} exceeds "
                f"{claim.claim_type} coverage limit of LKR {coverage_limit:,.0f}"
            )
        else:
            rag_evidence.append(
                f"{claim.claim_type} amount is within coverage limit of "
                f"LKR {coverage_limit:,.0f}."
            )

    if claim.incident_date and claim.submission_date:
        days_difference = calculate_days_between(
            claim.incident_date,
            claim.submission_date,
        )

        if days_difference is not None:
            if days_difference > 14:
                reasons.append(
                    f"Submitted {days_difference} days after incident. "
                    "Allowed submission period is 14 days."
                )
            else:
                rag_evidence.append(
                    f"Claim submitted within allowed period: {days_difference} days."
                )

    if claim.detected_exclusion_terms:
        reasons.append(
            f"Exclusion terms detected: {', '.join(claim.detected_exclusion_terms)}"
        )

    if reasons:
        decision = "REVIEW"
        confidence = round(
            max(0.3, claim.confidence_score - 0.1 * len(reasons)),
            2,
        )
    else:
        decision = "APPROVED"
        confidence = round(claim.confidence_score, 2)
        reasons = [
            "Policy number found and active.",
            "Vehicle number matches policy.",
            f"Amount is within {claim.claim_type} coverage limit.",
            "Claim submitted within allowed period.",
            "No exclusion terms detected.",
            "All required fields are present.",
        ]

    return {
        "claim_id": claim.claim_id,
        "policy_number": claim.policy_number,
        "decision": decision,
        "confidence": confidence,
        "reasons": reasons,
        "rag_evidence": rag_evidence,
    }
