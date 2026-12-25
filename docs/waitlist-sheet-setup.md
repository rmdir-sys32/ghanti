# Waitlist Google Sheet setup

Sheet (private, only Tabish): https://docs.google.com/spreadsheets/d/12BDGn9nWmDCn-oWbRyrvo2m2yw1M3ijxQiw-6qZoisw/edit

Blob stays source of truth. Sheet is only an easy-view mirror.

## One-time setup (Tabish, 2 minutes)
1. Open the sheet. Extensions -> Apps Script.
2. Paste the script below. Replace PASTE_LONG_RANDOM_SECRET with a long random secret you make up.
3. Deploy -> New deployment -> Web app. Execute as: Me. Who has access: Anyone.
   (Anyone can call the URL, but script rejects wrong secret.)
4. Copy the web app URL.
5. Vercel -> project ghanti -> Settings -> Environment Variables, add:
   - WAITLIST_SHEET_WEBHOOK_URL = web app URL
   - WAITLIST_SHEET_SECRET = same secret
6. Tell Hackmuse "push" so waitlist/api code deploys. New signups then appear in sheet.

## Apps Script
```js
const SECRET = 'PASTE_LONG_RANDOM_SECRET';
function doPost(e) {
  const data = JSON.parse(e.postData.contents);
  if (data.secret !== SECRET) return ContentService.createTextOutput('no');
  const sheet = SpreadsheetApp.getActiveSpreadsheet().getSheets()[0];
  sheet.appendRow([data.email, data.joinedAt]);
  return ContentService.createTextOutput('ok');
}
```

Existing Blob signups: backfill into sheet once after count/list is fetched.

## Instant API, no browser
Add Vercel env WAITLIST_ADMIN_SECRET (long random secret), push, then:

`curl https://tryghanti.vercel.app/api/members -H "x-admin-secret: YOUR_SECRET"`

Returns { count, members }. Count only: `/api/members?count=1`.
Wrong/no secret returns 401. Code: waitlist/api/members.txt, rename to members.js when pushing (PC blocks .js writes).
