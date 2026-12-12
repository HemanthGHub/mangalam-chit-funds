"""Unit tests for Module 2 - Registration and validation.
Run from the project folder:  python -m unittest discover -s tests -v
Uses a temporary database, so your real data is never touched."""
import os
import tempfile
import unittest

from modules import database

_tmp = tempfile.mkdtemp()
database.DATABASE = os.path.join(_tmp, "test.db")
database.init_db()

from modules.registration import validate  # noqa: E402  (after the test DB is set up)


def good_form(**changes):
    form = {
        "full_name": "Test Member", "father_name": "Test Father", "dob": "1995-05-20",
        "gender": "Male", "marital_status": "Single", "phone": "9876543210",
        "email": "test.member@example.com", "address": "12, Gandhi Road, Main Area",
        "city": "Bengaluru", "state": "Karnataka", "pincode": "560001", "pan": "ABCDE1234F",
        "aadhaar_last4": "1234", "occupation": "Salaried", "employer": "Test Employer",
        "monthly_income": "40000", "purpose": "Savings", "nominee_name": "Test Nominee",
        "nominee_relation": "Mother", "nominee_phone": "9876500001",
        "guarantor_name": "Test Guarantor", "guarantor_phone": "9876500002",
        "guarantor_address": "20, Temple Street, Main Area", "bank_name": "State Bank of India",
        "account_number": "300000000001", "ifsc": "SBIN0001234", "group_id": "1", "consent": "on",
    }
    form.update(changes)
    return form


class ValidateTests(unittest.TestCase):
    def setUp(self):
        self.db = database.DB()

    def tearDown(self):
        self.db.close()

    def errors(self, **changes):
        return validate(good_form(**changes), self.db)[1]

    def test_valid_form_has_no_errors(self):
        self.assertEqual(self.errors(), {})

    def test_pan_is_uppercased_and_checked(self):
        values, errors, _ = validate(good_form(pan="abcde1234f"), self.db)
        self.assertEqual(values["pan"], "ABCDE1234F")
        self.assertEqual(errors, {})
        self.assertIn("pan", self.errors(pan="12345ABCDE"))

    def test_phone_must_be_indian_mobile(self):
        self.assertIn("phone", self.errors(phone="1234567890"))
        self.assertIn("phone", self.errors(phone="98765"))

    def test_nominee_and_guarantor_phone_must_differ_from_own(self):
        self.assertIn("nominee_phone", self.errors(nominee_phone="9876543210"))
        self.assertIn("guarantor_phone", self.errors(
            guarantor_phone="9876543210"))

    def test_guarantor_cannot_be_the_applicant(self):
        self.assertIn("guarantor_name", self.errors(
            guarantor_name="Test Member"))

    def test_age_limits(self):
        self.assertIn("dob", self.errors(dob="2015-01-01"))
        self.assertIn("dob", self.errors(dob="1940-01-01"))
        self.assertIn("dob", self.errors(dob="not-a-date"))

    def test_name_rejects_digits_and_symbols(self):
        self.assertIn("full_name", self.errors(full_name="R2D2"))
        self.assertIn("full_name", self.errors(full_name="<script>"))

    def test_pincode_ifsc_and_account_formats(self):
        self.assertIn("pincode", self.errors(pincode="012345"))
        self.assertIn("ifsc", self.errors(ifsc="SBIN1234567"))
        self.assertIn("account_number", self.errors(account_number="12AB"))

    def test_consent_is_required(self):
        form = good_form()
        del form["consent"]
        self.assertIn("consent", validate(form, self.db)[1])

    def test_monthly_contribution_must_fit_income(self):
        # Group 1 costs 5,000 a month; income of 8,000 makes that more than 50%.
        self.assertIn("group_id", self.errors(monthly_income="8000"))

    def test_unknown_group_is_rejected(self):
        self.assertIn("group_id", self.errors(group_id="999"))

    def test_dropdown_values_must_be_from_the_list(self):
        self.assertIn("state", self.errors(state="Atlantis"))
        self.assertIn("purpose", self.errors(purpose="Gambling"))

    def test_sql_injection_text_is_rejected_by_validation(self):
        self.assertIn("full_name", self.errors(
            full_name="x'; DROP TABLE members;--"))


if __name__ == "__main__":
    unittest.main()
