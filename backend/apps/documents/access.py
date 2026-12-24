"""
Who may do what with the documents and the lessons learned (decisions D-015, D-020 + Global RBAC Hardening):

- Whole-team public documents (no unit, no project): visible to every member; editable by System Admins & author.
- Unit documents: visible to members of that unit/descendants (and owning team for team-wide docs) + System Admins;
  editable by author & leaders of that unit (`operational_led_unit_ids`, including Team Board for own team).
- Project documents: visible to project participants & owning team/unit leaders + System Admins.
- SEC-C03 fix: Auto-synced `executive-bureau-member` NEVER grants `sees_all()` — only System Administrators see all
  restricted Board/Finance/cross-team documents!
- SEC-H08 fix: `can_upload_to(org_unit, project, subsystem)` enforced on create & partial_update so regular members
  can never upload or move documents into `board`, rival teams, or whole-team root!
"""

from django.db.models import Q

from apps.members.authorization import access_context_for
from apps.members.models import Membership, OrgUnit, OrgUnitType
from apps.projects.access import work_access_for


class DocumentAccess:
    def __init__(self, request):
        self.ctx = access_context_for(request)
        self.work = work_access_for(request)
        self.viewer = self.ctx.user
        self.is_admin = self.ctx.is_system_admin
        self._units = None

    def is_viewer(self, member_id):
        return self.ctx.is_authenticated and member_id == self.viewer.pk

    def sees_all(self) -> bool:
        """System Administrators and explicit Executive Bureau officers (never auto-synced bureau)."""
        return self.is_admin or self.ctx.is_explicit_bureau_officer

    @property
    def unit_ids(self) -> set[int]:
        """Units the viewer directly belongs to (excluding `executive-bureau-member`), their owning
        `TECHNICAL_TEAM` (if in a tech dept), and all operationally led units."""
        if self._units is None:
            units = set(self.ctx.direct_unit_ids) | set(self.ctx.operational_led_unit_ids)
            for uid in list(self.ctx.direct_unit_ids):
                team_id = self.ctx.owning_technical_team_id(uid)
                if team_id is not None:
                    units.add(team_id)
            self._units = units
        return self._units

    # --- Documents ---

    def can_upload_to(self, org_unit=None, project=None, subsystem=None) -> bool:
        """SEC-H08: Verify caller may upload or move a document into `(org_unit, project, subsystem)`.
        Whole-team public docs (`org_unit=None, project=None`) are allowed for active members;
        uploading into Club ROOT, Governing Bodies (`board`, `executive-bureau`), foreign OrgUnits,
        or foreign Projects/Subsystems is strictly denied."""
        if not self.ctx.is_authenticated:
            return False
        if self.is_admin:
            return True
        if org_unit is None and project is None and subsystem is None:
            return True
        if org_unit is not None:
            if org_unit.type in (OrgUnitType.ROOT, OrgUnitType.GOVERNING_BODY):
                return False
            if org_unit.pk not in self.unit_ids:
                return False
        if project is not None:
            if not (
                project.pk in self.work.project_ids
                or self.work.can_edit_project(project)
                or (project.org_unit_id is not None and project.org_unit_id in self.unit_ids)
            ):
                return False
        if subsystem is not None:
            if not (
                subsystem.pk in self.ctx.assigned_subsystem_ids
                or (subsystem.org_unit_id is not None and self.work.leads(subsystem.org_unit_id))
                or (subsystem.project_id in self.work.project_ids)
            ):
                return False
        return True

    def manages(self, document) -> bool:
        """Leaders of its unit, its project manager, or System Admins."""
        if self.is_admin:
            return True
        project = document.project
        if project is not None and self.work.manages(project):
            return True
        if document.org_unit_id is not None:
            return self.work.leads(document.org_unit_id)
        if project is None:
            return False
        return self.work.leads(project.org_unit_id)

    def can_edit(self, document) -> bool:
        return self.is_viewer(document.uploaded_by_id) or self.manages(document)

    def can_delete(self, document) -> bool:
        return self.is_admin or self.is_viewer(document.uploaded_by_id)

    def visible(self, documents):
        """The documents the viewer sees, in lists and to download."""
        if self.sees_all():
            return documents
        return documents.filter(
            Q(org_unit__isnull=True, project__isnull=True)
            | Q(uploaded_by=self.viewer)
            | Q(org_unit_id__in=self.unit_ids)
            | Q(project_id__in=self.work.project_ids)
            | Q(project__org_unit_id__in=self.work.led_unit_ids)
        )

    # --- Lessons learned ---

    def can_create_lesson_for(self, org_unit=None, project=None) -> bool:
        """Lessons learned are club-wide knowledge base entries; block only Club ROOT / Governing Bodies
        and unrelated private projects."""
        if self.is_admin:
            return True
        if org_unit is not None and org_unit.type in (OrgUnitType.ROOT, OrgUnitType.GOVERNING_BODY):
            return False
        if project is not None and not (
            project.pk in self.work.project_ids
            or self.work.can_edit_project(project)
            or (project.org_unit_id is not None and project.org_unit_id in self.unit_ids)
        ):
            return False
        return True

    def can_edit_lesson(self, lesson) -> bool:
        return (
            self.is_admin
            or self.is_viewer(lesson.author_id)
            or (lesson.org_unit_id is not None and self.work.leads(lesson.org_unit_id))
        )

    def can_delete_lesson(self, lesson) -> bool:
        return self.is_admin or self.is_viewer(lesson.author_id)


def document_access_for(request):
    access = getattr(request, "_document_access", None)
    if access is None:
        access = DocumentAccess(request)
        request._document_access = access
    return access
