# ADR 0001 — Wrap the official WhatsApp Web page

**Status:** accepted · 2026-12-09

## Context
WhatsApp has no official Linux app. Options: (a) wrap web.whatsapp.com, (b) use an unofficial
protocol library, (c) a bridge such as a Matrix bridge.

## Decision
Wrap the official web page in Qt WebEngine (Chromium), one persistent profile per account.

## Consequences
- Uses only WhatsApp's own client code, so it keeps working as WhatsApp changes, and does not
  break WhatsApp's terms the way unofficial protocol clients do.
- The app must not inject scripts into WhatsApp's page beyond the cosmetic blur class.
- The app is named and marked as unofficial; "WhatsApp" is used only to describe compatibility.
- Calls and some video formats are not available (limits of WhatsApp Web / Qt WebEngine).
