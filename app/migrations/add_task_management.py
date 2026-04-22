"""
Migration script to add task management tables for Linear-like task platform.
Run this once to create all task-related tables.

Creates tables:
- tasks: Main task table with status workflow
- task_activities: Audit log for task changes
- pull_request_links: Links tasks to GitHub PRs
- task_comments: Task comments (reserved for future)
- workflow_settings: Global automation settings

Usage:
    python -m app.migrations.add_task_management
"""
from sqlalchemy import text
from app.database import engine

def migrate():
    """Create task management tables."""
    try:
        with engine.begin() as conn:
            
            # Create tasks table
            print("[RUNNING] Creating tasks table...")
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS tasks (
                    id SERIAL PRIMARY KEY,
                    task_key VARCHAR(20) UNIQUE NOT NULL,
                    title VARCHAR(255) NOT NULL,
                    description TEXT,
                    status VARCHAR(20) NOT NULL DEFAULT 'backlog',
                    priority VARCHAR(20) NOT NULL DEFAULT 'medium',
                    assignee_id INTEGER REFERENCES developers(id) ON DELETE SET NULL,
                    reporter_id INTEGER REFERENCES developers(id) ON DELETE SET NULL,
                    github_issue_id INTEGER,
                    github_pr_number INTEGER,
                    github_branch VARCHAR(255),
                    labels TEXT,
                    estimate INTEGER,
                    due_date TIMESTAMP,
                    ai_summary TEXT,
                    ai_priority_reason TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    completed_at TIMESTAMP
                )
            """))
            conn.execute(text("""
                CREATE INDEX IF NOT EXISTS idx_task_status_updated 
                ON tasks(status, updated_at)
            """))
            conn.execute(text("""
                CREATE INDEX IF NOT EXISTS idx_task_assignee 
                ON tasks(assignee_id)
            """))
            conn.execute(text("""
                CREATE INDEX IF NOT EXISTS idx_task_github_issue 
                ON tasks(github_issue_id)
            """))
            print("[OK] tasks table created")
            
            # Create task_activities table
            print("[RUNNING] Creating task_activities table...")
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS task_activities (
                    id SERIAL PRIMARY KEY,
                    task_id INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
                    event_type VARCHAR(50) NOT NULL,
                    old_value VARCHAR(255),
                    new_value VARCHAR(255),
                    description TEXT,
                    created_by_id INTEGER REFERENCES developers(id) ON DELETE SET NULL,
                    metadata JSON,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """))
            conn.execute(text("""
                CREATE INDEX IF NOT EXISTS idx_activity_task_created 
                ON task_activities(task_id, created_at)
            """))
            conn.execute(text("""
                CREATE INDEX IF NOT EXISTS idx_activity_event_type 
                ON task_activities(event_type)
            """))
            print("[OK] task_activities table created")
            
            # Create pull_request_links table
            print("[RUNNING] Creating pull_request_links table...")
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS pull_request_links (
                    id SERIAL PRIMARY KEY,
                    task_id INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
                    pr_number INTEGER NOT NULL,
                    branch_name VARCHAR(255),
                    pr_status VARCHAR(20) DEFAULT 'open',
                    linked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    last_synced TIMESTAMP
                )
            """))
            conn.execute(text("""
                CREATE INDEX IF NOT EXISTS idx_pr_link_task 
                ON pull_request_links(task_id)
            """))
            print("[OK] pull_request_links table created")
            
            # Create task_comments table
            print("[RUNNING] Creating task_comments table...")
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS task_comments (
                    id SERIAL PRIMARY KEY,
                    task_id INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
                    author_id INTEGER REFERENCES developers(id) ON DELETE SET NULL,
                    content TEXT NOT NULL,
                    edited_count INTEGER DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """))
            conn.execute(text("""
                CREATE INDEX IF NOT EXISTS idx_comment_task 
                ON task_comments(task_id)
            """))
            print("[OK] task_comments table created")
            
            # Create workflow_settings table
            print("[RUNNING] Creating workflow_settings table...")
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS workflow_settings (
                    id SERIAL PRIMARY KEY,
                    auto_move_on_branch BOOLEAN DEFAULT TRUE,
                    auto_move_on_pr_opened BOOLEAN DEFAULT TRUE,
                    auto_move_on_pr_merged BOOLEAN DEFAULT TRUE,
                    auto_move_on_pr_closed BOOLEAN DEFAULT FALSE,
                    task_key_prefix VARCHAR(10) DEFAULT 'ENG',
                    next_task_number INTEGER DEFAULT 1,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """))
            print("[OK] workflow_settings table created")
            
            # Initialize default workflow settings
            print("[RUNNING] Initializing default workflow settings...")
            conn.execute(text("""
                INSERT INTO workflow_settings 
                (auto_move_on_branch, auto_move_on_pr_opened, auto_move_on_pr_merged, 
                 task_key_prefix, next_task_number)
                SELECT TRUE, TRUE, TRUE, 'ENG', 1
                WHERE NOT EXISTS (SELECT 1 FROM workflow_settings)
            """))
            print("[OK] Default workflow settings initialized")
            
            print("\n✅ [SUCCESS] All task management tables created successfully!")
            print("\nTables created:")
            print("  - tasks (main task table)")
            print("  - task_activities (audit log)")
            print("  - pull_request_links (task-PR associations)")
            print("  - task_comments (comments, reserved for future)")
            print("  - workflow_settings (automation config)")
            print("\nEnvironment variables to configure:")
            print("  - TASK_KEY_PREFIX (default: ENG)")
            print("  - AUTO_MOVE_ON_BRANCH (default: true)")
            print("  - AUTO_MOVE_ON_PR_OPENED (default: true)")
            print("  - AUTO_MOVE_ON_PR_MERGED (default: true)")
            print("  - NOTIFY_TASK_ASSIGNED (default: true)")
            print("  - NOTIFY_TASK_IN_REVIEW (default: true)")
            print("  - NOTIFY_TASK_COMPLETED (default: true)")
            
    except Exception as e:
        print(f"\n❌ [ERROR] Migration failed: {e}")
        print("\nTroubleshooting:")
        print("  1. Check PostgreSQL is running on port 5433")
        print("  2. Verify DATABASE_URL is set correctly")
        print("  3. Check database user has permissions to create tables")
        print("  4. Ensure all developers table references are valid")
        raise

if __name__ == "__main__":
    migrate()
