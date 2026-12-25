import logging
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from django.conf import settings
from django.test.runner import DiscoverRunner


class QuietTestRunner(DiscoverRunner):
    """Django's test runner, without the routine logs.

    Many tests trigger INFO logs (OTP sent, Executive Bureau sync) and expected WARNING
    logs (rate limits, 4xx responses) on purpose; printed, they hide the test results.
    Errors are still shown. Only affects 'manage.py test', not the running server.

    The tests read a made-up budget workbook, written here, never the team's real one: they
    give the same result on every PC and in a fresh clone.
    """

    def setup_test_environment(self, **kwargs):
        super().setup_test_environment(**kwargs)
        logging.disable(logging.WARNING)

        from apps.finance.sample_budget_workbook import write_sample_budget_workbook

        self._budget_folder = TemporaryDirectory(prefix="erp-tests-")
        path = write_sample_budget_workbook(Path(self._budget_folder.name) / "sample_budget.xlsx")
        self._budget_settings = (settings.BUDGET_XLSX_PATH, os.environ.get("BUDGET_XLSX_PATH"))
        settings.BUDGET_XLSX_PATH = str(path)
        # Also for the worker processes of --parallel that load the settings again (Windows, macOS).
        os.environ["BUDGET_XLSX_PATH"] = str(path)

    def teardown_test_environment(self, **kwargs):
        settings.BUDGET_XLSX_PATH, previous = self._budget_settings
        if previous is None:
            os.environ.pop("BUDGET_XLSX_PATH", None)
        else:
            os.environ["BUDGET_XLSX_PATH"] = previous
        self._budget_folder.cleanup()
        logging.disable(logging.NOTSET)
        super().teardown_test_environment(**kwargs)
