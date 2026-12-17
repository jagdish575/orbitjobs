from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.models import (
    CandidateProfile,
    CandidateSkill,
    EmailNotification,
    JobAlert,
    NotificationPreference,
    Role,
    Skill,
    User,
    UserRole,
)
from app.notifications.producers import run_alerts, run_digests, run_reminders
from tests.factories import make_job

NOW = datetime(2026, 12, 16, 9, 0, tzinfo=UTC)


def candidate(db, email="c@example.com", skills=("Python", "SQL"), verified_days=10, **profile):
    user = User(
        email=email,
        password_hash="x",
        full_name="Cand Idate",
        preferred_locale="en",
        email_verified_at=NOW - timedelta(days=verified_days),
    )
    db.add(user)
    db.flush()
    db.add(UserRole(user_id=user.id, role=Role.candidate))
    p = CandidateProfile(
        user_id=user.id,
        current_title=profile.pop("title", "Python Developer"),
        country="DE",
        years_experience=4,
        experience=[],
        education=[],
        certifications=[],
        projects=[],
        preferred_titles=[],
        preferred_industries=[],
        preferred_countries=[],
        employment_types=[],
        workplace_types=[],
        **profile,
    )
    db.add(p)
    db.flush()
    for name in skills:
        skill = db.scalar(select(Skill).where(Skill.slug == name.lower())) or Skill(
            name=name, slug=name.lower()
        )
        db.add(skill)
        db.flush()
        db.add(CandidateSkill(profile_id=p.id, skill_id=skill.id))
    db.flush()
    db.refresh(user)
    return user


def published(db, minutes_ago=5, **kw):
    kw.setdefault("title", "Python Developer")
    kw.setdefault("skills", ["Python", "SQL"])
    return make_job(db, published_at=NOW - timedelta(minutes=minutes_ago), **kw)


def alert(db, user, query, frequency="instant", **kw):
    a = JobAlert(
        user_id=user.id,
        name=kw.pop("name", "Python"),
        query=query,
        frequency=frequency,
        created_at=NOW - timedelta(days=1),
        **kw,
    )
    db.add(a)
    db.flush()
    return a


def emails(db, kind=None):
    q = select(EmailNotification).order_by(EmailNotification.created_at)
    if kind:
        q = q.where(EmailNotification.kind == kind)
    return db.scalars(q).all()


def test_two_alerts_one_job_one_email_and_rerun_sends_nothing(db):
    u = candidate(db)
    job = published(db)
    alert(db, u, {"q": "python"}, name="First")
    alert(db, u, {"skill": "python"}, name="Second")
    assert run_alerts(db, "instant", NOW) == 1
    sent = emails(db, "job_alert")
    assert len(sent) == 1 and [j["url"].rsplit("/", 1)[-1] for j in sent[0].context["jobs"]] == [
        job.slug
    ]
    assert run_alerts(db, "instant", NOW + timedelta(hours=2)) == 0
    assert len(emails(db, "job_alert")) == 1


def test_hourly_cap_defers_the_second_alert(db):
    u = candidate(db)
    published(db, title="Python Developer")
    published(db, title="Data Analyst", skills=["SQL"])
    alert(db, u, {"q": "python"}, name="Python")
    second = alert(db, u, {"q": "analyst"}, name="Analyst")
    assert run_alerts(db, "instant", NOW) == 1
    assert second.last_run_at is None  # deferred, its jobs wait
    assert run_alerts(db, "instant", NOW + timedelta(minutes=15)) == 0
    assert run_alerts(db, "instant", NOW + timedelta(minutes=61)) == 1
    assert [e.context["alert"] for e in emails(db, "job_alert")] == ["Python", "Analyst"]


def test_only_new_jobs_and_off_alerts_never_run(db):
    u = candidate(db)
    published(db, minutes_ago=60 * 24 * 3)  # before the alert existed
    a = alert(db, u, {"q": "python"})
    off = alert(db, u, {"q": "python"}, frequency="off", name="Off")
    assert run_alerts(db, "instant", NOW) == 0
    assert a.last_run_at == NOW and off.last_run_at is None


def test_min_match_filters(db):
    u = candidate(db, skills=("Go",), title="Gardener")
    published(db)
    alert(db, u, {"q": "python"}, min_match=90)
    assert run_alerts(db, "instant", NOW) == 0


def test_alert_email_has_at_most_ten_jobs(db):
    u = candidate(db)
    for i in range(12):
        published(db, minutes_ago=i + 1)
    alert(db, u, {"q": "python"}, frequency="daily")
    run_alerts(db, "daily", NOW)
    assert len(emails(db, "job_alert")[0].context["jobs"]) == 10


def test_unverified_user_gets_no_alert(db):
    u = candidate(db)
    u.email_verified_at = None
    published(db)
    alert(db, u, {"q": "python"})
    assert run_alerts(db, "instant", NOW) == 0


def test_digest_is_opt_in_and_needs_matches(db):
    u = candidate(db, skills=("Python", "SQL"))
    published(db, minutes_ago=60)
    assert run_digests(db, "weekly", NOW) == 0  # default preference: off
    db.add(NotificationPreference(user_id=u.id, digest="weekly"))
    db.flush()
    assert run_digests(db, "weekly", NOW) == 1
    note = emails(db, "digest_weekly")[0]
    assert note.context["jobs"][0]["match"] >= 60
    assert run_digests(db, "weekly", NOW) == 0  # same period, same jobs: nothing new


def test_digest_without_matches_sends_nothing(db):
    u = candidate(db, skills=("Nursing",), title="Nurse")
    db.add(NotificationPreference(user_id=u.id, digest="daily"))
    db.flush()
    published(db)
    assert run_digests(db, "daily", NOW) == 0


def test_reminders_off_by_default(db):
    candidate(db, skills=(), title=None)
    assert run_reminders(db, NOW) == 0


def test_reminders_at_most_twice_thirty_days_apart(db):
    u = candidate(db, skills=(), title=None, verified_days=5)
    db.add(NotificationPreference(user_id=u.id, reminders=True))
    db.flush()
    assert run_reminders(db, NOW) == 1
    assert run_reminders(db, NOW + timedelta(days=10)) == 0
    assert run_reminders(db, NOW + timedelta(days=31)) == 1
    assert run_reminders(db, NOW + timedelta(days=90)) == 0
    assert len(emails(db, "profile_reminder")) == 2


def test_reminder_waits_three_days_after_verification(db):
    fresh = candidate(db, email="fresh@example.com", skills=(), title=None, verified_days=1)
    db.add(NotificationPreference(user_id=fresh.id, reminders=True))
    db.flush()
    assert run_reminders(db, NOW) == 0


def test_beat_schedule():
    from workers.celery_app import celery_app

    schedule = celery_app.conf.beat_schedule
    expected = {
        "alerts-instant": "workers.tasks.alerts_instant_task",
        "alerts-daily": "workers.tasks.alerts_daily_task",
        "alerts-weekly": "workers.tasks.alerts_weekly_task",
        "digest-daily": "workers.tasks.digest_daily_task",
        "digest-weekly": "workers.tasks.digest_weekly_task",
        "reminders": "workers.tasks.reminders_task",
        "send-emails": "workers.tasks.send_queued_emails_task",
        "wipe-resume-text": "workers.tasks.wipe_resume_text_task",
    }
    for name, task in expected.items():
        assert schedule[name]["task"] == task, name
    daily = schedule["digest-daily"]["schedule"]
    weekly = schedule["digest-weekly"]["schedule"]
    assert daily.hour == {7} and daily.minute == {0}
    assert weekly.day_of_week == {1} and weekly.hour == {7}


def test_a_held_back_reminder_is_tried_again_later(db):
    from app.models import EmailNotification as Note

    u = candidate(db, skills=(), title=None, verified_days=5)
    db.add(NotificationPreference(user_id=u.id, reminders=True))
    for i in range(4):  # the day's cap is already used
        db.add(
            Note(
                user_id=u.id,
                email=u.email,
                kind="digest_daily",
                locale="en",
                context={},
                dedupe_key=f"other:{i}",
                status="sent",
                created_at=NOW,
            )
        )
    db.flush()
    assert run_reminders(db, NOW) == 0
    assert run_reminders(db, NOW + timedelta(hours=1)) == 0  # same day: still capped
    assert run_reminders(db, NOW + timedelta(days=1)) == 1  # next day it goes out
