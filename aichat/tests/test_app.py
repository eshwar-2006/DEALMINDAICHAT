import os
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

from config.database import init_db, get_db
from utils.helpers import (
    save_customer,
    get_customer,
    add_interaction,
    get_interactions,
    delete_customer,
    get_followups,
    mark_followup_completed,
    get_retrieval_history,
)
from services.hindsight_service import HindsightService
from services.groq_service import GroqService
from services.deal_analyzer import DealAnalyzer
from services.sales_agent import SalesAgent
from pages.settings import save_local_settings
from pages.customers import is_valid_date, is_valid_email

def setup_db(monkeypatch):
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    monkeypatch.setattr("config.database.settings.database_path", path)
    init_db(path)
    return path

def test_database_customer_and_interaction(monkeypatch):
    path=setup_db(monkeypatch)
    cid=save_customer({"company_name":"Test Corp","industry":"Technology","deal_value":10000})
    customer=get_customer(cid)
    assert customer["company_name"]=="Test Corp"
    add_interaction(cid,"Customer discussed budget","Conversation","Concerned")
    assert len(get_interactions(cid))==1
    assert get_customer(cid)["last_interaction"]

def test_customer_form_validators():
    assert is_valid_date("2026-12-18")
    assert not is_valid_date("2026-1-8")
    assert not is_valid_date("not-a-date")
    assert is_valid_email("seller@example.com")
    assert not is_valid_email("seller@localhost")

def test_local_memory_retrieval(monkeypatch):
    path=setup_db(monkeypatch)
    service=HindsightService.__new__(HindsightService)
    service.enabled=False
    service.error=None
    service.client=None
    cid=save_customer({"company_name":"Memory Corp"})
    result=service.retain(cid,"Implementation cost is the main concern","Objection")
    assert result["source"]=="Local fallback"
    recalled=service.recall(cid,"implementation cost")
    assert recalled

def test_local_memory_recall_is_labeled_as_fallback(monkeypatch):
    setup_db(monkeypatch)
    service=HindsightService.__new__(HindsightService)
    service.enabled=False
    service.error=None
    service.client=None
    cid=save_customer({"company_name":"Source Corp"})
    with get_db() as con:
        con.execute(
            "INSERT INTO memories(customer_id,text,category,source) VALUES (?,?,?,?)",
            (cid,"A saved fact","Preference","Hindsight"),
        )
        con.commit()
    recalled=service.recall(cid,"saved fact")
    assert recalled[0]["source"]=="Local fallback"
    assert get_retrieval_history(cid)[0]["source"]=="Local fallback"

def test_hindsight_retain_and_recall_use_customer_bank(monkeypatch):
    setup_db(monkeypatch)
    monkeypatch.setattr("config.settings.settings.allow_external_api_calls",True)
    service=HindsightService.__new__(HindsightService)
    service.enabled=True
    service.error=None
    calls=[]

    class FakeClient:
        def create_bank(self, **kwargs):
            calls.append(("create_bank",kwargs))
        def retain(self, **kwargs):
            calls.append(("retain",kwargs))
        def recall(self, **kwargs):
            calls.append(("recall",kwargs))
            return SimpleNamespace(results=[SimpleNamespace(text="Acme needs a 30-day deployment.")])

    service.client=FakeClient()
    retained=service.retain(17,"Acme needs a 30-day deployment.","Requirement")
    recalled=service.recall(17,"deployment timeline")
    assert retained["source"]=="Hindsight"
    assert recalled[0]["text"]=="Acme needs a 30-day deployment."
    assert calls[0][1]["bank_id"].endswith("-customer-17")
    assert calls[1][1]["bank_id"].endswith("-customer-17")
    assert calls[2][1]["bank_id"].endswith("-customer-17")
    assert get_retrieval_history(17)[0]["source"]=="Hindsight"

def test_groq_error_handling_without_key(monkeypatch):
    monkeypatch.setattr("config.settings.settings.groq_api_key","")
    monkeypatch.setattr("config.settings.settings.allow_external_api_calls",True)
    service=GroqService()
    answer,error=service.chat("system","question")
    assert answer is None
    assert "not configured" in error

def test_groq_api_calls_are_blocked_without_explicit_opt_in(monkeypatch):
    monkeypatch.setattr("config.settings.settings.groq_api_key","replacement-key")
    monkeypatch.setattr("config.settings.settings.allow_external_api_calls",False)
    with patch("services.groq_service.Groq") as mock_groq:
        service=GroqService()
        answer,error=service.chat("system","question")
    assert answer is None
    assert "disabled" in error
    mock_groq.assert_not_called()

def test_groq_api_call_is_mockable(monkeypatch):
    monkeypatch.setattr("config.settings.settings.groq_api_key","replacement-key")
    monkeypatch.setattr("config.settings.settings.allow_external_api_calls",True)
    with patch("services.groq_service.Groq") as mock_groq:
        instance=mock_groq.return_value
        instance.chat.completions.create.return_value.choices=[type("C",(),{"message":type("M",(),{"content":"Mock answer"})()})()]
        service=GroqService()
        service.client=instance
        answer,error=service.chat("system","question")
        assert answer=="Mock answer"
        assert error is None

def test_hindsight_initialization_does_not_make_calls_when_disabled(monkeypatch):
    monkeypatch.setattr("config.settings.settings.allow_external_api_calls",False)
    with patch("hindsight_client.Hindsight") as mock_hindsight:
        service=HindsightService()
    assert not service.enabled
    assert service.client is None
    mock_hindsight.assert_not_called()

def test_hindsight_memory_delete_requires_authorized_connection(monkeypatch):
    setup_db(monkeypatch)
    service=HindsightService.__new__(HindsightService)
    service.enabled=False
    service.error="External calls disabled"
    service.client=None
    cid=save_customer({"company_name":"Protected Corp"})
    with get_db() as con:
        con.execute(
            "INSERT INTO memories(customer_id,text,category,source) VALUES (?,?,?,?)",
            (cid,"Protected fact","Preference","Hindsight"),
        )
        con.commit()
    result=service.delete_customer_memories(cid)
    assert not result["deleted"]
    assert len(service.list_memories(cid))==1

def test_hindsight_failure_is_saved_and_labeled_as_local_fallback(monkeypatch):
    setup_db(monkeypatch)
    monkeypatch.setattr("config.settings.settings.allow_external_api_calls",True)
    service=HindsightService.__new__(HindsightService)
    service.enabled=True
    service.connected=None
    service.error=None
    class BrokenClient:
        def create_bank(self, **kwargs):
            raise RuntimeError("sensitive provider detail")
    service.client=BrokenClient()
    cid=save_customer({"company_name":"Fallback Corp"})
    result=service.retain(cid,"A customer preference","Preference")
    assert result["source"]=="Local fallback"
    assert not result["retained"]
    assert "sensitive provider detail" not in result["error"]
    assert service.list_memories(cid)[0]["source"]=="Local fallback"

def test_settings_write_local_file_without_touching_env(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    env_file=tmp_path / ".env"
    env_file.write_text("GROQ_API_KEY=unchanged-test-value\n",encoding="utf-8")
    save_local_settings({"GROQ_MODEL":"openai/test-model"})
    assert env_file.read_text(encoding="utf-8")=="GROQ_API_KEY=unchanged-test-value\n"
    local_file=(tmp_path / ".env.local").read_text(encoding="utf-8")
    assert "GROQ_MODEL" in local_file
    assert "openai/test-model" in local_file

def test_sales_agent_uses_recent_conversation_and_customer_memory():
    prompts=[]

    class FakeGroq:
        def chat(self, system, prompt):
            prompts.append(prompt)
            return "A grounded response", None

    class FakeMemory:
        hindsight=SimpleNamespace(error=None)

        def recall_context(self, customer_id, query):
            return [{"text":"Prefers concise updates","category":"Preference","source":"Local fallback"}]
        def format_context(self, memories):
            return "\n".join(memory["text"] for memory in memories)

    agent=SalesAgent.__new__(SalesAgent)
    agent.groq=FakeGroq()
    agent.memory=FakeMemory()
    history=[{"role":"user","content":"Previous question"}]
    answer, memories, error, memory_error=agent.answer(
        4,"Test Corp","Next question",history=history
    )
    assert answer=="A grounded response"
    assert error is None
    assert memory_error is None
    assert memories[0]["text"]=="Prefers concise updates"
    assert "Previous question" in prompts[0]
    assert "Prefers concise updates" in prompts[0]

def test_deal_risk():
    customer={"known_objections":"High implementation cost","competitors":"Competitor X","notes":"promise pending","next_followup":"2020-01-01","last_interaction":"2020-01-01"}
    result=DealAnalyzer().analyze(customer,[{"sentiment":"Concerned"}])
    assert result["score"]>=65
    assert result["classification"]=="High"

def test_customer_delete_cleans_related_records(monkeypatch):
    setup_db(monkeypatch)
    cid=save_customer({"company_name":"Delete Corp"})
    add_interaction(cid,"Deleted interaction")
    with get_db() as con:
        con.execute("INSERT INTO memories(customer_id,text,category,source) VALUES (?,?,?,?)",
                    (cid,"Deleted memory","General","Local fallback"))
        con.execute("INSERT INTO followups(customer_id,message,message_type) VALUES (?,?,?)",
                    (cid,"Delete me","Professional email"))
        con.execute("INSERT INTO retrieval_history(customer_id,query,result_count,source) VALUES (?,?,?,?)",
                    (cid,"delete",1,"Local fallback"))
        con.commit()
    assert get_followups(cid)
    delete_customer(cid)
    assert get_customer(cid) is None
    assert get_interactions(cid)==[]
    assert get_followups(cid)==[]

def test_followup_completion(monkeypatch):
    setup_db(monkeypatch)
    cid=save_customer({"company_name":"Followup Corp"})
    with get_db() as con:
        cursor=con.execute(
            "INSERT INTO followups(customer_id,message,message_type,completed) VALUES (?,?,?,0)",
            (cid,"Hello","Professional email"),
        )
        followup_id=cursor.lastrowid
        con.commit()
    mark_followup_completed(followup_id, True)
    followup=get_followups(cid)[0]
    assert followup["completed"]==1
