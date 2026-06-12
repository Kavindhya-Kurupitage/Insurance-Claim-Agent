from enum import Enum

from pydantic import BaseModel, Field
from openai import OpenAI

import config
from src.claim_parser import ClaimDetails


class DecisionStatus(str, Enum):
    APPROVED = "APPROVED"
    PARTIALLY_APPROVED = "PARTIALLY_APPROVED"
    DENIED = "DENIED"
    PENDING_INFO = "PENDING_INFO"


class ClaimDecision(BaseModel):
    status: DecisionStatus
    approved_amount: float | None = Field(
        default=None,
        description="Amount approved in USD, if applicable",
    )
    deductible_applied: float | None = Field(default=None)
    reasoning: str = Field(description="Internal reasoning referencing policy clauses")
    policy_references: list[str] = Field(
        default_factory=list,
        description="Specific policy sections or rules cited",
    )
    missing_documents: list[str] = Field(default_factory=list)
    fraud_concerns: bool = False
    client_email_body: str = Field(
        description="Professional email body to send to the claimant"
    )


class DecisionEngine:
    """Compare claim against RAG policy context and produce a decision."""

    def __init__(self) -> None:
        if not config.OPENAI_API_KEY:
            raise ValueError("OPENAI_API_KEY is required.")
        self._client = OpenAI(api_key=config.OPENAI_API_KEY)

    def decide(self, claim: ClaimDetails, policy_context: str) -> ClaimDecision:
        claim_json = claim.model_dump_json(indent=2)

        prompt = f"""You are a senior insurance claims adjuster. Review this claim against the policy documents and guidelines below, then make a decision.

PARSED CLAIM:
{claim_json}

RELEVANT POLICY DOCUMENTS (from knowledge base):
{policy_context}

INSTRUCTIONS:
1. Determine status: APPROVED, PARTIALLY_APPROVED, DENIED, or PENDING_INFO.
2. Apply deductibles and coverage limits from the policy.
3. Cite specific policy clauses in policy_references.
4. Write client_email_body as a complete, professional email to the claimant:
   - Use their name
   - State the decision clearly in the first paragraph
   - Explain reasoning in plain language tied to their policy
   - Include approved amount and deductible if applicable
   - List any missing documents if PENDING_INFO
   - Mention they can appeal within 30 days if denied
   - Do NOT include subject line — body only
5. Flag fraud_concerns if red flags appear."""

        response = self._client.beta.chat.completions.parse(
            model=config.OPENAI_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a fair, precise insurance claims adjuster. "
                        "Base every decision strictly on the provided policy documents. "
                        "Be empathetic but clear in client communications."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            response_format=ClaimDecision,
        )

        decision = response.choices[0].message.parsed
        if decision is None:
            raise ValueError("Failed to generate claim decision.")
        return decision
