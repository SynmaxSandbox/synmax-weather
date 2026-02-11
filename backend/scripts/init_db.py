#!/usr/bin/env python
"""Initialize the database - create tables and verify connection."""

import asyncio
import sys
sys.path.insert(0, '.')

from app.core.config import settings
from app.core.database import db, Base

# Import all models so they're registered with Base
from app.models.data import WeatherData, GeographicRegion, DataSource, DataIngestionJob


async def init_database():
    """Initialize database and create all tables."""
    print(f"Connecting to database...")
    print(f"  URL: {settings.DATABASE_URL.replace(settings.DATABASE_URL.split(':')[2].split('@')[0], '****')}")

    try:
        # Initialize database (creates tables)
        await db.init()
        print("\nDatabase initialized successfully!")

        # List created tables
        print("\nTables created:")
        for table in Base.metadata.tables:
            print(f"  - {table}")

        # Test a simple query
        async for session in db.session():
            from sqlalchemy import text
            result = await session.execute(text("SELECT version()"))
            version = result.scalar()
            print(f"\nPostgreSQL version: {version}")

        print("\nDatabase connection test: PASSED")

    except Exception as e:
        print(f"\nError: {e}")
        print("\nTroubleshooting:")
        print("  1. Make sure PostgreSQL is running")
        print("  2. Verify the database 'synmax_weather' exists:")
        print("     $ createdb synmax_weather")
        print("  3. Check username/password in .env file")
        raise
    finally:
        await db.close()


if __name__ == "__main__":
    asyncio.run(init_database())
