"""View which issues are assigned to which developers."""
from app.database import SessionLocal
from app.models import Issue, IssueAssignment, Developer

db = SessionLocal()

print("=" * 80)
print("ISSUE ASSIGNMENTS")
print("=" * 80)
print()

# Get all assignments with issue and developer info
assignments = db.query(IssueAssignment).join(Issue).join(Developer).filter(
    Issue.state == "open"
).order_by(IssueAssignment.assigned_at.desc()).all()

if not assignments:
    print("No assignments found.")
else:
    print(f"Total assignments: {len(assignments)}\n")
    
    # Group by developer
    by_developer = {}
    for assignment in assignments:
        dev_name = assignment.developer.name
        if dev_name not in by_developer:
            by_developer[dev_name] = []
        by_developer[dev_name].append(assignment)
    
    # Display by developer
    for dev_name, dev_assignments in sorted(by_developer.items()):
        dev = dev_assignments[0].developer
        print(f"{'=' * 80}")
        print(f"Developer: {dev.name} ({dev.github_username})")
        print(f"Skillset: {dev.skillset.value}")
        print(f"Total Issues Assigned: {len(dev_assignments)}")
        print(f"{'-' * 80}")
        
        for i, assignment in enumerate(dev_assignments, 1):
            issue = assignment.issue
            print(f"{i}. Issue #{issue.github_issue_id}: {issue.title[:60]}")
            print(f"   Priority Score: {issue.priority_score}")
            print(f"   URL: {issue.url}")
            print()
    
    print("=" * 80)
    print("\nTo view in API:")
    print("  GET /issues - See all issues with assignments")
    print("  GET /developers - See all developers")

db.close()
