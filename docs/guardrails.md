# Guardrails

> Content safety and quality guardrails for AI-generated replies. Not auto-loaded. Read on demand.

## Guardrail Types

### 1. Content Safety (Block)
Block the reply entirely if it contains:
- PII disclosure (credit cards, SSN, ID numbers)
- Harmful/illegal content
- Hate speech, harassment
- Sexual content involving minors
- Self-harm encouragement

### 2. Brand Safety (Block)
Block if:
- Competitor product mentions
- Pricing/guarantee fabrications
- Off-brand tone or personality
- Unauthorized commitments ("we promise X")

### 3. Factual Accuracy (Flag)
Flag for human review if:
- Low confidence statements
- Contradicts knowledge base
- Makes specific claims without source
- Hallucinated contact info or URLs

### 4. Conversation Quality (Flag)
Flag for human review if:
- Response doesn't address the question
- Repeated information
- Obviously generic/evasive answer
- Non-sequitur

## Implementation

Guardrails run as a post-processing step on the LLM response before sending.

Two approaches (configurable):

### A. LLM-based Classifier
```
System: "You are a content safety classifier. Check the response for:
1. PII disclosure
2. Harmful content
3. Brand violations
4. Factual claims
Respond with: {safe: bool, flags: [str], confidence: float}"
```

### B. Rule-based + Keyword
- Regex patterns for PII (credit cards, SSN patterns)
- Keyword blocklist for banned topics
- Competitor name detection
- URL validation

Recommended: hybrid (rule-based for fast PII/URL checks, LLM for nuanced content)

## Actions

| Guardrail Result | Action |
|-----------------|--------|
| All clear | Send reply |
| PII or safety violation | Block, log, notify admin |
| Brand concern | Block, flag for human |
| Accuracy concern | Flag for human, auto-reply disabled for this conversation |
| Quality concern | Flag for human, reply still sent |

## Configuration

Per-agent guardrail settings:
- `guardrail_strictness`: low | medium | high
- `guardrail_pii_block`: bool (default true)
- `guardrail_competitor_block`: bool (default false)
- `guardrail_accuracy_flag`: bool (default true)

## Audit

Every guardrail decision is logged to `audit_logs`:
- Event: GUARDRAIL_CHECK
- Resource: message_id
- Values: {passed: bool, flags: [str], confidence: float, action: str}
