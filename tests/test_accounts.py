import unittest

from dashboard.accounts import account_label
from generator.events import DEMO_ACCOUNT, LINKED_ACCOUNT


class AccountLabelTests(unittest.TestCase):
    def test_featured_accounts_have_presenter_names(self):
        self.assertEqual(account_label(DEMO_ACCOUNT), "afg-alice")
        self.assertEqual(account_label(LINKED_ACCOUNT), "afg-james")

    def test_numbered_accounts_keep_five_digit_format(self):
        self.assertEqual(account_label("AFG-000042"), "afg-00042")
        self.assertEqual(account_label("AFG-009999"), "afg-09999")
