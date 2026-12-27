# Contract migration: removes obsolete `category` and `project_kind` columns/indexes
# after `0008` has backfilled `project_type` and `hierarchy_role`, updates `parent_project`
# verbose name, and adds the DB-level consistency constraint ensuring Parts always reference
# a parent Program while Programs and Standalone projects never have a parent.

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("projects", "0008_project_type_and_hierarchy_backfill"),
    ]

    operations = [
        migrations.RemoveIndex(
            model_name="project",
            name="idx_project_category",
        ),
        migrations.RemoveIndex(
            model_name="project",
            name="idx_project_kind",
        ),
        migrations.RemoveField(
            model_name="project",
            name="category",
        ),
        migrations.RemoveField(
            model_name="project",
            name="project_kind",
        ),
        migrations.AlterField(
            model_name="project",
            name="parent_project",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="sub_projects",
                to="projects.project",
                verbose_name="parent program",
            ),
        ),
        migrations.AddConstraint(
            model_name="project",
            constraint=models.CheckConstraint(
                condition=(
                    (models.Q(hierarchy_role="part") & models.Q(parent_project__isnull=False))
                    | (~models.Q(hierarchy_role="part") & models.Q(parent_project__isnull=True))
                ),
                name="ck_project_hierarchy_parent_consistency",
            ),
        ),
    ]
