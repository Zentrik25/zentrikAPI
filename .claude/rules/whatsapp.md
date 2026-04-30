# WhatsApp Integration Conventions

## Webhook

- Meta sends POST to `/whatsapp/webhook` with `x-hub-signature-256`
- Verify signature using app secret + SHA256 HMAC — reject invalid signatures with 403
- GET requests with `hub.mode=subscribe` → verify token challenge
- Respond 200 quickly — heavy processing to background tasks

## Message Format

Meta sends:
```json
{
  "object": "whatsapp_business_account",
  "entry": [{
    "changes": [{
      "value": {
        "messaging_product": "whatsapp",
        "metadata": { "phone_number_id": "..." },
        "messages": [{
          "from": "263...",
          "id": "wamid...",
          "type": "text",
          "text": { "body": "..." }
        }]
      }
    }]
  }]
}
```

## Supported Message Types

- `text` — process directly
- `image`, `audio`, `video`, `document` — download media, then process
- `interactive` — button replies, list replies
- `location` — store coordinates
- `unsupported` — log, optionally notify

## Sending

- POST to `https://graph.facebook.com/v21.0/{phone_number_id}/messages`
- Auth: Bearer token (system user access token)
- Queue via Celery, don't block on send
- Handle rate limits (Meta: ~80 msgs/sec per phone number)

## Templates

- Marketing/utility templates require Meta approval
- Template namespace: `${namespace}_${template_name}`
- Language: match customer's detected language

## Config

- `WHATSAPP_APP_SECRET` — for webhook signature verification
- `WHATSAPP_VERIFY_TOKEN` — for webhook challenge
- `META_SYSTEM_USER_TOKEN` — for sending messages
- `WHATSAPP_PHONE_NUMBER_ID` — default sender
- All stored per-tenant in `whatsapp_configs` table
