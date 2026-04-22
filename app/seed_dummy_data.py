"""
Seed dummy data for local testing.

Usage:
    python -m app.seed_dummy_data
    python -m app.seed_dummy_data --reset
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone

from app.database import Base, SessionLocal, engine
from app.models import (
    Developer,
    DeveloperPerformance,
    HistoricalIssue,
    Issue,
    IssueAssignment,
    Skillset,
)


def seed(reset: bool = False) -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    try:
        if reset:
            db.query(IssueAssignment).delete()
            db.query(DeveloperPerformance).delete()
            db.query(HistoricalIssue).delete()
            db.query(Issue).delete()
            db.query(Developer).delete()
            db.commit()

        developers = [
            ("Alice Johnson", "alice-dev", Skillset.BACKEND),
            ("Bob Smith", "bob-ui", Skillset.FRONTEND),
            ("Carol Lee", "carol-db", Skillset.DATABASE),
            ("David Kumar", "david-ops", Skillset.DEVOPS),
        ]

        for name, username, skillset in developers:
            exists = db.query(Developer).filter(Developer.github_username == username).first()
            if not exists:
                db.add(Developer(name=name, github_username=username, skillset=skillset))

        db.commit()

        now = datetime.now(timezone.utc)
        issue_rows = [
            {
                "github_issue_id": 101,
                "title": "API auth token expires too early",
                "description": "Users get logged out after 10 minutes. Investigate backend session refresh logic.",
                "state": "open",
                "url": "https://github.com/demo/repo/issues/101",
                "labels": [{"name": "bug"}, {"name": "urgent"}],
                "comments_count": 4,
                "created_at": now - timedelta(days=3),
                "updated_at": now - timedelta(hours=5),
            },
            {
                "github_issue_id": 102,
                "title": "Dashboard layout breaks on mobile",
                "description": "UI cards overflow on iPhone width. Need responsive CSS fixes.",
                "state": "open",
                "url": "https://github.com/demo/repo/issues/102",
                "labels": [{"name": "bug"}, {"name": "frontend"}],
                "comments_count": 2,
                "created_at": now - timedelta(days=7),
                "updated_at": now - timedelta(days=1),
            },
            {
                "github_issue_id": 103,
                "title": "Slow query in reports endpoint",
                "description": "Monthly report API takes 12s. Add indexes and optimize SQL joins.",
                "state": "open",
                "url": "https://github.com/demo/repo/issues/103",
                "labels": [{"name": "performance"}, {"name": "high-priority"}],
                "comments_count": 6,
                "created_at": now - timedelta(days=15),
                "updated_at": now - timedelta(days=2),
            },
            {
                "github_issue_id": 104,
                "title": "Set up CI cache for faster builds",
                "description": "Improve GitHub Actions runtime and stabilize deployment pipeline.",
                "state": "open",
                "url": "https://github.com/demo/repo/issues/104",
                "labels": [{"name": "devops"}, {"name": "enhancement"}],
                "comments_count": 1,
                "created_at": now - timedelta(days=1),
                "updated_at": now - timedelta(hours=2),
            },
            {
                "github_issue_id": 105,
                "title": "Fix null pointer in data sync job",
                "description": "Nightly sync fails when optional metadata is missing.",
                "state": "closed",
                "url": "https://github.com/demo/repo/issues/105",
                "labels": [{"name": "bug"}],
                "comments_count": 3,
                "created_at": now - timedelta(days=20),
                "updated_at": now - timedelta(days=10),
            },
            {
                "github_issue_id": 106,
                "title": "Improve database backup strategy",
                "description": "Need weekly full + daily incremental backups for PostgreSQL.",
                "state": "closed",
                "url": "https://github.com/demo/repo/issues/106",
                "labels": [{"name": "database"}, {"name": "security"}],
                "comments_count": 5,
                "created_at": now - timedelta(days=30),
                "updated_at": now - timedelta(days=7),
            },
        ]

        for row in issue_rows:
            exists = db.query(Issue).filter(Issue.github_issue_id == row["github_issue_id"]).first()
            if exists:
                continue

            db.add(
                Issue(
                    github_issue_id=row["github_issue_id"],
                    title=row["title"],
                    description=row["description"],
                    state=row["state"],
                    url=row["url"],
                    created_at=row["created_at"],
                    updated_at=row["updated_at"],
                    github_created_at=row["created_at"],
                    github_updated_at=row["updated_at"],
                    labels=row["labels"],
                    comments_count=row["comments_count"],
                )
            )

        history_rows = [
            (
                "Login session expires unexpectedly",
                "Users are logged out quickly due to short token lifetime.",
                "Increase JWT expiry and implement refresh token rotation.",
                Skillset.BACKEND,
            ),
            (
                "Responsive navbar overlap",
                "Navigation overlaps content on small screens.",
                "Use media queries and flex-wrap to adapt navigation layout.",
                Skillset.FRONTEND,
            ),
            (
                "Report query timeout",
                "Complex SQL query times out under heavy load.",
                "Add composite indexes and paginate large result sets.",
                Skillset.DATABASE,
            ),
            (
                "Pipeline takes too long",
                "CI workflow exceeds timeout regularly.",
                "Cache dependencies and split lint/test into parallel jobs.",
                Skillset.DEVOPS,
            ),
        ]

        for title, description, solution, skill in history_rows:
            exists = db.query(HistoricalIssue).filter(HistoricalIssue.title == title).first()
            if not exists:
                db.add(
                    HistoricalIssue(
                        title=title,
                        description=description,
                        solution=solution,
                        skillset_required=skill,
                    )
                )

        db.commit()

        # Create a few sample assignments for analytics.
        dev_map = {
            d.github_username: d
            for d in db.query(Developer).all()
        }
        issue_map = {
            i.github_issue_id: i
            for i in db.query(Issue).all()
        }

        assignment_rows = [
            (101, "alice-dev", "no"),
            (102, "bob-ui", "no"),
            (103, "carol-db", "yes"),
            (104, "david-ops", "no"),
        ]

        for github_issue_id, username, github_assigned in assignment_rows:
            issue = issue_map.get(github_issue_id)
            dev = dev_map.get(username)
            if not issue or not dev:
                continue

            exists = db.query(IssueAssignment).filter(
                IssueAssignment.issue_id == issue.id,
                IssueAssignment.developer_id == dev.id,
            ).first()
            if not exists:
                db.add(
                    IssueAssignment(
                        issue_id=issue.id,
                        developer_id=dev.id,
                        github_assigned=github_assigned,
                    )
                )

        db.commit()

        print("Dummy data seeded successfully.")
        print(f"Developers: {db.query(Developer).count()}")
        print(f"Issues: {db.query(Issue).count()}")
        print(f"Historical issues: {db.query(HistoricalIssue).count()}")
        print(f"Assignments: {db.query(IssueAssignment).count()}")
    finally:
        db.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed dummy data into database.")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Delete existing rows in app tables before seeding.",
    )
    args = parser.parse_args()
    seed(reset=args.reset)


if __name__ == "__main__":
    main()
