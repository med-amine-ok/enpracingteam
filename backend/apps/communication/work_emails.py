"""The e-mails of the work module's events (apps/task_management/services/notify.py, EMAILED_EVENTS): the subject and
the sentence of each, in the reader's language. Never anything about points, budgets or quality."""

from .models import NotificationEventType as Log

# event: language: (subject, sentence)
SENTENCES = {
    "wo_assigned": {
        "en": ("Work order to coordinate: %(title)s", "%(actor)s made you the coordinator of the work order “%(title)s”."),
        "fr": ("Ordre de travail à coordonner : %(title)s",
               "%(actor)s vous confie la coordination de l’ordre de travail « %(title)s »."),
        "ar": ("أمر عمل للتنسيق: %(title)s", "كلّفك %(actor)s بتنسيق أمر العمل «%(title)s»."),
    },
    "deliverable_assigned": {
        "en": ("Assigned to you: %(title)s", "%(actor)s assigned you to the deliverable “%(title)s”."),
        "fr": ("Livrable qui vous est affecté : %(title)s", "%(actor)s vous affecte au livrable « %(title)s »."),
        "ar": ("مُخرَج أُسند إليك: %(title)s", "كلّفك %(actor)s بالمُخرَج «%(title)s»."),
    },
    "wo_proposed": {
        "en": ("Proposal to decide: %(title)s", "%(actor)s proposes the work order “%(title)s”: it awaits your decision."),
        "fr": ("Proposition à décider : %(title)s",
               "%(actor)s propose l’ordre de travail « %(title)s » : la décision vous revient."),
        "ar": ("مقترح بانتظار قرارك: %(title)s", "يقترح %(actor)s أمر العمل «%(title)s»: بانتظار قرارك."),
    },
    "deliverable_proposed": {
        "en": ("Proposal to decide: %(title)s", "%(actor)s proposes the deliverable “%(title)s”: it awaits your decision."),
        "fr": ("Proposition à décider : %(title)s",
               "%(actor)s propose le livrable « %(title)s » : la décision vous revient."),
        "ar": ("مقترح بانتظار قرارك: %(title)s", "يقترح %(actor)s المُخرَج «%(title)s»: بانتظار قرارك."),
    },
    "wo_proposal_rejected": {
        "en": ("Proposal not approved: %(title)s", "Your work order proposal “%(title)s” was not approved."),
        "fr": ("Proposition non retenue : %(title)s",
               "Votre proposition d’ordre de travail « %(title)s » n’est pas retenue."),
        "ar": ("لم تتم الموافقة على المقترح: %(title)s", "لم تتم الموافقة على مقترح أمر العمل «%(title)s»."),
    },
    "deliverable_proposal_rejected": {
        "en": ("Proposal not approved: %(title)s", "Your deliverable proposal “%(title)s” was not approved."),
        "fr": ("Proposition non retenue : %(title)s", "Votre proposition de livrable « %(title)s » n’est pas retenue."),
        "ar": ("لم تتم الموافقة على المقترح: %(title)s", "لم تتم الموافقة على مقترح المُخرَج «%(title)s»."),
    },
    "deliverable_submitted": {
        "en": ("To review: %(title)s", "%(actor)s submitted the deliverable “%(title)s”: it awaits your review."),
        "fr": ("À valider : %(title)s", "%(actor)s a soumis le livrable « %(title)s » : il attend votre validation."),
        "ar": ("للمراجعة: %(title)s", "قدّم %(actor)s المُخرَج «%(title)s»: بانتظار مراجعتك."),
    },
    "deliverable_revision_requested": {
        "en": ("To revise: %(title)s", "%(actor)s requested a revision of the deliverable “%(title)s”."),
        "fr": ("À reprendre : %(title)s", "%(actor)s demande une révision du livrable « %(title)s »."),
        "ar": ("مطلوب تعديل: %(title)s", "طلب %(actor)s مراجعة المُخرَج «%(title)s»."),
    },
    "blocker_reported": {
        "en": ("Blocker on: %(title)s", "%(actor)s reported a blocker on “%(title)s”."),
        "fr": ("Blocage sur : %(title)s", "%(actor)s signale un blocage sur « %(title)s »."),
        "ar": ("عائق في: %(title)s", "أبلغ %(actor)s عن عائق في «%(title)s»."),
    },
    "blocker_assigned": {
        "en": ("Blocker to resolve: %(title)s", "%(actor)s asks you to resolve a blocker on “%(title)s”."),
        "fr": ("Blocage à résoudre : %(title)s", "%(actor)s vous confie la résolution d’un blocage sur « %(title)s »."),
        "ar": ("عائق للحل: %(title)s", "يطلب منك %(actor)s حلّ عائق في «%(title)s»."),
    },
}

# What the text somebody wrote is about, in the box under the sentence.
REASON = {"en": "Reason:", "fr": "Motif :", "ar": "السبب:"}
TO_FIX = {"en": "To fix:", "fr": "À corriger :", "ar": "المطلوب تصحيحه:"}
PROBLEM = {"en": "The blocker:", "fr": "Le blocage :", "ar": "العائق:"}
REASON_LABELS = {
    "deliverable_revision_requested": TO_FIX, "blocker_reported": PROBLEM, "blocker_assigned": PROBLEM,
}

# Shown in red, like the warnings.
WARNING_EVENTS = frozenset({"deliverable_revision_requested", "blocker_reported"})

# How the e-mail log names them (NotificationLog); the others are a plain "work event".
LOG_TYPES = {
    "wo_assigned": Log.WORK_ORDER_ASSIGNED, "deliverable_assigned": Log.DELIVERABLE_ASSIGNED,
    "wo_proposed": Log.WORK_ORDER_PROPOSED, "deliverable_proposed": Log.DELIVERABLE_PROPOSED,
    "wo_proposal_rejected": Log.PROPOSAL_REJECTED, "deliverable_proposal_rejected": Log.PROPOSAL_REJECTED,
    "deliverable_submitted": Log.DELIVERABLE_SUBMITTED,
}


def compose_event(data, actor, language):
    """The subject and lines of an event's e-mail (None: it is not e-mailed)."""
    sentences = SENTENCES.get(data.get("event"))
    if sentences is None:
        return None
    values = {"title": data.get("title", ""), "actor": actor}
    subject, line = sentences[language]
    return subject % values, [line % values]


def reason_label(event, language):
    return REASON_LABELS.get(event, REASON)[language]
