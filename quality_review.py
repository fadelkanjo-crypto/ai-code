"""Fixed independent local reviewer for compiled AI Code service candidates."""
from html import escape
import io
import unittest
from test_fullstack import GeneratedServiceTests

# Fixed tests; proposals cannot supply source code, paths to tests, or test flags.
CHECKS = (
    "test_requested_field_in_response",
    "test_no_js_and_csp",
    "test_submit_approve_and_owner_observes",
    "test_other_tenant_and_same_tenant_peer_cannot_read",
    "test_other_tenant_review_denied",
    "test_applicant_cannot_approve",
    "test_reviewer_cannot_submit",
    "test_retry_no_duplicate_and_conflict_rejected",
    "test_input_renders_literal",
    "test_missing_identity_or_form_protection",
    "test_one_time_and_logout",
    "test_session_scope_not_a_form_field",
)

def review(compiled, expected_field):
    def make_module():
        env = {"__name__": "private_reviewed_service"}
        # Only fixed local compiler output reaches here (labels inserted via repr).
        exec(compile(compiled, "private_reviewed_service.py", "exec"), env)
        return env

    class PolicyChecks(GeneratedServiceTests):
        def setUp(self):
            self._setup_module(make_module())

        def test_requested_field_in_response(self):
            page = self.get(self.login("citizen-a"))
            self.assertIn(f'<label for="title">{escape(expected_field)}</label>', page)

    suite = unittest.TestSuite(PolicyChecks(name) for name in CHECKS)
    with io.StringIO() as sink:
        result = unittest.TextTestRunner(stream=sink).run(suite)
    return result.testsRun == len(CHECKS) and result.wasSuccessful()
