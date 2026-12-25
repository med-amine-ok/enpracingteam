"""
The e-mails of the notifications (apps/communication/notify.py EMAILED), in the language each
person chose in their profile (else the site's). Sent through Django's task framework
(settings.TASKS): at once on this computer, by a worker in production, without changing this code.

Every notification e-mail is rendered in both plain text and branded HTML (fr/en/ar with RTL
support for Arabic), verified against `FORBIDDEN_RANKING_TERMS` on operational work/BOM kinds,
and recorded in `NotificationLog` (`sent` / `failed`).
"""

import logging
from decimal import Decimal

from django.conf import settings
from django.core.mail import EmailMultiAlternatives, send_mail
from django.tasks import task
from django.template.loader import render_to_string
from django.utils import formats, timezone, translation
from django.utils.dateparse import parse_date, parse_datetime
from django.utils.html import escape
from django.utils.translation import gettext as _, ngettext

from apps.members.authorization import AccessContext
from apps.members.models import ALWAYS_EMAILED, EmailTopic, Member
from apps.subsystems.models import step_display_name
from apps.tasks.models import BlockerSeverity

from . import work_emails
from .guards import RANKING_GUARDED_KINDS, assert_no_ranking_terms
from .models import (
    Notification,
    NotificationEventType,
    NotificationKind as Kind,
    NotificationLog,
    NotificationLogStatus,
)

logger = logging.getLogger("communication.notifications")

# The subject of each e-mailed kind (apps/communication/notify.py EMAILED): a member may turn a subject
# off in their profile (decision D-023), except the warnings and exclusions.
TOPICS = {
    Kind.TASK_ASSIGNED: EmailTopic.TASKS, Kind.VALIDATION_REQUESTED: EmailTopic.TASKS,
    Kind.TASK_DUE_SOON: EmailTopic.TASKS, Kind.TASK_OVERDUE: EmailTopic.TASKS, Kind.TASK_SUBMITTED: EmailTopic.TASKS,
    Kind.TASK_REVISION: EmailTopic.TASKS, Kind.BLOCKER_DECLARED: EmailTopic.TASKS,
    Kind.BOM_SUBMITTED: EmailTopic.TASKS, Kind.BOM_APPROVED: EmailTopic.TASKS,
    Kind.BOM_CHANGES_REQUESTED: EmailTopic.TASKS,
    Kind.DELIVERABLE_REMINDER: EmailTopic.TASKS, Kind.DELIVERABLE_LATE: EmailTopic.TASKS,
    Kind.WORK_EVENT: EmailTopic.TASKS,
    Kind.PURCHASE_APPROVAL_REQUESTED: EmailTopic.PURCHASES, Kind.PURCHASE_TO_ORDER: EmailTopic.PURCHASES,
    Kind.STOCK_LOW: EmailTopic.PURCHASES, Kind.BUDGET_EXCEEDED: EmailTopic.PURCHASES,
    Kind.MEETING_SCHEDULED: EmailTopic.SESSIONS, Kind.MEETING_UPDATED: EmailTopic.SESSIONS,
    Kind.MEETING_REMINDER: EmailTopic.SESSIONS, Kind.ACTION_ASSIGNED: EmailTopic.SESSIONS,
    Kind.LOAN_REQUESTED: EmailTopic.WORKSHOP, Kind.LOAN_OVERDUE: EmailTopic.WORKSHOP,
    Kind.RESERVATION_CANCELLED: EmailTopic.WORKSHOP,
    Kind.RANKING_PUBLISHED: EmailTopic.RANKING, Kind.RANKING_TO_PUBLISH: EmailTopic.RANKING,
    Kind.VOLUNTEERING_REMINDER: EmailTopic.VOLUNTEERING,
    Kind.WARNING_REPORTED: EmailTopic.DISCIPLINE, Kind.WARNING_ISSUED: EmailTopic.DISCIPLINE,
    Kind.EXCLUSION_PENDING: EmailTopic.DISCIPLINE,
}

WARNING_KINDS = frozenset(
    {
        Kind.TASK_OVERDUE,
        Kind.DELIVERABLE_LATE,
        Kind.BOM_CHANGES_REQUESTED,
        Kind.TASK_REVISION,
        Kind.BLOCKER_DECLARED,
        Kind.BUDGET_EXCEEDED,
        Kind.STOCK_LOW,
        Kind.LOAN_OVERDUE,
        Kind.RESERVATION_CANCELLED,
        Kind.WARNING_REPORTED,
        Kind.WARNING_ISSUED,
        Kind.EXCLUSION_PENDING,
    }
)

_STATUS_TRANSLATIONS: dict[str, dict[str, str]] = {
    "draft": {"en": "Draft", "fr": "Brouillon", "ar": "مسودة"},
    "in_review": {"en": "In review", "fr": "En revue", "ar": "قيد المراجعة"},
    "approved": {"en": "Approved", "fr": "Approuvé", "ar": "معتمد"},
    "superseded": {"en": "Superseded", "fr": "Remplacé", "ar": "مستبدل"},
    "planning": {"en": "Planning", "fr": "En planification", "ar": "قيد التخطيط"},
    "active": {"en": "Active", "fr": "Actif", "ar": "نشط"},
    "ready": {"en": "Ready", "fr": "Prêt", "ar": "جاهز"},
    "in_progress": {"en": "In progress", "fr": "En cours", "ar": "قيد التنفيذ"},
    "submitted": {"en": "Submitted for review", "fr": "Soumis pour revue", "ar": "مُرسَل للمراجعة"},
    "revision_requested": {"en": "Revision requested", "fr": "Révision demandée", "ar": "تعديل مطلوب"},
    "validated": {"en": "Validated", "fr": "Validé", "ar": "تم التحقق"},
    "completed": {"en": "Completed", "fr": "Terminé", "ar": "مكتمل"},
    "cancelled": {"en": "Cancelled", "fr": "Annulé", "ar": "ملغى"},
    "pending_review": {"en": "Pending review", "fr": "En attente de validation", "ar": "بانتظار المراجعة"},
    "rejected": {"en": "Rejected", "fr": "Rejeté", "ar": "مرفوض"},
}


def _lang_key(language: str | None) -> str:
    code = (language or settings.LANGUAGE_CODE or "fr").split("-")[0].lower()
    return code if code in ("en", "fr", "ar") else "fr"


def _tr(language: str, *, en: str, fr: str, ar: str) -> str:
    """Resolve localized copy for en/fr/ar (falls back cleanly when compiled .mo lacks new strings)."""
    lang = _lang_key(language)
    if lang == "en":
        return en
    translated = _(en)
    if translated != en:
        return translated
    return ar if lang == "ar" else fr


def _status_label(status: str, language: str) -> str:
    if not status:
        return "—"
    entry = _STATUS_TRANSLATIONS.get(status)
    if entry:
        return entry[_lang_key(language)]
    return status


def _display_name(member: Member | None) -> str:
    if member is None:
        return ""
    full = f"{member.first_name} {member.last_name}".strip()
    return full or member.email


def wants_email(member, kind):
    """Whether `member` receives the e-mail of a notification of this kind (read when it is sent, so that a
    choice made meanwhile counts). Option B: unauthorized members NEVER receive RANKING emails."""
    topic = TOPICS.get(kind)
    if topic == EmailTopic.RANKING and not AccessContext(member).can_access_ranking:
        return False
    return topic is None or topic in ALWAYS_EMAILED or topic not in (member.muted_email_topics or [])


def page_url(notification, language):
    """The ERP page of what the notification is about."""
    if notification.related_entity_type == "bom":
        return f"{settings.FRONTEND_URL}/{language}/bom/{notification.related_entity_id}"
    if notification.related_entity_type == "deliverable":
        return f"{settings.FRONTEND_URL}/{language}/work/deliverables/{notification.related_entity_id}"
    if notification.related_entity_type == "work_order":
        return f"{settings.FRONTEND_URL}/{language}/work/orders/{notification.related_entity_id}"
    if notification.related_entity_type == "blocker":
        return f"{settings.FRONTEND_URL}/{language}/work/blockers"
    if notification.related_entity_type in ("dependency_link", "dependency_proposal"):
        return f"{settings.FRONTEND_URL}/{language}/work/dependencies"
    if notification.related_entity_type == "project":
        return f"{settings.FRONTEND_URL}/{language}/projects/{notification.related_entity_id}"
    if notification.related_entity_type == "subsystem":
        return f"{settings.FRONTEND_URL}/{language}/projects/{notification.data['project_id']}?tab=subsystems"
    if notification.related_entity_type == "stock_item":
        return f"{settings.FRONTEND_URL}/{language}/stock/{notification.related_entity_id}"
    if notification.related_entity_type == "budget":
        return f"{settings.FRONTEND_URL}/{language}/finance/budgets/{notification.related_entity_id}"
    if notification.related_entity_type == "document":
        return f"{settings.FRONTEND_URL}/{language}/documents/{notification.related_entity_id}"
    if notification.related_entity_type in ("objective", "training", "volunteering"):
        tab = {"objective": "objectives", "training": "trainings", "volunteering": ""}[notification.related_entity_type]
        return f"{settings.FRONTEND_URL}/{language}/engagement" + (f"/{tab}" if tab else "")
    if notification.related_entity_type == "warning":
        return f"{settings.FRONTEND_URL}/{language}/discipline/warnings/{notification.related_entity_id}"
    if notification.related_entity_type in ("discipline_report", "exclusion"):
        return f"{settings.FRONTEND_URL}/{language}/discipline"
    if notification.related_entity_type == "ranking":
        return f"{settings.FRONTEND_URL}/{language}/ranking"
    if notification.related_entity_type == "equipment":
        return f"{settings.FRONTEND_URL}/{language}/workshop/{notification.related_entity_id}"
    if notification.related_entity_type == "meeting":
        return f"{settings.FRONTEND_URL}/{language}/meetings/{notification.related_entity_id}"
    if notification.related_entity_type == "purchase_request":
        return f"{settings.FRONTEND_URL}/{language}/purchasing/requests/{notification.related_entity_id}"
    return f"{settings.FRONTEND_URL}/{language}/tasks/{notification.related_entity_id}"


def dinars(amount):
    """An amount in dinars, written the way of the active language (200 000,00 in French)."""
    return formats.number_format(Decimal(amount), decimal_pos=2, use_l10n=True, force_grouping=True)


def compose(notification):
    """Subject and lines of the e-mail, in the active language (None: this kind is not e-mailed)."""
    data = notification.data
    lang = translation.get_language() or settings.LANGUAGE_CODE

    if notification.kind == Kind.TASK_ASSIGNED:
        actor = notification.actor
        name = f"{actor.first_name} {actor.last_name}" if actor else ""
        lines = [_("%(actor)s assigned you the task “%(task)s” (project %(project)s).") % {**data, "actor": name}]
        if data.get("primary_id") == notification.member_id:
            lines.append(_("You are its main assignee."))
        return _("Task assigned to you: %(task)s") % data, lines
    if notification.kind == Kind.VALIDATION_REQUESTED:
        values = {**data, "step": step_display_name(data["step"])}
        return _("Validation awaited: %(subsystem)s") % values, [
            _("The steps of the subsystem “%(subsystem)s” (project %(project)s) before “%(step)s” are done: "
              "it awaits your validation.") % values
        ]
    if notification.kind in (Kind.TASK_DUE_SOON, Kind.TASK_OVERDUE):
        due = parse_date(data["due_date"])
        values = {**data, "date": formats.date_format(due, "DATE_FORMAT")}
        if notification.kind == Kind.TASK_OVERDUE:
            return _("🔴 Overdue: %(task)s") % values, [
                _("The task “%(task)s” (project %(project)s) was due on %(date)s and is still not done.") % values
            ]
        days = (due - timezone.localdate()).days
        subject = (
            ngettext("Due in %(days)d day: %(task)s", "Due in %(days)d days: %(task)s", days) % {**values, "days": days}
            if days > 0
            else _("Due today: %(task)s") % values
        )
        return subject, [
            _("The task “%(task)s” (project %(project)s) is due on %(date)s and is not done yet.") % values
        ]
    if notification.kind in (Kind.BOM_SUBMITTED, Kind.BOM_APPROVED, Kind.BOM_CHANGES_REQUESTED):
        actor = notification.actor
        actor_name = _display_name(actor) or _tr(lang, en="Someone", fr="Quelqu'un", ar="أحد الأعضاء")
        values = {
            "actor": actor_name,
            "bom": data.get("bom", ""),
            "revision": data.get("revision", ""),
            "project": data.get("project", ""),
        }
        if notification.kind == Kind.BOM_SUBMITTED:
            subject = _tr(
                lang,
                en="BOM to review: %(bom)s (%(revision)s)",
                fr="BOM à examiner : %(bom)s (%(revision)s)",
                ar="قائمة مواد للمراجعة: %(bom)s (%(revision)s)",
            ) % values
            line = _tr(
                lang,
                en="%(actor)s submitted the Bill of Materials “%(bom)s” (%(revision)s) for project %(project)s: it awaits your review.",
                fr="%(actor)s a soumis la nomenclature « %(bom)s » (%(revision)s) du projet %(project)s : elle attend votre examen.",
                ar="أرسل %(actor)s قائمة المواد «%(bom)s» (%(revision)s) لمشروع %(project)s وهي بانتظار مراجعتك.",
            ) % values
            return subject, [line]
        if notification.kind == Kind.BOM_APPROVED:
            subject = _tr(
                lang,
                en="BOM approved: %(bom)s (%(revision)s)",
                fr="BOM approuvée : %(bom)s (%(revision)s)",
                ar="تمت الموافقة على قائمة المواد: %(bom)s (%(revision)s)",
            ) % values
            line = _tr(
                lang,
                en="%(actor)s approved the Bill of Materials “%(bom)s” (%(revision)s) for project %(project)s.",
                fr="%(actor)s a approuvé la nomenclature « %(bom)s » (%(revision)s) du projet %(project)s.",
                ar="وافق %(actor)s على قائمة المواد «%(bom)s» (%(revision)s) لمشروع %(project)s.",
            ) % values
            return subject, [line]
        subject = _tr(
            lang,
            en="BOM changes requested: %(bom)s (%(revision)s)",
            fr="Modifications demandées sur la BOM : %(bom)s (%(revision)s)",
            ar="طلب تعديلات على قائمة المواد: %(bom)s (%(revision)s)",
        ) % values
        line = _tr(
            lang,
            en="%(actor)s requested changes on the Bill of Materials “%(bom)s” (%(revision)s) for project %(project)s.",
            fr="%(actor)s a demandé des modifications sur la nomenclature « %(bom)s » (%(revision)s) du projet %(project)s.",
            ar="طلب %(actor)s تعديلات على قائمة المواد «%(bom)s» (%(revision)s) لمشروع %(project)s.",
        ) % values
        return subject, [line]
    if notification.kind == Kind.WORK_EVENT:
        actor_name = _display_name(notification.actor) or _tr(lang, en="Someone", fr="Quelqu'un", ar="أحد الأعضاء")
        return work_emails.compose_event(data, actor_name, _lang_key(lang))
    if notification.kind in (Kind.DELIVERABLE_REMINDER, Kind.DELIVERABLE_LATE):
        # Told to the leaders, when nobody assigned could act on it.
        issue = {
            "unassigned": _tr(lang, en="Nobody is assigned to it.", fr="Personne n'y est affecté.", ar="لم يُكلَّف به أحد."),
            "draft": _tr(lang, en="It is still a draft: nobody can start it.",
                         fr="C'est encore un brouillon : personne ne peut le commencer.",
                         ar="ما زال مسودة: لا يمكن لأحد البدء به."),
        }.get(data.get("issue"))
        raw_due = data.get("due_date") or ""
        due = parse_date(raw_due) if raw_due else None
        due_display = formats.date_format(due, "DATE_FORMAT") if due else "—"
        values = {
            "title": data.get("title", ""),
            "project": data.get("project", ""),
            "date": due_display,
            "days_left": data.get("days_left", 0),
            "days_overdue": data.get("days_overdue", 0),
        }
        if notification.kind == Kind.DELIVERABLE_REMINDER and not values["days_left"]:
            subject = _tr(
                lang, en="Due today: %(title)s", fr="À rendre aujourd'hui : %(title)s", ar="موعد التسليم اليوم: %(title)s",
            ) % values
            line = _tr(
                lang,
                en="The deliverable “%(title)s” (project %(project)s) is due today.",
                fr="Le livrable « %(title)s » (projet %(project)s) est à rendre aujourd'hui.",
                ar="موعد تسليم المخرج «%(title)s» (مشروع %(project)s) هو اليوم.",
            ) % values
            return subject, [line, *([issue] if issue else [])]
        if notification.kind == Kind.DELIVERABLE_REMINDER:
            subject = _tr(
                lang,
                en="Reminder D-%(days_left)s — Upcoming deliverable: %(title)s",
                fr="Rappel J-%(days_left)s — Échéance proche : %(title)s",
                ar="تذكير قبل %(days_left)s يوم — موعد تسليم قريب: %(title)s",
            ) % values
            line = _tr(
                lang,
                en="The deliverable “%(title)s” (project %(project)s) is due on %(date)s (%(days_left)s day(s) remaining).",
                fr="L'échéance du livrable « %(title)s » (projet %(project)s) est prévue le %(date)s (%(days_left)s jour(s) restant(s)).",
                ar="موعد تسليم المخرج «%(title)s» (مشروع %(project)s) هو %(date)s (متبقي %(days_left)s يوم/أيام).",
            ) % values
            return subject, [line, *([issue] if issue else [])]
        subject = _tr(
            lang,
            en="Overdue warning — Deliverable: %(title)s",
            fr="Avertissement de retard : %(title)s",
            ar="تنبيه تأخر المخرج: %(title)s",
        ) % values
        line = _tr(
            lang,
            en="Warning: the deliverable “%(title)s” (project %(project)s) passed its deadline on %(date)s (%(days_overdue)s day(s) overdue) and is not yet completed.",
            fr="Avertissement : le livrable « %(title)s » (projet %(project)s) a dépassé son échéance du %(date)s (%(days_overdue)s jour(s) de retard) et n'est pas encore terminé.",
            ar="تنبيه: تجاوز المخرج «%(title)s» (مشروع %(project)s) موعده النهائي بتاريخ %(date)s (متأخر بـ %(days_overdue)s يوم/أيام) ولم يكتمل بعد.",
        ) % values
        return subject, [line, *([issue] if issue else [])]
    if notification.kind == Kind.PURCHASE_APPROVAL_REQUESTED:
        if data["level"] == "operations":
            return _("Purchase to approve (Operations): %(part)s") % data, [
                _("%(requester)s asks for %(quantity)s × “%(part)s”; their leader approved it: it awaits the "
                  "approval of Operations.") % data
            ]
        return _("Purchase to approve: %(part)s") % data, [
            _("%(requester)s asks for %(quantity)s × “%(part)s”: it awaits your approval.") % data
        ]
    if notification.kind == Kind.STOCK_LOW:
        values = {**data, "place": data["location"] or _("place not given")}
        return _("Low stock: %(part)s") % values, [
            _("%(quantity)s left of “%(part)s” (%(place)s), at or below its threshold of %(threshold)s: "
              "think of asking for a purchase.") % values
        ]
    if notification.kind == Kind.BUDGET_EXCEEDED:
        values = {**data, "allocated": dinars(data["allocated"]), "spent": dinars(data["spent"])}
        return _("Budget exceeded: %(unit)s %(fiscal_year)s") % values, [
            _("The expenses of %(unit)s for %(fiscal_year)s (%(spent)s DA) are now above its budget of "
              "%(allocated)s DA.") % values
        ]
    if notification.kind in (Kind.TASK_SUBMITTED, Kind.TASK_REVISION, Kind.BLOCKER_DECLARED):
        actor = notification.actor
        values = {**data, "actor": f"{actor.first_name} {actor.last_name}" if actor else _("Someone")}
        if notification.kind == Kind.TASK_SUBMITTED:
            return _("To validate: %(task)s") % values, [
                _("%(actor)s submitted the task “%(task)s” (project %(project)s): it awaits your validation.") % values
            ]
        if notification.kind == Kind.TASK_REVISION:
            return _("To rework: %(task)s") % values, [
                _("%(actor)s sent the task “%(task)s” (project %(project)s) back for revision: “%(excerpt)s”")
                % values
            ]
        values["severity"] = BlockerSeverity(data["severity"]).label
        return _("Blocker on: %(task)s") % values, [
            _("%(actor)s declared a blocker (%(severity)s) on the task “%(task)s” (project %(project)s): "
              "“%(excerpt)s”. It awaits your decision.") % values
        ]
    if notification.kind in (Kind.MEETING_SCHEDULED, Kind.MEETING_UPDATED, Kind.MEETING_REMINDER):
        when = formats.date_format(timezone.localtime(parse_datetime(data["starts_at"])), "DATETIME_FORMAT")
        values = {**data, "when": when, "place": data["location"] or _("place not given")}
        mandatory = [_("Your presence at this session is mandatory.")] if data["mandatory"] else []
        if notification.kind == Kind.MEETING_SCHEDULED:
            return _("Session: %(meeting)s, %(when)s") % values, [
                _("You are invited to “%(meeting)s” on %(when)s (%(place)s).") % values, *mandatory
            ]
        if notification.kind == Kind.MEETING_REMINDER:
            return _("Reminder: %(meeting)s, %(when)s") % values, [
                _("Reminder: “%(meeting)s” takes place on %(when)s (%(place)s).") % values, *mandatory
            ]
        if data.get("cancelled"):
            lines = [_("The session “%(meeting)s” of %(when)s is cancelled.") % values]
            if data.get("reason"):
                lines.append(_("Reason: %(reason)s") % data)
            return _("Cancelled: %(meeting)s") % values, lines
        return _("Changed: %(meeting)s") % values, [
            _("The session “%(meeting)s” changed: it now takes place on %(when)s (%(place)s).") % values
        ]
    if notification.kind == Kind.ACTION_ASSIGNED:
        actor = notification.actor
        values = {**data, "actor": f"{actor.first_name} {actor.last_name}" if actor else _("Someone")}
        lines = [_("%(actor)s gave you an action after the session “%(meeting)s”: “%(excerpt)s”.") % values]
        if data.get("due_date"):
            due = formats.date_format(parse_date(data["due_date"]), "DATE_FORMAT")
            lines.append(_("To do by %(date)s.") % {"date": due})
        return _("Action for you: %(meeting)s") % values, lines
    if notification.kind == Kind.LOAN_REQUESTED:
        actor = notification.actor
        values = {**data, "actor": f"{actor.first_name} {actor.last_name}" if actor else _("Someone"),
                  "date": formats.date_format(parse_date(data["due_date"]), "DATE_FORMAT")}
        return _("Loan to decide: %(equipment)s") % values, [
            _("%(actor)s asks to borrow “%(equipment)s” until %(date)s: “%(excerpt)s”.") % values
        ]
    if notification.kind == Kind.LOAN_OVERDUE:
        values = {**data, "date": formats.date_format(parse_date(data["due_date"]), "DATE_FORMAT")}
        return _("Loan overdue: %(equipment)s") % values, [
            _("“%(equipment)s” was to be back on %(date)s: bring it back to the workshop.") % values
        ]
    if notification.kind == Kind.RESERVATION_CANCELLED:
        when = formats.date_format(timezone.localtime(parse_datetime(data["reserved_from"])), "DATETIME_FORMAT")
        values = {**data, "when": when}
        lines = [_("Your reservation of “%(equipment)s” on %(when)s is cancelled.") % values]
        if data.get("unavailable"):
            lines.append(_("The equipment is in maintenance or out of service."))
        elif data.get("excerpt"):
            lines.append(_("Reason: %(reason)s") % {"reason": data["excerpt"]})
        return _("Reservation cancelled: %(equipment)s") % values, lines
    if notification.kind in (Kind.RANKING_PUBLISHED, Kind.RANKING_TO_PUBLISH):
        month = formats.date_format(parse_date(f"{data['month']}-01"), "YEAR_MONTH_FORMAT")
        if notification.kind == Kind.RANKING_PUBLISHED:
            return _("Ranking of %(month)s published") % {"month": month}, [
                _("The monthly ranking of %(month)s is published: your score and your category are in the ERP.")
                % {"month": month},
                _("The ranking supports feedback and development; it never triggers a sanction by itself."),
            ]
        return _("Ranking to publish: %(month)s") % {"month": month}, [
            _("%(month)s is over: check the scores and the department heads' marks, then publish the ranking "
              "(within 7 days).") % {"month": month}
        ]
    if notification.kind in (Kind.WARNING_REPORTED, Kind.WARNING_ISSUED, Kind.EXCLUSION_PENDING):
        from apps.discipline.models import ExclusionCause, Ground

        actor = notification.actor
        values = {**data, "actor": f"{actor.first_name} {actor.last_name}" if actor else _("Someone"),
                  "level": data.get("number", "")}
        if notification.kind == Kind.WARNING_REPORTED:
            values["ground"] = Ground(data["ground"]).label
            return _("Breach reported: %(member)s") % values, [
                _("%(actor)s reported a breach by %(member)s (%(ground)s). As their project manager or the Bureau, "
                  "you decide what follows: a warning, or nothing with a reason.") % values
            ]
        if notification.kind == Kind.WARNING_ISSUED:
            return _("Warning no. %(level)s of the season") % values, [
                _("You received warning no. %(level)s of the season (charter, art. 27). In the ERP: the rule "
                  "concerned and what is expected to correct it; you may give your version.") % values
            ]
        values["cause"] = ExclusionCause(data["cause"]).label
        return _("Exclusion to confirm: %(member)s") % values, [
            _("An exclusion of %(member)s awaits the Bureau's confirmation (%(cause)s).") % values
        ]
    if notification.kind == Kind.VOLUNTEERING_REMINDER:
        month = formats.date_format(parse_date(f"{data['month']}-01"), "YEAR_MONTH_FORMAT")
        return _("Volunteering of %(month)s") % {"month": month}, [
            _("No volunteering is validated for you yet in %(month)s: the charter (art. 21) asks each member for a "
              "day or a period of volunteering every month. Join an activity, or organise one in the ERP.")
            % {"month": month}
        ]
    if notification.kind == Kind.PURCHASE_TO_ORDER:
        return _("To order: %(part)s") % data, [
            _("The request of %(requester)s for %(quantity)s × “%(part)s” is approved: it is to be ordered.") % data
        ]
    return None


def _build_meta_rows(notification: Notification, language: str) -> list[tuple[str, str]]:
    """Structured metadata table rows rendered in HTML/text templates for BOM & deliverable alerts."""
    data = notification.data or {}
    rows: list[tuple[str, str]] = []
    if notification.kind in (Kind.BOM_SUBMITTED, Kind.BOM_APPROVED, Kind.BOM_CHANGES_REQUESTED):
        if data.get("bom"):
            rows.append((_tr(language, en="Bill of Materials", fr="Nomenclature (BOM)", ar="قائمة المواد"), data["bom"]))
        if data.get("revision"):
            rows.append((_tr(language, en="Revision", fr="Révision", ar="الإصدار"), str(data["revision"])))
        if data.get("project"):
            rows.append((_tr(language, en="Project", fr="Projet", ar="المشروع"), data["project"]))
        if data.get("status"):
            rows.append((_tr(language, en="Status", fr="Statut", ar="الحالة"), _status_label(data["status"], language)))
        if notification.actor:
            rows.append(
                (_tr(language, en="Triggered by", fr="Déclenché par", ar="بواسطة"), _display_name(notification.actor))
            )
    elif notification.kind == Kind.WORK_EVENT:
        if data.get("work_order") and data["work_order"] != data.get("title"):  # a small job has the same title
            rows.append((_tr(language, en="Work order", fr="Ordre de travail", ar="أمر العمل"), data["work_order"]))
        if data.get("project"):
            rows.append((_tr(language, en="Project", fr="Projet", ar="المشروع"), data["project"]))
        elif data.get("department"):
            rows.append((_tr(language, en="Department", fr="Département", ar="القسم"), data["department"]))
        if data.get("due_date"):
            due = formats.date_format(parse_date(data["due_date"]), "DATE_FORMAT")
            rows.append((_tr(language, en="Deadline", fr="Échéance", ar="الموعد النهائي"), due))
    elif notification.kind in (Kind.DELIVERABLE_REMINDER, Kind.DELIVERABLE_LATE):
        if data.get("title"):
            rows.append((_tr(language, en="Deliverable", fr="Livrable", ar="المخرج"), data["title"]))
        if data.get("work_order"):
            rows.append((_tr(language, en="Work order", fr="Ordre de travail", ar="أمر العمل"), data["work_order"]))
        if data.get("project"):
            rows.append((_tr(language, en="Project", fr="Projet", ar="المشروع"), data["project"]))
        if data.get("due_date"):
            due = parse_date(str(data["due_date"]))
            due_str = formats.date_format(due, "DATE_FORMAT") if due else str(data["due_date"])
            rows.append((_tr(language, en="Deadline", fr="Échéance", ar="الموعد النهائي"), due_str))
        if data.get("status"):
            rows.append((_tr(language, en="Status", fr="Statut", ar="الحالة"), _status_label(data["status"], language)))
        triggered_by = _tr(
            language,
            en="ERP System (Automatic alert)" if notification.kind == Kind.DELIVERABLE_LATE else "ERP System (Automatic reminder)",
            fr="Système ERP (Alerte automatique)" if notification.kind == Kind.DELIVERABLE_LATE else "Système ERP (Rappel automatique)",
            ar="نظام ERP (تنبيه تلقائي)" if notification.kind == Kind.DELIVERABLE_LATE else "نظام ERP (تذكير تلقائي)",
        )
        rows.append((_tr(language, en="Triggered by", fr="Déclenché par", ar="بواسطة"), triggered_by))
    return rows


def _guarded_allow_phrases(notification: Notification) -> list[str]:
    """Legitimate user-provided entity titles/names that may naturally contain words like 'Formula Student'."""
    data = notification.data or {}
    phrases = ["Formula Student"]
    for key in ("project", "department", "title", "work_order", "bom", "reason", "excerpt", "extra_note"):
        val = data.get(key)
        if isinstance(val, str) and val.strip():
            phrases.append(val)
    if notification.actor:
        phrases.append(_display_name(notification.actor))
    if notification.member:
        phrases.append(_display_name(notification.member))
    # As the HTML writes them ("points d&#x27;ancrage"): else a title with an apostrophe would stop its e-mail.
    return [*phrases, *(escape(phrase) for phrase in phrases)]


def _record_log(
    *,
    event_type: str,
    recipient: Member | None,
    recipient_email: str,
    cc_emails: list[str],
    object_type: str,
    object_id: int | None,
    dedupe_key: str,
    subject: str,
    status: str,
    error: str = "",
) -> None:
    try:
        NotificationLog.objects.create(
            event_type=event_type[:50],
            recipient=recipient,
            recipient_email=recipient_email,
            cc_emails=cc_emails,
            object_type=(object_type or "")[:50],
            object_id=object_id,
            dedupe_key=(dedupe_key or "")[:120],
            subject=(subject or "")[:255],
            status=status,
            error=(error or "")[:2000],
        )
    except Exception:
        logger.exception("Failed persisting NotificationLog record for event=%s", event_type)


@task
def send_notification_email(notification_id, cc_emails=None, dedupe_key="", event_type=""):
    notification = Notification.objects.select_related("member", "actor").filter(pk=notification_id).first()
    if notification is None or not notification.member.is_active or not notification.member.email:
        return
    if not wants_email(notification.member, notification.kind):
        return
    language = notification.member.language or settings.LANGUAGE_CODE
    is_rtl = _lang_key(language) == "ar"
    action_url = page_url(notification, language)
    data = notification.data or {}

    with translation.override(language):
        composed = compose(notification)
        if composed is None:
            return
        subject, lines = composed
        meta_rows = _build_meta_rows(notification, language)
        reason = (data.get("reason") or "").strip() if notification.kind == Kind.BOM_CHANGES_REQUESTED else ""
        reason_label = _tr(language, en="Reason:", fr="Motif :", ar="السبب:")
        event = data.get("event") if notification.kind == Kind.WORK_EVENT else None
        if event:
            reason = data.get("excerpt") or ""
            reason_label = work_emails.reason_label(event, _lang_key(language))
        extra_note = (data.get("extra_note") or "").strip()
        tpl_ctx = {
            "language": _lang_key(language),
            "is_rtl": is_rtl,
            "subject": subject,
            "heading": subject,
            "is_warning": notification.kind in WARNING_KINDS or event in work_emails.WARNING_EVENTS,
            "greeting": _("Hello %(name)s,") % {"name": _display_name(notification.member)},
            "lines": lines,
            "reason": reason,
            "reason_label": reason_label,
            "extra_note": extra_note,
            "meta_rows": meta_rows,
            "action_url": action_url,
            "cta_label": _tr(language, en="Open in the ERP", fr="Voir sur l'ERP", ar="فتح في النظام"),
            "direct_link_label": _tr(language, en="Direct link:", fr="Lien direct :", ar="الرابط المباشر:"),
            "open_erp_line": _("Open it in the ERP: %(url)s") % {"url": action_url},
            "footer_text": _("You receive this e-mail because this work concerns you in the ENP Racing Team ERP."),
        }
        text_body = render_to_string("emails/task_notification.txt", tpl_ctx)
        html_body = render_to_string("emails/task_notification.html", tpl_ctx)

    to_email = notification.member.email.strip()
    effective_cc = [
        email
        for email in dict.fromkeys(e.strip() for e in (cc_emails or []) if e and e.strip())
        if email.lower() != to_email.lower()
    ]
    log_event = event_type or work_emails.LOG_TYPES.get(event, notification.kind)
    effective_dedupe = dedupe_key or str(data.get("dedupe_key") or "")

    if notification.kind in RANKING_GUARDED_KINDS:
        allow = _guarded_allow_phrases(notification)
        assert_no_ranking_terms(subject, allow_phrases=allow, context=f"{log_event} subject")
        assert_no_ranking_terms(text_body, allow_phrases=allow, context=f"{log_event} text body")
        assert_no_ranking_terms(html_body, allow_phrases=allow, context=f"{log_event} HTML body")

    try:
        message = EmailMultiAlternatives(
            subject=subject[:255],
            body=text_body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[to_email],
            cc=effective_cc,
        )
        message.attach_alternative(html_body, "text/html")
        message.send(fail_silently=False)
        _record_log(
            event_type=log_event,
            recipient=notification.member,
            recipient_email=to_email,
            cc_emails=effective_cc,
            object_type=notification.related_entity_type,
            object_id=notification.related_entity_id,
            dedupe_key=effective_dedupe,
            subject=subject,
            status=NotificationLogStatus.SENT,
        )
    except Exception as exc:
        logger.exception(
            "Failed sending notification email kind=%s recipient=%s target=%s:%s",
            notification.kind,
            to_email,
            notification.related_entity_type,
            notification.related_entity_id,
        )
        _record_log(
            event_type=log_event,
            recipient=notification.member,
            recipient_email=to_email,
            cc_emails=effective_cc,
            object_type=notification.related_entity_type,
            object_id=notification.related_entity_id,
            dedupe_key=effective_dedupe,
            subject=subject,
            status=NotificationLogStatus.FAILED,
            error=str(exc),
        )


@task
def send_welcome_email(member_id, added_by_id=None):
    """A member just added from the web app (decision D-024) learns how to sign in: their address, then a
    code e-mailed to it; no password. In their language when they have one, else the site's."""
    member = Member.objects.filter(pk=member_id).first()
    if member is None or not member.email:
        return
    added_by = Member.objects.filter(pk=added_by_id).first() if added_by_id else None
    membership = member.memberships.select_related("org_unit", "role").filter(end_date__isnull=True).first()
    language = member.language or settings.LANGUAGE_CODE
    with translation.override(language):
        lines = [_("Hello %(name)s,") % {"name": member.first_name}, ""]
        if membership is not None:
            values = {"role": membership.role.name, "unit": membership.org_unit.name}
            if added_by is not None:
                values["by"] = f"{added_by.first_name} {added_by.last_name}"
                lines.append(_("%(by)s added you to the ENP Racing Team ERP: %(role)s, %(unit)s.") % values)
            else:
                lines.append(_("You were added to the ENP Racing Team ERP: %(role)s, %(unit)s.") % values)
        lines += [
            "",
            _("To sign in, open %(url)s and type this e-mail address: a code is sent to it, no password is "
              "needed.") % {"url": f"{settings.FRONTEND_URL}/{language}/login"},
            "",
            _("You receive this e-mail because you are a member of the ENP Racing Team."),
        ]
        subject = _("Welcome to the ENP Racing Team ERP")
    to_email = member.email.strip()
    try:
        send_mail(
            subject=subject,
            message="\n".join(lines),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[to_email],
        )
        _record_log(
            event_type=NotificationEventType.WELCOME,
            recipient=member,
            recipient_email=to_email,
            cc_emails=[],
            object_type="member",
            object_id=member.pk,
            dedupe_key="",
            subject=subject,
            status=NotificationLogStatus.SENT,
        )
    except Exception as exc:
        logger.exception("Failed sending welcome email recipient=%s", to_email)
        _record_log(
            event_type=NotificationEventType.WELCOME,
            recipient=member,
            recipient_email=to_email,
            cc_emails=[],
            object_type="member",
            object_id=member.pk,
            dedupe_key="",
            subject=subject,
            status=NotificationLogStatus.FAILED,
            error=str(exc),
        )
