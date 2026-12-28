"""Dead folder: storage moved to ghanti-backend/db.py (Neon only).

Kept as a pointer so old imports fail loudly instead of silently
using the removed SQLite store. Do not add code here.
"""

raise ImportError("models.store is dead; use db.py (Neon Postgres only)")
