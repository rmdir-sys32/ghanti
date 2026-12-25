# Supabase plan

One Supabase project for whole Ghanti: waitlist + backend data.
View tables in Supabase web Table Editor. No VM login to view DB.
Hackmuse queries via Supabase REST API, no browser.

## Tables
- waitlist: id, email unique, joined_at
- users: id, email unique, password_hash, created_at
- calls: id, user_id, summary, question, context, event, source, agent_name, status, user_response, transcript jsonb, created_at
- devices: id, user_id, name, api_key_hash, conditions jsonb, phone, created_at
- settings: user_id, owner_name, owner_phone, conditions jsonb

## Rules
- RLS enabled on every table, no public policies.
- Service-role key server-only: Vercel env + backend .env. Never browser, never chat, never git.
- Dashboard talks to FastAPI with JWT, never direct DB.
- Waitlist dual-write Blob + Supabase first, verify, then Supabase source.
- Backend stays SQLite during hackathon. Switch store layer after demo.

## Setup
1. Vercel -> ghanti -> Storage -> Create -> Supabase, connect project.
2. Run table SQL in Supabase SQL Editor (Hackmuse provides).
3. Env vars auto-added in Vercel. Backend .env gets connection string locally.
4. Hackmuse wires waitlist insert + members read, tests with sample signup.
