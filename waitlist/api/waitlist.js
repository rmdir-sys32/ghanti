import { put } from '@vercel/blob';

export default async function handler(req, res) {
  if (req.method !== 'POST') return res.status(405).json({ error: 'Method not allowed' });
  const email = ((req.body && req.body.email) || '').trim().toLowerCase();
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) return res.status(400).json({ error: 'Invalid email' });
  try {
    const name = `waitlist/${Date.now()}-${Math.random().toString(36).slice(2, 10)}.json`;
    await put(name, JSON.stringify({ email, joinedAt: new Date().toISOString() }), {
      access: 'private',
      contentType: 'application/json'
    });
    return res.status(200).json({ ok: true });
  } catch (e) {
    return res.status(500).json({ error: 'Could not save' });
  }
}
