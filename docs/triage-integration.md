# Triage Module - Integration Contract

## Purpose
The triage module evaluates forensic analysis results and produces a priority classification with confidence and human-review requirements.

## Public Entry Point

Import:

    from app.services.triage.triage_service import run_triage_from_forensic_result

Function:

    run_triage_from_forensic_result(
        subject,
        forensic_result,
        company_claim_threshold=None,
        today=None
    )

## Input
- subject: Non-empty email subject.
- forensic_result: Validated ForensicAnalysisResult.
- company_claim_threshold: Optional monetary claim threshold.
- today: Optional date override for testing.

## Processing Behavior

| Forensic status | Gemini | Human review |
| COMPLETED | Runs | Conditional |
| PARTIAL | Runs | Mandatory |
| FAILED | Skipped | Mandatory |

### COMPLETED
Combines deterministic rules, Gemini classification, forensic findings, and confidence gating.

### PARTIAL
Processes available findings but always requires human review.

### FAILED
Skips Gemini classification. Uses available deterministic signals, sets confidence to 0.0 and authenticity to UNVERIFIED, and requires human review.

## Output

Returns TriageOutput containing:
- priority: P0, P1, P2, or P3.
- confidence: Classification confidence.
- authenticity: Authenticity assessment.
- reasons: Reasons supporting the decision.
- requires_human_review: Whether manual review is required.
- review_reasons: Findings requiring attention.
- identifier_reviews: Identifier verification results.

## Example

    result = run_triage_from_forensic_result(
        subject=email_subject,
        forensic_result=forensic_analysis_result,
    )

    print(result.priority)
    print(result.confidence)
    print(result.requires_human_review)
    print(result.review_reasons)

## Integration Notes
1. Supply a validated ForensicAnalysisResult.
2. Preserve human-review requirements downstream.
3. Do not treat an unverified result as proof of authenticity.
4. Monetary thresholds must use a currency compatible with the extracted claims.
5. The service is currently standalone and is not yet connected to the shared ingestion/Celery pipeline.

## Testing

Run the full test suite:

    python -m pytest -v