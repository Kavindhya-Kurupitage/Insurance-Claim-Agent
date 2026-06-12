import logging
import time

from src.attachment_processor import AttachmentProcessor
from src.claim_parser import ClaimParser
from src.decision_engine import ClaimDecision, DecisionEngine
from src.email_client import GmailClient, IncomingEmail, ProcessedEmailTracker
from src.rag_store import RAGStore

logger = logging.getLogger(__name__)


class InsuranceClaimAgent:
    """Orchestrates: read email → extract attachments → parse → RAG → decide → reply."""

    def __init__(self) -> None:
        self.gmail = GmailClient()
        self.attachments = AttachmentProcessor()
        self.parser = ClaimParser()
        self.rag = RAGStore()
        self.engine = DecisionEngine()
        self.tracker = ProcessedEmailTracker()

    def _build_claim_content(self, email: IncomingEmail) -> tuple[str, list[str]]:
        attachment_result = self.attachments.extract(email.attachments)

        if email.attachments:
            logger.info(
                "Attachments: %d received, %d processed, %d skipped",
                len(email.attachments),
                len(attachment_result.processed_files),
                len(attachment_result.skipped_files),
            )
            for skipped in attachment_result.skipped_files:
                logger.warning("Skipped attachment: %s", skipped)

        return attachment_result.combined_text, attachment_result.processed_files

    def process_email(self, email: IncomingEmail) -> ClaimDecision:
        logger.info("Processing claim email from %s — %s", email.sender, email.subject)

        attachment_text, attachment_files = self._build_claim_content(email)

        claim = self.parser.parse(
            email.subject,
            email.body,
            email.sender,
            attachment_text=attachment_text,
            attachment_files=attachment_files,
        )
        logger.info(
            "Parsed claim: %s | type=%s | amount=%s",
            claim.claimant_name,
            claim.policy_type,
            claim.claim_amount,
        )

        query = self.parser.to_search_query(claim)
        chunks = self.rag.retrieve(query, top_k=5)
        context = self.rag.format_context(chunks)
        logger.info("Retrieved %d policy chunks from RAG", len(chunks))

        decision = self.engine.decide(claim, context)
        logger.info("Decision: %s", decision.status.value)

        status_label = decision.status.value.replace("_", " ").title()
        reply_subject = f"Insurance Claim Decision — {status_label}"

        self.gmail.send_reply(
            to=email.reply_to,
            subject=reply_subject,
            body=decision.client_email_body,
            thread_id=email.thread_id,
        )
        logger.info("Sent decision email to %s", email.reply_to)

        self.gmail.mark_as_read(email.message_id)
        self.tracker.mark_processed(email.message_id)

        return decision

    def run_once(self) -> int:
        """Check inbox once and process new claim emails. Returns count processed."""
        emails = self.gmail.fetch_unread_claims()
        processed = 0

        for email in emails:
            if self.tracker.is_processed(email.message_id):
                logger.debug("Skipping already processed email %s", email.message_id)
                continue
            try:
                self.process_email(email)
                processed += 1
            except Exception:
                logger.exception("Failed to process email %s", email.message_id)

        return processed

    def run_forever(self, interval_seconds: int | None = None) -> None:
        """Poll Gmail continuously for new claim emails."""
        interval = interval_seconds or __import__("config").POLL_INTERVAL_SECONDS
        logger.info("Agent started — polling every %ds", interval)

        while True:
            try:
                count = self.run_once()
                if count:
                    logger.info("Processed %d claim(s) this cycle", count)
            except Exception:
                logger.exception("Error during polling cycle")
            time.sleep(interval)
