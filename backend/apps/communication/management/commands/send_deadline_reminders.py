from django.core.management.base import BaseCommand

from apps.communication.notify import (
    loan_reminders, meeting_reminders, ranking_reminders, sponsor_reminders, volunteering_reminders,
)


class Command(BaseCommand):
    help = (
        "Reminds the invitees of the mandatory sessions of today and tomorrow, and the borrowers of the loans "
        "past their return date, once per session and per loan; in the first week of a month, the Team Manager "
        "once, while the month before is not published; from the 20th, the members without a validated "
        "volunteering in the month; whoever is in charge of a sponsor to contact again, or whose agreement ends "
        "soon. The deliverables have their own command (send_deliverable_alerts). Run it "
        "once a day."
    )

    def handle(self, *args, **options):
        reminded = meeting_reminders()
        loans = loan_reminders()
        rankings = ranking_reminders()
        volunteering = volunteering_reminders()
        sponsors = sponsor_reminders()
        self.stdout.write(
            f"Session reminders: {reminded}. Loan reminders: {loans}. "
            f"Ranking reminders: {rankings}. Volunteering reminders: {volunteering}. "
            f"Sponsor reminders: {sponsors}."
        )
