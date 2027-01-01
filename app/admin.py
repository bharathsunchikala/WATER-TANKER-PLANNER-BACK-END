"""The committee's pages: history, tanker log, costs and people (SPEC.md, S7, S4 and section 9)."""

from dataclasses import asdict
from datetime import timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field, model_validator

from app import database
from app.costs import Delivery, Prices, month_costs, month_of
from app.limits import Limits
from app.passwords import hash_cookie, new_cookie, password_is_right

COOKIE = "session"
STAYS_LOGGED_IN = timedelta(days=30)
LOGINS_AN_HOUR = 10  # for each visitor, so that nobody can try many passwords

Rupees = Annotated[float, Field(gt=0, le=100_000)]


class Login(BaseModel):
    login: Annotated[str, Field(max_length=100)]
    password: Annotated[str, Field(max_length=200)]


class NewPerson(BaseModel):
    name: Annotated[str, Field(min_length=1, max_length=60)]
    role: Literal["watchman", "committee"]
    language: Literal["en", "te", "hi"]
    email: Annotated[str, Field(max_length=200, pattern=r"^([A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+)?$")] = ""


class TankerChange(BaseModel):
    private: bool


class NewPrices(BaseModel):
    board_5000: Rupees
    board_10000: Rupees
    private_5000: Rupees | None = None
    private_10000: Rupees | None = None

    @model_validator(mode="after")
    def both_or_none(self):
        if (self.private_5000 is None) != (self.private_10000 is None):
            raise ValueError("give both private prices or none")
        return self


def admin_pages(database_url, clock):
    pages = APIRouter()
    limits = Limits(messages=LOGINS_AN_HOUR)

    def logged_in(request: Request):
        """S7: the ID of the building that is logged in."""
        cookie = request.cookies.get(COOKIE)
        with database.connect(database_url) as db:
            building_id = cookie and database.find_session(db, hash_cookie(cookie), clock())
        if not building_id:
            raise HTTPException(401)
        return building_id

    BuildingId = Annotated[int, Depends(logged_in)]

    @pages.post("/api/login")
    def login(sent: Login, request: Request, response: Response):
        now = clock()
        if not limits.may_send(request.client.host, now):
            raise HTTPException(429, "Too many tries. Please wait an hour.")
        with database.connect(database_url) as db:
            building = database.find_login(db, sent.login)
            if not password_is_right(sent.password, building and building.password_hash):
                raise HTTPException(401)
            cookie = new_cookie()
            database.start_session(db, building.id, hash_cookie(cookie), now + STAYS_LOGGED_IN)
        secure = request.url.scheme == "https"
        max_age = int(STAYS_LOGGED_IN.total_seconds())
        response.set_cookie(COOKIE, cookie, max_age=max_age, secure=secure, httponly=True, samesite="strict")

    @pages.post("/api/logout")
    def logout(request: Request, response: Response):
        with database.connect(database_url) as db:
            database.end_session(db, hash_cookie(request.cookies.get(COOKIE, "")))
        response.delete_cookie(COOKIE)

    @pages.get("/api/admin")
    def everything(building_id: BuildingId):
        with database.connect(database_url) as db:
            building = database.get_building(db, building_id)
            return {
                "name": building.name,
                "link": f"/building/{building.code}",
                "history": database.load_history(db, building_id),
                "costs": all_costs(building, database.load_events(db, building_id), clock()),
                "people": [show_person(person) for person in database.load_people(db, building_id)],
            }

    @pages.put("/api/admin/tankers/{event_id}")
    def change_tanker(event_id: int, sent: TankerChange, building_id: BuildingId):
        with database.connect(database_url) as db:
            if not database.set_private(db, building_id, event_id, sent.private):
                raise HTTPException(404)

    @pages.put("/api/admin/prices")
    def change_prices(sent: NewPrices, building_id: BuildingId):
        with database.connect(database_url) as db:
            database.set_prices(db, building_id, **sent.model_dump())

    @pages.post("/api/admin/people")
    def add_person(sent: NewPerson, building_id: BuildingId):
        with database.connect(database_url) as db:
            database.add_person(db, building_id, sent.name, sent.role, sent.language, sent.email or None)

    @pages.delete("/api/admin/people/{person_id}")
    def delete_person(person_id: int, building_id: BuildingId):
        with database.connect(database_url) as db:
            database.delete_person(db, building_id, person_id)

    return pages


def show_person(person):
    """S3: the WhatsApp ID stays on the server."""
    return {
        "id": person.id,
        "name": person.name,
        "role": person.role,
        "language": person.language,
        "email": person.email,
        "joined": person.whatsapp_id is not None,
        "join_code": person.join_code,
    }


def all_costs(building, events, now):
    """C3: every month with a tanker, and this month, newest first."""
    board = Prices(building.board_price_5000, building.board_price_10000)
    private = None
    if building.private_price_5000 is not None:
        private = Prices(building.private_price_5000, building.private_price_10000)
    return cost_report(events, now, board, private, building.flats)


def cost_report(events, now, board, private, flats):
    deliveries = [Delivery(event.time, event.litres, event.private) for event in events if event.kind == "arrived"]
    months = sorted({month_of(now), *(month_of(delivery.time) for delivery in deliveries)}, reverse=True)
    return {
        "prices": {
            "board_5000": board.for_5000,
            "board_10000": board.for_10000,
            "private_5000": private and private.for_5000,
            "private_10000": private and private.for_10000,
        },
        "months": [
            {"month": f"{year}-{month:02}"} | asdict(month_costs(deliveries, (year, month), board, private, flats))
            for year, month in months
        ],
    }
