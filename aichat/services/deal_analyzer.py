from datetime import date, datetime

class DealAnalyzer:
    def analyze(self, customer, interactions):
        reasons = []
        score = 0
        objections = (customer.get("known_objections") or "").lower()
        competitors = (customer.get("competitors") or "").lower()
        notes = (customer.get("notes") or "").lower()
        if objections:
            score += 15
            reasons.append("Unresolved objection recorded")
        if "cost" in objections or "price" in objections:
            score += 15
            reasons.append("Repeated pricing concern")
        if competitors:
            score += 10
            reasons.append("Active competitor comparison")
        if "technical" in objections or "integration" in objections:
            score += 10
            reasons.append("Unresolved technical concern")
        if "commit" in notes or "promise" in notes:
            score += 10
            reasons.append("Commitment or promise may require follow-up")
        if customer.get("next_followup"):
            try:
                due = datetime.strptime(customer["next_followup"], "%Y-%m-%d").date()
                if due < date.today():
                    score += 20
                    reasons.append("Follow-up is overdue")
            except ValueError:
                pass
        last = customer.get("last_interaction")
        if last:
            try:
                days = (date.today() - datetime.strptime(last, "%Y-%m-%d").date()).days
                if days > 14:
                    score += 20
                    reasons.append(f"No communication for {days} days")
            except ValueError:
                pass
        if interactions:
            negatives = sum(1 for i in interactions if str(i.get("sentiment")).lower() in {"negative", "concerned"})
            if negatives:
                score += min(15, negatives * 5)
                reasons.append("Negative or concerned customer sentiment")
        score = min(100, score)
        classification = "Low" if score < 35 else "Medium" if score < 65 else "High"
        if not reasons:
            reasons = ["No major risk factors recorded in available customer data"]
        action = "Schedule a focused customer check-in" if classification == "High" else "Continue standard relationship cadence"
        return {"score": score, "classification": classification, "reasons": reasons, "action": action}
