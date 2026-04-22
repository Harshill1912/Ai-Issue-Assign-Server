"""
Migration script to add experience_level to developers table.
Run this once to update existing developers.

Usage:
    python -m app.migrations.add_experience_level
"""
from sqlalchemy import text
from app.database import engine

def migrate():
    """Add experience_level column and set default values."""
    try:
        with engine.begin() as conn:  # Use begin() for automatic commit
            # Add column if it doesn't exist (PostgreSQL syntax)
            conn.execute(text("""
                DO $$ 
                BEGIN
                    IF NOT EXISTS (
                        SELECT 1 FROM information_schema.columns 
                        WHERE table_name='developers' AND column_name='experience_level'
                    ) THEN
                        ALTER TABLE developers 
                        ADD COLUMN experience_level VARCHAR(20) DEFAULT 'mid';
                    END IF;
                END $$;
            """))
            print("[OK] Migration completed: experience_level added to developers table")
            print("  All existing developers set to 'mid' experience level")
            print("  You can update individual developers using the API or database")
    except Exception as e:
        # Fallback for SQLite or if column already exists
        try:
            with engine.begin() as conn:  # Use begin() for automatic commit
                conn.execute(text("""
                    ALTER TABLE developers 
                    ADD COLUMN experience_level VARCHAR(20) DEFAULT 'mid'
                """))
                print("[OK] Migration completed: experience_level added to developers table")
        except Exception as e2:
            if "duplicate column" in str(e2).lower() or "already exists" in str(e2).lower():
                print("[OK] Column already exists - migration not needed")
            else:
                print(f"[ERROR] Migration error: {e2}")
                print("  You may need to run this manually in your database")
                raise

if __name__ == "__main__":
    migrate()
