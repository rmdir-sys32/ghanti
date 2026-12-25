export default async function handler(req, res) {
  if (req.method !== 'POST') return res.status(405).json({ error: 'Method not allowed' });
  const email = (req.body && req.body.email || '').trim().toLowerCase();
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) return res.status(400).json({ error: 'Invalid email' });
  const base = process.env.AIRTABLE_BASE_ID;
  const table = process.env.AIRTABLE_TABLE || 'Waitlist';
  const token = process.env.AIRTABLE_TOKEN;
  if (!base || !token) return res.status(500).json({ error: 'Waitlist not configured' });
  const r = await fetch(`https://api.airtable.com/v0/${base}/${encodeURIComponent(table)}`, {
    method: 'POST',
    headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
    body: JSON.stringify({ records: [{ fields: { Email: email } }] })
  });
  if (!r.ok) return res.status(502).json({ error: 'Could not save' });
  return res.status(200).json({ ok: true });
}
