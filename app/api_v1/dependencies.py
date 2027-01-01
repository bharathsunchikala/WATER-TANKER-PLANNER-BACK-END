from dataclasses import dataclass
from secrets import compare_digest
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.tables import DemoSession
from app.repositories.demo import digest, find_session
from app.services.errors import DemoError


def transaction(request: Request):
    with Session(request.app.state.engine) as db, db.begin():
        yield db


Database = Annotated[Session, Depends(transaction, scope="function")]
bearer = HTTPBearer(auto_error=False, scheme_name="DemoSession")


@dataclass
class Visitor:
    db: Session
    session: DemoSession
    models: dict
    settings: Settings

    @property
    def apt(self):
        return self.session.apartment

    def require_supplier(self, token):
        if not token or not compare_digest(self.session.supplier_hash, digest(token)):
            raise DemoError("Supplier demo token required", 403)


def authorize(
    request: Request,
    db: Database,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
):
    if not credentials or len(credentials.credentials) != 43:
        raise DemoError("Missing or invalid demo token", 401)
    visitor = find_session(db, credentials.credentials, request.method != "GET")
    if visitor is None:
        raise DemoError("Invalid or expired demo session", 401)
    return Visitor(db, visitor, request.app.state.models, request.app.state.settings)


Current = Annotated[Visitor, Depends(authorize, scope="function")]
