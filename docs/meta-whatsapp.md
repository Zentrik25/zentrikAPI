# Meta WhatsApp Integration

> Detailed WhatsApp Cloud API integration guide. Not auto-loaded. Read on demand.

## Overview

Meta's WhatsApp Cloud API allows businesses to send and receive WhatsApp messages via a REST API. Zentrik uses it as the primary messaging channel.

## Prerequisites

- Meta Business Account (or create via embedded signup)
- WhatsApp Business Account (WABA)
- Phone number registered with WhatsApp Business
- System user access token (permanent, with `whatsapp_business_messaging` permission)

## Embedded Signup Flow

See `app/modules/onboarding/` for implementation.

1. User clicks "Connect WhatsApp" in Zentrik dashboard
2. Redirected to Meta OAuth: `https://www.facebook.com/v21.0/dialog/oauth?...`
3. User authorizes Zentrik to access their WABA
4. Meta redirects back to `GET /onboarding/meta/callback?code=...`
5. Zentrik exchanges code for system user access token
6. User selects WABA and phone number
7. Zentrik subscribes to webhooks
8. Webhook verified → onboarding complete

## Webhook

### Verification (GET)
```
GET /whatsapp/webhook?hub.mode=subscribe&hub.challenge=CHALLENGE&hub.verify_token=TOKEN
```
- Compare `hub.verify_token` with `WHATSAPP_VERIFY_TOKEN`
- If match: respond with `hub.challenge` as plain text
- If mismatch: 403

### Events (POST)
```
POST /whatsapp/webhook
Header: x-hub-signature-256: sha256=<HMAC>
```
- Verify signature: SHA256 HMAC of request body using `WHATSAPP_APP_SECRET`
- Respond 200 within seconds

### Event Types Handled

| Event | Action |
|-------|--------|
| `messages` | Process text, download media, trigger AI reply |
| `message_status` | Update delivery/read status in DB |

## Sending Messages

```
POST https://graph.facebook.com/v21.0/{phone_number_id}/messages
Authorization: Bearer {access_token}
Content-Type: application/json
```

### Text Message
```json
{
  "messaging_product": "whatsapp",
  "recipient_type": "individual",
  "to": "263...",
  "type": "text",
  "text": {"preview_url": false, "body": "Hello from Zentrik!"}
}
```

### Media Message
```json
{
  "messaging_product": "whatsapp",
  "to": "263...",
  "type": "image",
  "image": {"id": "media_id"}
}
```

### Interactive (Buttons)
```json
{
  "messaging_product": "whatsapp",
  "to": "263...",
  "type": "interactive",
  "interactive": {
    "type": "button",
    "body": {"text": "Choose option:"},
    "action": {
      "buttons": [
        {"type": "reply", "reply": {"id": "yes", "title": "Yes"}},
        {"type": "reply", "reply": {"id": "no", "title": "No"}}
      ]
    }
  }
}
```

## Rate Limits

- ~80 messages/second per phone number
- 250 messages/second per WABA (soft limit)
- Burst: 1000/sec short bursts
- Implement exponential backoff on 429 responses

## Media Handling

- Download media via `GET /v21.0/{media_id}` → get download URL
- Supported: images (JPEG, PNG), audio (OGG, MP3), video (MP4), documents (PDF)
- Max 64MB per media file
- Store in Supabase Storage or S3, reference by URL in `whatsapp_messages`

## Message Templates

- Required for marketing and utility messages outside 24h customer service window
- Template namespace: from WABA settings
- Create/update via Meta Business Manager or API
- Submit for review before use

## Testing

- Meta provides test phone numbers: `https://developers.facebook.com/docs/whatsapp/cloud-api/test-numbers`
- Webhook testing: `ngrok` to expose local server, configure in Meta App dashboard
- Test mode vs live: separate app credentials

## References

- [Meta WhatsApp Cloud API Docs](https://developers.facebook.com/docs/whatsapp/cloud-api)
- [Webhook Setup](https://developers.facebook.com/docs/whatsapp/cloud-api/webhooks)
- [Embedded Signup](https://developers.facebook.com/docs/whatsapp/embedded-signup)
