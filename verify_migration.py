"""
Quick script to verify the experience_level column exists in the database.
"""
from sqlalchemy import text, inspect
from app.database import engine
from app.models import Developer

def verify():
    """Verify that experience_level column exists."""
    print("Verifying database schema...")
    
    # Method 1: Check using SQLAlchemy inspector
    inspector = inspect(engine)
    columns = [col['name'] for col in inspector.get_columns('developers')]
    
    if 'experience_level' in columns:
        print("[OK] Column 'experience_level' exists in developers table")
        print(f"     All columns: {', '.join(columns)}")
        return True
    else:
        print("[ERROR] Column 'experience_level' NOT found in developers table")
        print(f"     Existing columns: {', '.join(columns)}")
        return False

if __name__ == "__main__":
    verify()
