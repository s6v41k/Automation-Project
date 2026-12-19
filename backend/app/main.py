from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from prometheus_fastapi_instrumentator import Instrumentator
from sqlalchemy.orm import Session

from app.config import FRONTEND_URL
from app.database import get_db
from app.deps import get_current_user
from app.migrate import upgrade_database
from app.models import Course, CourseStatus, User
from app.reviews import rating_stats
from app.routers import (
    account,
    auth,
    catalog_admin,
    certificates,
    exports_admin,
    favorites,
    internal,
    learn,
    nudges_admin,
    orders,
    payments,
    promos_admin,
    referrals,
    refunds_admin,
    related,
    reports_admin,
    reviews,
    reviews_admin,
    support,
    team,
    users_admin,
)
from app.schemas import CourseOut, MeOut
from app.views import view_totals


@asynccontextmanager
async def lifespan(app: FastAPI):
    upgrade_database()
    yield


app = FastAPI(title="LoopCasts API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    # The frontend's own origin, from config — not a hardcoded localhost, so a
    # real deployment doesn't need a code change (or an open "*") to work.
    allow_origins=[FRONTEND_URL],
    allow_methods=["*"],
    allow_headers=["*"],
    # Content-Disposition: the data export is a file download, the browser
    # needs to see its name. WWW-Authenticate: how the frontend recognises an
    # expired session (see BEARER_CHALLENGE in app/security.py).
    expose_headers=["Content-Disposition", "WWW-Authenticate"],
)
app.include_router(auth.router)
app.include_router(account.router)
app.include_router(internal.router)
app.include_router(reports_admin.router)
app.include_router(orders.router)
app.include_router(payments.router)
app.include_router(learn.router)
app.include_router(certificates.router)
app.include_router(catalog_admin.router)
app.include_router(team.router)
app.include_router(reviews.router)
app.include_router(favorites.router)
app.include_router(referrals.router)
app.include_router(related.router)
app.include_router(reviews_admin.router)
app.include_router(nudges_admin.router)
app.include_router(refunds_admin.router)
app.include_router(exports_admin.router)
app.include_router(users_admin.router)
app.include_router(promos_admin.router)
app.include_router(support.router)
Instrumentator().instrument(app).expose(app)


@app.get("/health")
def health():
    return {"status": "ok"}


def _with_rating(course: Course, stats: dict, views: dict | None = None) -> CourseOut:
    out = CourseOut.model_validate(course)
    out.view_count = (views or {}).get(course.id, 0)
    out.rating_average, out.rating_count = stats.get(course.id, (None, 0))
    return out


@app.get("/courses", response_model=list[CourseOut])
def list_courses(db: Session = Depends(get_db)):
    courses = db.query(Course).filter(Course.status == CourseStatus.live).all()
    stats = rating_stats(db, [c.id for c in courses])
    views = view_totals(db, [c.id for c in courses])
    return [_with_rating(c, stats, views) for c in courses]


@app.get("/courses/{course_id}", response_model=CourseOut)
def get_course(course_id: int, db: Session = Depends(get_db)):
    course = db.query(Course).filter(Course.id == course_id, Course.status == CourseStatus.live).first()
    if not course:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found")
    return _with_rating(course, rating_stats(db, [course.id]), view_totals(db, [course.id]))


@app.get("/me", response_model=MeOut)
def me(user: User = Depends(get_current_user)):
    return user
