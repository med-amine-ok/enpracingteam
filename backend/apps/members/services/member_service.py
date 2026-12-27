from __future__ import annotations

import logging

from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.db.models.functions import Lower
from django.utils.translation import gettext as _
from rest_framework.exceptions import ValidationError

from apps.members.models import Member

logger = logging.getLogger("members.auth")


class MemberService:
    """
    Domain service for passwordless OTP member creation/invitations and batch email checks.
    Welcome emails are ALWAYS dispatched via `transaction.on_commit()` using the localized
    communication task queue so rolled-back transactions never leak phantom emails.
    """

    @classmethod
    def invite(
        cls,
        actor,
        data: dict,
        *,
        send_invite_email: bool = False,
        project_name: str | None = None,
    ) -> Member:
        """
        Create a passwordless OTP-ready Member account with case-insensitive duplicate
        email protection and optional `transaction.on_commit()` welcome email dispatch.
        """
        payload = dict(data)
        payload.pop("send_invite_email", None)

        raw_email = (payload.get("email") or "").strip().lower()
        first_name = (payload.get("first_name") or "").strip()
        last_name = (payload.get("last_name") or "").strip()

        errors: dict[str, str] = {}
        if not raw_email:
            errors["email"] = _("Email is required.")
        elif Member.objects.filter(email__iexact=raw_email).exists():
            errors["email"] = _("A member with this e-mail already exists.")
        if not first_name:
            errors["first_name"] = _("First name is required.")
        if not last_name:
            errors["last_name"] = _("Last name is required.")

        if errors:
            raise ValidationError(errors)

        payload["email"] = raw_email
        payload["first_name"] = first_name
        payload["last_name"] = last_name

        # Keep skill and skills synchronized when either is supplied.
        if payload.get("skills") and not payload.get("skill"):
            payload["skill"] = ", ".join(str(s).strip() for s in payload["skills"] if str(s).strip())[:255]
        elif payload.get("skill") and not payload.get("skills"):
            payload["skills"] = [s.strip() for s in str(payload["skill"]).split(",") if s.strip()]

        try:
            with transaction.atomic():
                member = Member.objects.create_user(password=None, **payload)
                if send_invite_email:
                    from apps.communication.emails import send_welcome_email

                    member_pk = member.pk
                    actor_pk = getattr(actor, "pk", None)
                    transaction.on_commit(lambda: send_welcome_email.enqueue(member_pk, actor_pk))
        except IntegrityError as exc:
            raise ValidationError({"email": _("A member with this email or unique identifier already exists.")}) from exc

        return member

    @staticmethod
    def check_emails(emails: list[str]) -> dict[str, list[dict] | list[str]]:
        """
        Batch-check candidate emails against existing Members (case-insensitive) and syntax validity.
        Returns `{existing: [{email, member_id, first_name, last_name, status, is_active}], available: [...], invalid: [...]}`.
        """
        valid_candidates = []
        invalid = []
        seen = set()
        for raw in emails:
            clean = (raw or "").strip().lower()
            if not clean or clean in seen:
                continue
            seen.add(clean)
            try:
                validate_email(clean)
            except DjangoValidationError:
                invalid.append(clean)
            else:
                valid_candidates.append(clean)

        if not valid_candidates:
            return {"existing": [], "available": [], "invalid": invalid}

        matches = (
            Member.objects.annotate(email_lower=Lower("email"))
            .filter(email_lower__in=valid_candidates)
            .values("id", "email", "email_lower", "first_name", "last_name", "status", "is_active")
        )
        matched_by_lower = {row["email_lower"]: row for row in matches}

        existing = []
        available = []
        for email in valid_candidates:
            hit = matched_by_lower.get(email)
            if hit is not None:
                existing.append(
                    {
                        "email": email,
                        "member_id": hit["id"],
                        "first_name": hit["first_name"],
                        "last_name": hit["last_name"],
                        "status": hit["status"],
                        "is_active": hit["is_active"],
                    }
                )
            else:
                available.append(email)

        return {"existing": existing, "available": available, "invalid": invalid}
