from pydantic import BaseModel, Field
from openai import OpenAI

import config


class ClaimDetails(BaseModel):
    claimant_name: str = Field(description="Full name of the person filing the claim")
    policy_number: str | None = Field(default=None, description="Insurance policy or member ID")
    policy_type: str = Field(
        description="Type of insurance: auto, health, or unknown"
    )
    incident_date: str | None = Field(default=None, description="Date of incident or service")
    incident_description: str = Field(description="What happened — summary of the claim")
    claim_amount: float | None = Field(default=None, description="Requested reimbursement amount in USD")
    location: str | None = Field(default=None, description="Where the incident occurred")
    documents_mentioned: list[str] = Field(
        default_factory=list,
        description="Documents the claimant attached or mentioned (police report, photos, bills, etc.)",
    )
    attachments_received: list[str] = Field(
        default_factory=list,
        description="Filenames of attachments successfully processed",
    )
    additional_notes: str | None = Field(default=None, description="Any other relevant details")


class ClaimParser:
    """Extract structured claim data from raw email text using OpenAI."""

    def __init__(self) -> None:
        if not config.OPENAI_API_KEY:
            raise ValueError("OPENAI_API_KEY is required.")
        self._client = OpenAI(api_key=config.OPENAI_API_KEY)

    def parse(
        self,
        subject: str,
        body: str,
        sender: str,
        attachment_text: str = "",
        attachment_files: list[str] | None = None,
    ) -> ClaimDetails:
        attachment_section = ""
        if attachment_text:
            attachment_section = f"""
ATTACHMENT CONTENTS (extracted from PDFs and images):
{attachment_text}
"""
        if attachment_files:
            attachment_section += f"\nProcessed attachment files: {', '.join(attachment_files)}\n"

        prompt = f"""Extract insurance claim details from this email and its attachments.

Email subject: {subject}
Sender: {sender}

Email body:
{body}
{attachment_section}
Use information from BOTH the email body AND attachment contents. Attachment text may include
handwritten or scanned details (police reports, repair estimates, medical bills, damage photos).
If the email body is brief but attachments contain the real claim details, prioritize attachment data.

Return structured claim information. If a field is not mentioned, use null or "unknown" as appropriate.
Infer policy_type from context (auto vs health).
List all document types found in attachments_received (use the processed filenames)."""

        response = self._client.beta.chat.completions.parse(
            model=config.OPENAI_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are an insurance claims intake specialist. "
                        "Extract accurate structured data from claimant emails and attachments "
                        "(PDFs, scanned forms, photos of documents)."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            response_format=ClaimDetails,
        )

        parsed = response.choices[0].message.parsed
        if parsed is None:
            raise ValueError("Failed to parse claim details from email.")
        return parsed

    def to_search_query(self, claim: ClaimDetails) -> str:
        """Build a RAG retrieval query from parsed claim fields."""
        parts = [
            f"Policy type: {claim.policy_type}",
            f"Incident: {claim.incident_description}",
        ]
        if claim.claim_amount is not None:
            parts.append(f"Claim amount: ${claim.claim_amount:,.2f}")
        if claim.documents_mentioned:
            parts.append(f"Documents: {', '.join(claim.documents_mentioned)}")
        if claim.attachments_received:
            parts.append(f"Attachments: {', '.join(claim.attachments_received)}")
        if claim.additional_notes:
            parts.append(claim.additional_notes)
        return " | ".join(parts)
