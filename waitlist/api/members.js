import { list } from '@vercel/blob';

// Private admin API: instant waitlist data, no browser needed.
// GET /api/members with header x-admin-secret: <WAITLIST_ADMIN_SECRET>
// Returns { count, members: [{ email, joinedAt }] }. Add ?count=1 for count only.
export default async function handler(req, res) {
  if (req.method !== 'GET') return res.status(405).json({ error: 'Method not allowed' });
  const secret = process.env.WAITLIST_ADMIN_SECRET;
  if (!secret) return res.status(503).json({ error: 'Admin secret not set' });
  if (req.headers['x-admin-secret'] !== secret) return res.status(401).json({ error: 'Unauthorized' });
  try {
    const blobs = [];
    let cursor;
    do {
      const page = await list({ prefix: 'waitlist/', cursor });
      blobs.push(...page.blobs);
      cursor = page.hasMore ? page.cursor : undefined;
    } while (cursor);
    if (req.query && req.query.count) return res.status(200).json({ count: blobs.length });
    const members = [];
    for (const blob of blobs) {
      try {
        const r = await fetch(blob.downloadUrl, {
          headers: { Authorization: `Bearer ${process.env.BLOB_READ_WRITE_TOKEN}` }
        });
        if (r.ok) members.push(await r.json());
      } catch {}
    }
    members.sort((a, b) => String(a.joinedAt).localeCompare(String(b.joinedAt)));
    return res.status(200).json({ count: members.length, members });
  } catch (e) {
    return res.status(500).json({ error: 'Could not read waitlist' });
  }
}
