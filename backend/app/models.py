from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import relationship

from .database import Base


def _now():
    return datetime.utcnow()


class Contract(Base):
    __tablename__ = "contracts"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(300), default="Untitled contract")
    family = Column(String(300), default="")
    version_label = Column(String(40), default="v1")
    category = Column(String(120), default="")
    file_name = Column(String(300), default="")
    file_path = Column(String(600), default="")
    file_hash = Column(String(64), default="", index=True)
    page_count = Column(Integer, default=0)
    pages = Column(JSON, default=list)  # list[str], page-preserving extracted text
    uploaded_at = Column(DateTime, default=_now)
    analyzed_at = Column(DateTime, nullable=True)
    analysis_status = Column(String(30), default="queued")  # queued|processing|paused|done|failed
    summary = Column(Text, default="")
    metrics = Column(JSON, default=dict)  # deterministic derived values (dates, numbers, flags)
    risk_score = Column(Integer, default=0)
    provider = Column(String(60), default="")
    is_demo = Column(Boolean, default=False)
    error = Column(Text, default="")

    parties = relationship("Party", back_populates="contract", cascade="all, delete-orphan")
    fields = relationship("ContractField", back_populates="contract", cascade="all, delete-orphan")
    obligations = relationship("Obligation", back_populates="contract", cascade="all, delete-orphan")
    risks = relationship("Risk", back_populates="contract", cascade="all, delete-orphan")
    runs = relationship("AnalysisRun", back_populates="contract", cascade="all, delete-orphan")
    verifier_logs = relationship("VerifierLog", back_populates="contract", cascade="all, delete-orphan")


class Party(Base):
    __tablename__ = "parties"

    id = Column(Integer, primary_key=True)
    contract_id = Column(Integer, ForeignKey("contracts.id", ondelete="CASCADE"), index=True)
    name = Column(String(300), default="")
    role = Column(String(120), default="")
    source_quote = Column(Text, default="")
    page = Column(Integer, nullable=True)
    verified = Column(Boolean, default=False)

    contract = relationship("Contract", back_populates="parties")


class ContractField(Base):
    __tablename__ = "contract_fields"

    id = Column(Integer, primary_key=True)
    contract_id = Column(Integer, ForeignKey("contracts.id", ondelete="CASCADE"), index=True)
    field_name = Column(String(80), default="")
    value = Column(Text, default="")
    source_quote = Column(Text, default="")
    page = Column(Integer, nullable=True)
    section = Column(String(200), default="")
    verified = Column(Boolean, default=False)
    review_status = Column(String(30), default="auto")  # auto|not_specified|needs_review|approved|rejected
    note = Column(Text, default="")

    contract = relationship("Contract", back_populates="fields")


class Obligation(Base):
    __tablename__ = "obligations"

    id = Column(Integer, primary_key=True)
    contract_id = Column(Integer, ForeignKey("contracts.id", ondelete="CASCADE"), index=True)
    title = Column(String(300), default="")
    description = Column(Text, default="")
    responsible_party = Column(String(200), default="")
    beneficiary = Column(String(200), default="")
    due_date = Column(String(30), nullable=True)  # ISO date, only when stated explicitly
    due_rule = Column(Text, default="")  # e.g. "within 10 days after each calendar quarter ends"
    frequency = Column(String(40), default="")
    source_quote = Column(Text, default="")
    page = Column(Integer, nullable=True)
    section = Column(String(200), default="")
    verified = Column(Boolean, default=False)
    review_status = Column(String(30), default="auto")  # auto|needs_review|approved|rejected|pending_human
    completed = Column(Boolean, default=False)
    note = Column(Text, default="")

    contract = relationship("Contract", back_populates="obligations")


class Risk(Base):
    __tablename__ = "risks"

    id = Column(Integer, primary_key=True)
    contract_id = Column(Integer, ForeignKey("contracts.id", ondelete="CASCADE"), index=True)
    rule_id = Column(String(40), default="")
    severity = Column(String(20), default="medium")  # high|medium|low
    title = Column(String(300), default="")
    explanation = Column(Text, default="")
    source_quote = Column(Text, default="")
    page = Column(Integer, nullable=True)
    suggested_question = Column(Text, default="")
    review_status = Column(String(30), default="auto")  # auto|pending_human|confirmed|rejected

    contract = relationship("Contract", back_populates="risks")


class Comparison(Base):
    __tablename__ = "comparisons"

    id = Column(Integer, primary_key=True)
    contract_a_id = Column(Integer, index=True)
    contract_b_id = Column(Integer, index=True)
    title_a = Column(String(300), default="")
    title_b = Column(String(300), default="")
    changes = Column(JSON, default=list)
    created_at = Column(DateTime, default=_now)


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True)
    contract_id = Column(Integer, nullable=True, index=True)  # null = portfolio-wide
    question = Column(Text, default="")
    answer = Column(Text, default="")
    citations = Column(JSON, default=list)
    grounded = Column(Boolean, default=False)
    not_found = Column(Boolean, default=False)
    provider = Column(String(60), default="")
    created_at = Column(DateTime, default=_now)


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id = Column(Integer, primary_key=True)
    contract_id = Column(Integer, nullable=True, index=True)
    entity_type = Column(String(60), default="")
    entity_id = Column(Integer, nullable=True)
    action = Column(String(120), default="")
    actor = Column(String(30), default="agent")  # agent|human|system
    detail = Column(Text, default="")
    created_at = Column(DateTime, default=_now)


class AnalysisRun(Base):
    __tablename__ = "analysis_runs"

    id = Column(Integer, primary_key=True)
    contract_id = Column(Integer, ForeignKey("contracts.id", ondelete="CASCADE"), index=True)
    status = Column(String(30), default="running")  # running|paused|done|failed
    current_step = Column(String(120), default="")
    steps = Column(JSON, default=list)
    pending_decision = Column(JSON, default=dict)
    provider = Column(String(60), default="")
    summary_counts = Column(JSON, default=dict)
    created_at = Column(DateTime, default=_now)
    finished_at = Column(DateTime, nullable=True)

    contract = relationship("Contract", back_populates="runs")


class VerifierLog(Base):
    __tablename__ = "verifier_logs"

    id = Column(Integer, primary_key=True)
    contract_id = Column(Integer, ForeignKey("contracts.id", ondelete="CASCADE"), index=True)
    item_type = Column(String(40), default="")  # field|party|obligation|citation
    item_label = Column(String(200), default="")
    quote = Column(Text, default="")
    claimed_page = Column(Integer, nullable=True)
    found_page = Column(Integer, nullable=True)
    status = Column(String(30), default="")  # verified|needs_review|refused
    similarity = Column(Integer, default=0)  # percent
    note = Column(Text, default="")
    created_at = Column(DateTime, default=_now)

    contract = relationship("Contract", back_populates="verifier_logs")


class AnalysisCache(Base):
    __tablename__ = "analysis_cache"

    file_hash = Column(String(64), primary_key=True)
    provider = Column(String(60), default="")
    payload = Column(JSON, default=dict)
    created_at = Column(DateTime, default=_now)


class AppState(Base):
    __tablename__ = "app_state"

    key = Column(String(80), primary_key=True)
    value = Column(Text, default="")
