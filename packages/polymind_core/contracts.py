"""R1 subset of frozen R0; do not change the registry to fit implementation."""
from typing import Literal, Annotated
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from uuid import UUID
import re

Id=Annotated[str,StringConstraints(pattern=r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$')]
Hash=Annotated[str,StringConstraints(pattern=r'^[0-9a-f]{64}$')]
Role=Literal['proposer','skeptic','pragmatist','moderator']
ROLES=('proposer','skeptic','pragmatist','moderator')
class Strict(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
class LoginRequest(Strict):
    email: str=Field(min_length=3,max_length=254)
    password: str=Field(min_length=1,max_length=1024)
class Constraint(Strict):
    constraint_id:Id
    text:str=Field(min_length=1,max_length=1000)
class Criterion(Strict):
    criterion_id:Id
    name:str=Field(min_length=1,max_length=100)
    weight_bp:int=Field(ge=0,le=10000)
    anchors:dict[str,Annotated[str,Field(min_length=1,max_length=400)]]
    @model_validator(mode='after')
    def keys(self):
        if set(self.anchors)!=set('012345'): raise ValueError('six anchors required')
        return self
class DecisionContract(Strict):
    version:int=Field(ge=1)
    objective:str=Field(min_length=1,max_length=2000)
    hard_constraints:list[Constraint]=Field(max_length=20)
    criteria:list[Criterion]=Field(min_length=1,max_length=10)
    min_evidence_policy:Literal['key_claims_supported']
    @model_validator(mode='after')
    def weights(self):
        if sum(x.weight_bp for x in self.criteria)!=10000: raise ValueError('weights must sum to 10000')
        for xs,attr in [(self.criteria,'criterion_id'),(self.hard_constraints,'constraint_id')]:
            if len({getattr(x,attr) for x in xs})!=len(xs): raise ValueError('duplicate ID')
        return self
class ModelBinding(Strict):
    role:Role
    connection_id:Id
    connection_version:int=Field(ge=1)
    model_id:str=Field(min_length=1,max_length=200)
    temperature_milli:int=Field(ge=0,le=2000)
    max_output_tokens:int=Field(ge=1)
    capability_hash:Hash
class BudgetLimits(Strict):
    max_rounds:int=Field(ge=1,le=3)
    max_calls:int=Field(ge=1,le=40)
    max_tools:int=Field(ge=0,le=20)
    max_tokens:int=Field(ge=1,le=100000)
    max_active_sec:int=Field(ge=1,le=900)
    max_cloud_cost_micros:int|None=Field(ge=1,le=2000000)
class SessionCreate(Strict):
    topic:str=Field(min_length=1,max_length=100)
    prompt:str=Field(min_length=20,max_length=6000)
    goal:Literal['ideation','decision','review']
    source_mode:Literal['uploads_only','web_enabled']
    egress_policy:Literal['local_only','cloud_allowed']
    decision_contract:DecisionContract
    model_bindings:list[ModelBinding]=Field(min_length=4,max_length=4)
    budget:BudgetLimits
    approved_connection_ids:list[Id]=Field(max_length=100)
    @model_validator(mode='after')
    def semantics(self):
        if {x.role for x in self.model_bindings}!=set(ROLES): raise ValueError('exactly four distinct roles')
        if len(set(self.approved_connection_ids))!=len(self.approved_connection_ids): raise ValueError('duplicate connection')
        return self
class SessionUpdate(Strict):
    expected_version:int=Field(ge=1)
    config:SessionCreate
class StartRunRequest(Strict):
    idempotency_key:Id
    expected_session_version:int=Field(ge=1)
class Claim(Strict):
    local_key:str=Field(pattern=r'^[A-Za-z0-9_-]{1,64}$')
    kind:Literal['FACT','ASSUMPTION','OPINION','TO_VERIFY']
    text:str=Field(min_length=1,max_length=2000)
    evidence_ids:list[Id]=Field(max_length=100)
    @model_validator(mode='after')
    def evidence(self):
        if self.kind=='FACT' and not self.evidence_ids: raise ValueError('FACT requires evidence')
        if len(set(self.evidence_ids))!=len(self.evidence_ids): raise ValueError('duplicate evidence')
        return self
class InitialOpinion(Strict):
    claims:list[Claim]=Field(min_length=1,max_length=12)
    assumptions:list[Annotated[str,Field(min_length=1,max_length=500)]]=Field(min_length=1,max_length=12)
    # R1 fixture intentionally never proposes options; full OptionProposal is R2.
    options:list[dict]=Field(max_length=0)
    risks:list[Annotated[str,Field(min_length=1,max_length=500)]]=Field(max_length=12)
    actions:list[Annotated[str,Field(min_length=1,max_length=500)]]=Field(max_length=12)
    reasoning_summary:str=Field(min_length=1,max_length=2000)
