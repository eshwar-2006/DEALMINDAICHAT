from datetime import date

from config.database import get_db

def get_customers(search="", industry="", stage="", sort_by="Company name"):
    with get_db() as con:
        sql = "SELECT * FROM customers WHERE 1=1"
        args = []
        if search:
            sql += " AND (lower(company_name) LIKE ? OR lower(contact_person) LIKE ?)"
            args += [f"%{search.lower()}%", f"%{search.lower()}%"]
        if industry:
            sql += " AND industry=?"
            args.append(industry)
        if stage:
            sql += " AND deal_stage=?"
            args.append(stage)
        sort_options = {
            "Company name": "company_name COLLATE NOCASE",
            "Deal value (high)": "deal_value DESC",
            "Deal value (low)": "deal_value ASC",
            "Next follow-up": "next_followup",
            "Priority": "CASE priority WHEN 'Critical' THEN 1 WHEN 'High' THEN 2 WHEN 'Medium' THEN 3 ELSE 4 END",
        }
        sql += " ORDER BY " + sort_options.get(sort_by, "company_name COLLATE NOCASE")
        return [dict(r) for r in con.execute(sql, args).fetchall()]

def get_customer(customer_id):
    with get_db() as con:
        row = con.execute("SELECT * FROM customers WHERE id=?", (customer_id,)).fetchone()
        return dict(row) if row else None

def get_interactions(customer_id=None):
    with get_db() as con:
        if customer_id:
            rows = con.execute("SELECT * FROM interactions WHERE customer_id=? ORDER BY occurred_at DESC, id DESC", (customer_id,)).fetchall()
        else:
            rows = con.execute("SELECT * FROM interactions ORDER BY occurred_at DESC, id DESC").fetchall()
        return [dict(r) for r in rows]

def save_customer(data, customer_id=None):
    fields = ["company_name","contact_person","email","industry","company_size","deal_value","deal_stage","priority","rep","last_interaction","next_followup","preferences","known_objections","competitors","notes"]
    values = [data.get(f, "") for f in fields]
    with get_db() as con:
        if customer_id:
            con.execute("UPDATE customers SET " + ", ".join(f"{f}=?" for f in fields) + " WHERE id=?", values + [customer_id])
        else:
            con.execute("INSERT INTO customers(" + ",".join(fields) + ") VALUES (" + ",".join("?" for _ in fields) + ")", values)
            customer_id = con.execute("SELECT last_insert_rowid()").fetchone()[0]
        con.commit()
    return customer_id

def delete_customer(customer_id):
    with get_db() as con:
        con.execute("DELETE FROM interactions WHERE customer_id=?", (customer_id,))
        con.execute("DELETE FROM memories WHERE customer_id=?", (customer_id,))
        con.execute("DELETE FROM retrieval_history WHERE customer_id=?", (customer_id,))
        con.execute("DELETE FROM followups WHERE customer_id=?", (customer_id,))
        con.execute("DELETE FROM customers WHERE id=?", (customer_id,))
        con.commit()

def add_interaction(customer_id, summary, interaction_type="Conversation", sentiment="Neutral"):
    with get_db() as con:
        con.execute(
            "INSERT INTO interactions(customer_id, summary, interaction_type, sentiment) VALUES (?, ?, ?, ?)",
            (customer_id, summary, interaction_type, sentiment),
        )
        con.execute(
            "UPDATE customers SET last_interaction=? WHERE id=?",
            (date.today().isoformat(), customer_id),
        )
        con.commit()

def get_memory_records(customer_id=None):
    with get_db() as con:
        if customer_id:
            rows = con.execute(
                "SELECT * FROM memories WHERE customer_id=? ORDER BY id DESC",
                (customer_id,),
            ).fetchall()
        else:
            rows = con.execute("SELECT * FROM memories ORDER BY id DESC").fetchall()
        return [dict(r) for r in rows]

def get_retrieval_history(customer_id=None):
    with get_db() as con:
        if customer_id:
            rows = con.execute(
                "SELECT * FROM retrieval_history WHERE customer_id=? ORDER BY id DESC",
                (customer_id,),
            ).fetchall()
        else:
            rows = con.execute("SELECT * FROM retrieval_history ORDER BY id DESC").fetchall()
        return [dict(r) for r in rows]

def get_followups(customer_id=None):
    with get_db() as con:
        if customer_id:
            rows = con.execute(
                "SELECT * FROM followups WHERE customer_id=? ORDER BY id DESC",
                (customer_id,),
            ).fetchall()
        else:
            rows = con.execute("SELECT * FROM followups ORDER BY id DESC").fetchall()
        return [dict(r) for r in rows]

def mark_followup_completed(followup_id, completed=True):
    with get_db() as con:
        con.execute(
            "UPDATE followups SET completed=? WHERE id=?",
            (1 if completed else 0, followup_id),
        )
        con.commit()
