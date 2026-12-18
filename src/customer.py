"""Fictional seed records used for the local demo."""

from datetime import date, timedelta

SAMPLE_CUSTOMERS = {
    "Alex Morgan — TechNova": {
        "customer_id": "technova-alex-morgan",
        "contact_name": "Alex Morgan",
        "company": "TechNova",
        "role": "Director of Operations",
        "industry": "Technology",
        "stage": "Negotiation",
        "deal_value": "$18,000",
        "deal_value_amount": 18000,
        "deal_status": "Active",
        "requirements": [
            "Advanced analytics dashboard",
            "Exportable monthly reports",
            "Implementation support"
        ],
        "preferences": [
            "Concise product demonstrations",
            "Evidence of measurable staff-time savings"
        ],
        "objections": [
            "Current price is above the expected budget",
            "Wants proof that analytics will save staff time"
        ],
        "competitor_references": [
            "Comparing the proposal with an existing reporting workflow"
        ],
        "priorities": [
            "Validate staff-time savings",
            "Get an operations manager's approval"
        ],
        "customer_commitments": [],
        "sales_team_commitments": [
            "Sales team to provide a pricing breakdown"
        ],
        "stakeholders": [
            {"name": "Operations manager", "role": "Approver", "involved": False}
        ],
        "decision_maker_involved": False,
        "days_without_decision": 18,
        "suggested_follow_up_date": (date.today() + timedelta(days=1)).isoformat(),
        "history": [
            "Initial discovery call: interested in analytics",
            "Follow-up: requested a pricing breakdown",
            "Latest update: needs approval from the operations manager"
        ]
    },
    "Priya Shah — Northstar Retail": {
        "customer_id": "northstar-priya-shah",
        "contact_name": "Priya Shah",
        "company": "Northstar Retail",
        "role": "Retail Operations Lead",
        "industry": "Retail",
        "stage": "Discovery",
        "deal_value": "$9,500",
        "deal_value_amount": 9500,
        "deal_status": "Active",
        "requirements": [
            "Inventory visibility",
            "Simple onboarding",
            "Weekly performance summaries"
        ],
        "preferences": [
            "Short product walkthroughs",
            "Practical onboarding guidance"
        ],
        "objections": [
            "Concerned about the time required to train staff"
        ],
        "competitor_references": [],
        "priorities": [
            "Reduce manual inventory reporting",
            "Understand staff training effort"
        ],
        "customer_commitments": [],
        "sales_team_commitments": [
            "Sales team to arrange a short product walkthrough"
        ],
        "stakeholders": [
            {"name": "Store operations team", "role": "Users", "involved": True}
        ],
        "decision_maker_involved": False,
        "suggested_follow_up_date": (date.today() - timedelta(days=1)).isoformat(),
        "history": [
            "First call: described manual inventory reporting",
            "Follow-up: asked for a short product walkthrough"
        ]
    }
}
