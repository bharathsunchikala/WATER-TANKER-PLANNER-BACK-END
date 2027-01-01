"""The web address of everything: the "try it" box, the residents' screen, and the website itself.

Start it with: uvicorn app.api:create_app --factory
"""

import json
import os
import re
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import AwareDatetime, BaseModel, Field, model_validator

from app import database
from app.accuracy import compare
from app.admin import admin_pages, cost_report
from app.ai_reader import AiReader
from app.conversation import Waiting, reply_to
from app.costs import BOARD_PRICES, Prices
from app.demo import DEMO_SUMP, HOMES, demo_events, scenarios
from app.forecast import Event, in_time_order, make_forecast
from app.hourly import tell_owner_whatsapp_is_down
from app.limits import AI_READS_A_DAY_FOR_ALL, Limits
from app.mail import Mail
from app.messages import BIGGEST_TANKER, SMALLEST_TANKER
from app.screen import make_screen
from app.settings import FRONTEND, from_environment
from app.texts import say
from app.voice import VoiceReader
from app.watchman import answer_message
from app.whatsapp import WhatsApp, read_messages, signature_is_right

WEBSITE = FRONTEND / "dist"
DEMO_LASTS = timedelta(hours=12)  # after that, the visitor's copy starts again
MOST_EVENTS = 400  # more than 12 hours of messages can add

Language = Literal["en", "te", "hi"]
Kind = Literal["level", "finished", "booked", "arrived", "tap"]
Feet = Annotated[float, Field(ge=0, le=DEMO_SUMP.full_depth_ft)]
Litres = Annotated[float, Field(ge=SMALLEST_TANKER, le=BIGGEST_TANKER)]

# Tells the browser to load things only from this site, and not to tell other sites the private link
HEADERS = {
    "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
}


class DemoEvent(BaseModel):
    """One message that this visitor has confirmed."""

    kind: Kind
    time: AwareDatetime
    feet: Feet | None = None
    litres: Litres | None = None
    private: bool = False

    @model_validator(mode="after")
    def has_its_number(self):
        needs_feet, needs_litres = self.kind == "level", self.kind == "arrived"
        if needs_feet != (self.feet is not None) or needs_litres != (self.litres is not None):
            raise ValueError("a level needs feet, a tanker needs litres, and nothing else has a number")
        return self


class DemoWaiting(BaseModel):
    """The message that waits for a "yes"."""

    kind: Kind
    time: AwareDatetime
    feet: Feet | None = None
    litres: Litres | None = None
    question: Literal["confirm", "litres", "tap", "level"] = "confirm"
    private: bool = False

    @model_validator(mode="after")
    def has_its_number(self):
        if self.question not in ("litres", "level"):
            DemoEvent(kind=self.kind, time=self.time, feet=self.feet, litres=self.litres)
        return self


class Demo(BaseModel):
    """T1: a visitor's own copy of the demo building. It lives in the browser, not on the server."""

    started: AwareDatetime | None = None
    added: Annotated[list[DemoEvent], Field(max_length=MOST_EVENTS)] = []
    waiting: DemoWaiting | None = None


class ScreenRequest(BaseModel):
    demo: Demo = Demo()
    language: Language = "en"


class MessageRequest(ScreenRequest):
    text: Annotated[str, Field(max_length=200)]  # T5


def current_demo(demo, now):
    """The copy that the browser sent, or a new one when it is too old."""
    if not demo.started or not now - DEMO_LASTS <= demo.started <= now:
        # Seed the level before the first message. Equal timestamps mean a
        # reading already includes that supply, which would hide a first tanker.
        return Demo(started=now - timedelta(microseconds=1))
    added = [event for event in demo.added if demo.started <= event.time <= now]
    waiting = demo.waiting if demo.waiting and demo.started <= demo.waiting.time <= now else None
    return Demo(started=demo.started, added=added, waiting=waiting)


def all_events(demo):
    return demo_events(demo.started) + [Event(**event.model_dump()) for event in demo.added]


def demo_answer(demo, language, now):
    forecast = make_forecast(all_events(demo), DEMO_SUMP, now)
    screen = make_screen(forecast, DEMO_SUMP, language)
    screen["scenarios"] = scenarios(forecast, language)
    return {"demo": demo, "screen": screen}


def utc_now():
    return datetime.now(UTC)


def create_app(settings=None, clock=utc_now, ask_ai=None, whatsapp=None, mail=None, read_voice=None):
    """The whole app. The tests pass pretend parts, and the server passes nothing."""
    settings = settings or from_environment(os.environ)
    database_url = settings.database_url
    ask_ai = ask_ai or AiReader(settings.ai_key).read
    whatsapp = whatsapp or WhatsApp(settings.whatsapp_key, settings.whatsapp_phone_number_id)
    read_voice = read_voice or VoiceReader(settings.speech_key, whatsapp).read
    voice_limits = Limits(ai_reads=10, ai_reads_for_all=50)
    mail = mail or Mail(settings.mail_server, settings.mail_user, settings.mail_password, settings.mail_sender)
    limits = Limits()
    whatsapp_limits = Limits(ai_reads=AI_READS_A_DAY_FOR_ALL)  # T5: WhatsApp has its own limit
    app = FastAPI(title="Water Tanker Planner", docs_url=None, redoc_url=None, openapi_url=None)
    if database_url:
        with database.connect(database_url) as db:
            database.create_tables(db)

    @app.exception_handler(RequestValidationError)
    async def wrong_request(request, error):
        """T2: the usual answer repeats what was sent. This one does not."""
        return JSONResponse({"detail": "This request is not valid."}, status_code=422)

    @app.middleware("http")
    async def add_headers(request, call_next):
        response = await call_next(request)
        response.headers.update(HEADERS)
        return response

    @app.get("/api/health")
    def health():
        if database_url:
            with database.connect(database_url) as db:
                db.execute("SELECT 1")
        return {"ok": True, "database": bool(database_url)}

    @app.post("/api/try/screen")
    def try_screen(sent: ScreenRequest):
        now = clock()
        return demo_answer(current_demo(sent.demo, now), sent.language, now)

    @app.post("/api/try/committee")
    def try_committee(sent: ScreenRequest):
        """T8: use only the demo events, even on a server with a database."""
        now = clock()
        events = in_time_order(all_events(current_demo(sent.demo, now)))
        return {
            "history": [asdict(event) | {"id": i} for i, event in enumerate(reversed(events))],
            "costs": cost_report(events, now, BOARD_PRICES, Prices(1500, 3000), HOMES),
        }

    @app.post("/api/try/message")
    def try_message(sent: MessageRequest, request: Request):
        """T2: works out the answer and forgets it. Nothing is saved, and the text is never logged."""
        now, visitor = clock(), request.client.host
        if not limits.may_send(visitor, now):
            raise HTTPException(429, say(sent.language, "too_many"))

        def ask_ai_within_limits(text):
            return ask_ai(text) if text.strip() and limits.may_ask_ai(visitor, now) else None

        demo = current_demo(sent.demo, now)
        waiting = Waiting(**demo.waiting.model_dump()) if demo.waiting else None
        answer = reply_to(sent.text, now, waiting, all_events(demo), DEMO_SUMP, sent.language, ask_ai_within_limits)
        demo.added += [DemoEvent(**vars(event)) for event in answer.saved]
        demo.waiting = DemoWaiting(**vars(answer.waiting)) if answer.waiting else None
        reply = {"lines": answer.lines, "choices": answer.choices, "understood": answer.understood}
        return reply | demo_answer(demo, sent.language, now)

    @app.get("/api/buildings/{code}")
    def building_screen(code: str, response: Response, language: Language = "en"):
        """The main screen for residents. The building's name is not sent (S8)."""
        response.headers["X-Robots-Tag"] = "noindex"
        building, events = load_building(database_url, code)
        if not building:
            raise HTTPException(404)
        return {"screen": make_screen(make_forecast(events, building.sump, clock()), building.sump, language)}

    @app.get("/api/whatsapp")
    def meta_checks_the_address(request: Request):
        sent, expected = request.query_params.get("hub.verify_token"), settings.whatsapp_verify_token
        if not expected or sent != expected:
            raise HTTPException(403)
        return PlainTextResponse(request.query_params.get("hub.challenge", ""))

    @app.post("/api/whatsapp")
    async def whatsapp_delivery(request: Request):
        """W2: only Meta knows the signature. An error here makes Meta send the message again later."""
        body = await request.body()
        if not signature_is_right(body, request.headers.get("X-Hub-Signature-256"), settings.whatsapp_app_secret):
            raise HTTPException(403)
        for message in read_messages(json.loads(body)):
            await run_in_threadpool(answer_on_whatsapp, message)
        return {"ok": True}

    def answer_on_whatsapp(message):
        now = clock()

        def ask_ai_within_limits(text):
            return ask_ai(text) if text.strip() and whatsapp_limits.may_ask_ai("whatsapp", now) else None

        def voice_within_limits(media_id, language):
            if voice_limits.may_ask_ai(message.user_id, now):
                return read_voice(media_id, language)
            return None

        with database.connect(database_url) as db:
            lines = answer_message(db, message, ask_ai_within_limits, voice_within_limits)
        if lines and not whatsapp.send(message.user_id, lines):
            with database.connect(database_url) as db:
                tell_owner_whatsapp_is_down(db, settings, mail, now)

    @app.get("/api/accuracy")
    def accuracy():
        """A1: only real tanks, each with its label. The demo building is not in the database."""
        if not database_url:
            return {"tanks": []}
        with database.connect(database_url) as db:
            return {"tanks": [tank_accuracy(db, building) for building in database.all_buildings(db)]}

    if database_url:
        app.include_router(admin_pages(database_url, clock))
    if (WEBSITE / "index.html").is_file():
        serve_website(app)
    return app


def tank_accuracy(db, building):
    """Section 8: the results for readings that came live, and for readings from paper (A8)."""
    events = database.load_events(db, building.id)

    def results(replayed):
        forecasts = database.load_forecasts(db, building.id, replayed)
        if replayed and not forecasts:
            return None
        found = [compare(forecasts, events, building.sump, hours) for hours in (24, 48)]
        return [asdict(result) | {"verdict": result.verdict} for result in found]

    return {"label": building.label, "live": results(replayed=False), "replayed": results(replayed=True)}


def load_building(database_url, code):
    if not database_url or not re.fullmatch(r"[\w-]{1,64}", code, re.ASCII):
        return None, []
    with database.connect(database_url) as db:
        building = database.find_building(db, code)
        return building, database.load_events(db, building.id) if building else []


def serve_website(app):
    """The built website. Every page is the same file, and it reads from the address what to show."""

    @app.get("/building/{code}")
    @app.get("/committee")
    def private_page():
        return FileResponse(WEBSITE / "index.html", headers={"X-Robots-Tag": "noindex"})

    @app.get("/book")
    @app.get("/track")
    @app.get("/history")
    @app.get("/voice")
    @app.get("/sim")
    @app.get("/explore")
    @app.get("/about")
    @app.get("/accuracy")
    @app.get("/demo/committee")
    @app.get("/tankers")
    def public_page():
        return FileResponse(WEBSITE / "index.html")

    app.mount("/", StaticFiles(directory=WEBSITE, html=True))
