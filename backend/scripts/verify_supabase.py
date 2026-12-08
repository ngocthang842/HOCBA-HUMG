import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import text
from app.db.session import engine


async def main() -> None:
    async with engine.connect() as c:
        majors = (await c.execute(text("SELECT count(*) FROM majors"))).scalar()
        roles = (await c.execute(text("SELECT code FROM roles ORDER BY level"))).scalars().all()
        combos = (await c.execute(text("SELECT count(*) FROM subject_combinations"))).scalar()
        profs = (await c.execute(text("SELECT count(*) FROM admission_profiles"))).scalar()
        docs = (await c.execute(text("SELECT count(*) FROM knowledge_docs"))).scalar()
        mv = (await c.execute(text("SELECT total_profiles, approved_count, pending_count, need_update_count, human_correction_rate FROM mv_round_dashboard_stats"))).all()
        exts = (await c.execute(text("SELECT extname FROM pg_extension WHERE extname IN ('pgcrypto','unaccent','pg_trgm') ORDER BY extname"))).scalars().all()
        print(f"SUPABASE_POSTGRES_OK | majors={majors} | combos={combos} | profiles={profs} | faq_docs={docs} | roles={roles} | extensions={exts} | mv_stats={mv}")
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
