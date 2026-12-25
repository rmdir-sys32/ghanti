import { put } from '@vercel/blob';

export default async function handler(req, res) {
  if (req.method !== 'POST') return res.status(405).json({ error: 'Method not allowed' });
  const email = ((req.body && req.body.email) || '').trim().toLowerCase();
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) return res.status(400).json({ error: 'Invalid email' });
  try {
    const name = `waitlist/${Date.now()}-${Math.random().toString(36).slice(2, 10)}.json`;
    const joinedAt = new Date().toISOString();
    await put(name, JSON.stringify({ email, joinedAt }), {
      access: 'private',
      contentType: 'application/json'
    });
    // Main database: SQLite on the VM. Blob above stays as backup,
    // so a VM outage never loses a signup.
    try {
      await fetch('https://ghanti.pi4labs.xyz/api/waitlist', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email })
      });
    } catch {}
    // Mirror to private Google Sheet for easy viewing. Blob is source of
    // truth: sheet failure must never block a signup.
    if (process.env.WAITLIST_SHEET_WEBHOOK_URL) {
      try {
        await fetch(process.env.WAITLIST_SHEET_WEBHOOK_URL, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ email, joinedAt, secret: process.env.WAITLIST_SHEET_SECRET || '' })
        });
      } catch {}
    }
    return res.status(200).json({ ok: true });
  } catch (e) {
    return res.status(500).json({ error: 'Could not save' });
  }
}
