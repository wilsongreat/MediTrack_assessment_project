# AI acknowledgment: Generative AI tools were used to assist with reviewing, debugging,
# and suggesting testcases ideas.

import contextlib
import io
import json
import os
import sys
import tempfile
import time
import unittest
from datetime import date, datetime
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import main as text_app 
import core  
from core import (  
    AuthenticationError,
    ConflictError,
    DataFileError,
    MediTrack,
    NotFoundError,
    ValidationError,
)

PASSWORD = "correct horse battery"
EMAIL = "ada@example.com"

# A fixed "now" for the tests: Sat 21 Nov 2026 at 12:00.
NOW = datetime(2026, 11, 21, 12, 0)

# Real password hashing is slow on purpose. The tests use fewer rounds.
_fast_hashing = mock.patch.object(core.tracker, "HASH_ITERATIONS", 1000)


def setUpModule():
    _fast_hashing.start()


def tearDownModule():
    _fast_hashing.stop()


# ----- Accounts -----

class AccountTests(unittest.TestCase):
    def setUp(self):
        self.tracker = MediTrack()

    # Signing up creates a professional with an ID, and the password is not stored.
    def test_sign_up_creates_an_account(self):
        professional = self.tracker.create_account("Dr Kim Park", "GP", EMAIL, PASSWORD)
        self.assertEqual(professional.id, "PRO-0001")
        self.assertNotIn(PASSWORD, repr(self.tracker.accounts))

    # Bad sign-up details are refused.
    def test_bad_sign_up_details_are_refused(self):
        self.tracker.create_account("Dr Kim Park", "GP", EMAIL, PASSWORD)
        with self.assertRaises(ValidationError):
            self.tracker.create_account("Dr Sam Roy", "GP", "sam@example.com", "short")
        with self.assertRaises(ValidationError):
            self.tracker.create_account("Dr Sam Roy", "GP", "not-an-email", PASSWORD)
        with self.assertRaises(ConflictError):
            self.tracker.create_account("Dr Sam Roy", "GP", "ADA@example.com", PASSWORD)

    # Signing in works with the right password, and wrong details give one message.
    def test_sign_in(self):
        professional = self.tracker.create_account("Dr Kim Park", "GP", EMAIL, PASSWORD)
        self.assertEqual(self.tracker.sign_in(EMAIL, PASSWORD), professional)
        for email, password in [(EMAIL, "wrong password!"), ("nobody@example.com", PASSWORD)]:
            with self.assertRaises(AuthenticationError) as caught:
                self.tracker.sign_in(email, password)
            self.assertEqual(str(caught.exception), "Email or password is incorrect.")


# ----- Patients -----

class PatientTests(unittest.TestCase):
    def setUp(self):
        self.tracker = MediTrack()
        self.kim = self.tracker.create_account("Dr Kim Park", "GP", EMAIL, PASSWORD)
        self.sam = self.tracker.create_account("Dr Sam Roy", "GP", "sam@example.com", PASSWORD)

    # A patient can be added with allergies, and gets an ID.
    def test_add_patient(self):
        patient = self.tracker.add_patient(
            self.kim.id, "Ada Obi", "1990-04-23", "0123 456 7890", ["Penicillin", "Peanuts"]
        )
        self.assertEqual(patient.id, "PAT-0001")
        self.assertEqual(patient.allergies, ["Penicillin", "Peanuts"])

    # Bad patient details are refused.
    def test_bad_patient_details_are_refused(self):
        with self.assertRaises(ValidationError):
            self.tracker.add_patient(self.kim.id, "", "1990-04-23")
        with self.assertRaises(ValidationError):
            self.tracker.add_patient(self.kim.id, "Ada Obi", "23/04/1990")
        with self.assertRaises(ValidationError):
            self.tracker.add_patient(self.kim.id, "Ada Obi", "2999-01-01")
        with self.assertRaises(ValidationError):
            self.tracker.add_patient(self.kim.id, "Ada Obi", "1990-04-23", "call me")
        self.tracker.add_patient(self.kim.id, "Ada Obi", "1990-04-23")
        with self.assertRaises(ConflictError):
            self.tracker.add_patient(self.kim.id, "Ada Obi", "1990-04-23")

    # A patient's details can be edited.
    def test_edit_patient(self):
        self.tracker.add_patient(self.kim.id, "Ada Obi", "1990-04-23", "", ["Peanuts"])
        patient = self.tracker.edit_patient(
            self.kim.id, "PAT-0001", "Ada Okafor", "1990-04-23", "0123 456 7890", []
        )
        self.assertEqual(patient.name, "Ada Okafor")
        self.assertEqual(patient.phone, "0123 456 7890")
        self.assertEqual(patient.allergies, [])

    # Each professional only sees their own patients.
    def test_professionals_only_see_their_own_patients(self):
        ada = self.tracker.add_patient(self.kim.id, "Ada Obi", "1990-04-23")
        self.assertEqual(self.tracker.list_patients(self.kim.id), [ada])
        self.assertEqual(self.tracker.list_patients(self.sam.id), [])
        with self.assertRaises(NotFoundError):
            self.tracker.get_patient(self.sam.id, "PAT-0001")

    # Search finds patients by part of their name or ID, ignoring capitals,
    # and never finds another professional's patients.
    def test_search_patients(self):
        ada = self.tracker.add_patient(self.kim.id, "Ada Obi", "1990-04-23")
        ben = self.tracker.add_patient(self.kim.id, "Ben Adams", "1985-01-02")
        self.tracker.add_patient(self.sam.id, "Ada Lovelace", "1980-12-10")
        self.assertEqual(self.tracker.search_patients(self.kim.id, "ada"), [ada, ben])
        self.assertEqual(self.tracker.search_patients(self.kim.id, "  OBI "), [ada])
        self.assertEqual(self.tracker.search_patients(self.kim.id, "pat-0002"), [ben])
        self.assertEqual(self.tracker.search_patients(self.kim.id, ""), [ada, ben])
        self.assertEqual(self.tracker.search_patients(self.kim.id, "Lovelace"), [])


# ----- Appointments -----

class AppointmentTests(unittest.TestCase):
    def setUp(self):
        self.tracker = MediTrack()
        self.kim = self.tracker.create_account("Dr Kim Park", "GP", EMAIL, PASSWORD)
        self.tracker.add_patient(self.kim.id, "Ada Obi", "1990-04-23")

    # Books an appointment for Ada, pretending it is NOW.
    def book(self, when):
        return self.tracker.book_appointment(self.kim.id, "PAT-0001", when, "Check-up", now=NOW)

    # An appointment can be booked in the future.
    def test_book_appointment(self):
        appointment = self.book("2026-11-30 10:00")
        self.assertEqual(appointment.id, "APT-0001")
        self.assertEqual(appointment.status, "booked")

    # Past times, bad times and clashing times are refused.
    def test_bad_booking_is_refused(self):
        self.book("2026-11-30 10:00")
        with self.assertRaises(ValidationError):
            self.book("2020-01-01 09:00")
        with self.assertRaises(ValidationError):
            self.book("30/11/2026 10:00")
        with self.assertRaises(ConflictError):
            self.book("2026-11-30 10:00")

    # A cancelled appointment is kept, and its time is free again.
    def test_cancel_appointment(self):
        appointment = self.book("2026-11-30 10:00")
        self.tracker.cancel_appointment(self.kim.id, appointment.id)
        self.assertEqual(appointment.status, "cancelled")
        self.assertEqual(self.book("2026-11-30 10:00").status, "booked")

    # An appointment can only be completed once its start time has passed.
    def test_complete_only_after_start_time(self):
        appointment = self.book("2026-11-30 10:00")
        with self.assertRaises(ValidationError):
            self.tracker.complete_appointment(self.kim.id, appointment.id, now=NOW)
        self.tracker.complete_appointment(
            self.kim.id, appointment.id, now=datetime(2026, 11, 30, 10, 0)
        )
        self.assertEqual(appointment.status, "completed")


# ----- Prescriptions and recommendations -----

class PrescriptionTests(unittest.TestCase):
    def setUp(self):
        self.tracker = MediTrack()
        self.kim = self.tracker.create_account("Dr Kim Park", "GP", EMAIL, PASSWORD)
        self.tracker.add_patient(self.kim.id, "Ada Obi", "1990-04-23", "", ["Penicillin", "Peanuts"])
        # APT-0001 is completed. APT-0002 is still booked.
        self.tracker.book_appointment(
            self.kim.id, "PAT-0001", "2026-11-01 09:00", now=datetime(2026, 1, 1)
        )
        self.tracker.complete_appointment(self.kim.id, "APT-0001", now=NOW)
        self.tracker.book_appointment(self.kim.id, "PAT-0001", "2026-12-01 09:00", now=NOW)

    # Adds a prescription to an appointment.
    def prescribe(self, medicine="Ibuprofen", appointment_id="APT-0001", allow_allergy=False):
        return self.tracker.add_prescription(
            self.kim.id, appointment_id, medicine, "200 mg", "3 times a day", "5 days",
            allow_allergy=allow_allergy,
        )

    # A prescription can be added to a completed appointment, but not a booked one.
    def test_add_prescription(self):
        prescription = self.prescribe()
        self.assertEqual(prescription.id, "RX-0001")
        self.assertEqual(prescription.status, "active")
        with self.assertRaises(ValidationError):
            self.prescribe(appointment_id="APT-0002")

    # A number on its own gets its units, and older saved records get them on loading.
    def test_plain_numbers_get_units(self):
        prescription = self.tracker.add_prescription(
            self.kim.id, "APT-0001", "Ibuprofen", "200 mg", "3", "7"
        )
        self.assertEqual(prescription.frequency, "3 times daily")
        self.assertEqual(prescription.duration, "7 days")
        self.assertEqual(core.parse_frequency("1"), "1 time daily")
        self.assertEqual(core.parse_duration("1"), "1 day")
        self.assertEqual(core.parse_frequency("Twice a day"), "Twice a day")
        self.assertEqual(core.parse_duration("2 weeks"), "2 weeks")

        prescription.frequency = "3"
        prescription.duration = "7"
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "data.json")
            self.tracker.save(path)
            loaded = MediTrack.load(path).prescriptions[prescription.id]
        self.assertEqual(loaded.frequency, "3 times daily")
        self.assertEqual(loaded.duration, "7 days")

    # A medicine that matches an allergy is refused unless the professional allows it.
    def test_allergy_warning(self):
        patient = self.tracker.get_patient(self.kim.id, "PAT-0001")
        self.assertEqual(self.tracker.allergy_matches(patient, "Penicillin V"), ["Penicillin"])
        self.assertEqual(self.tracker.allergy_matches(patient, "Peanut oil"), ["Peanuts"])
        with self.assertRaises(ConflictError):
            self.prescribe("Penicillin V")
        self.assertEqual(self.prescribe("Penicillin V", allow_allergy=True).medicine, "Penicillin V")

    # A stopped prescription keeps its date and reason, and can't be stopped twice.
    def test_stop_prescription(self):
        prescription = self.prescribe()
        self.tracker.stop_prescription(self.kim.id, prescription.id, "Rash", today=date(2026, 11, 21))
        self.assertEqual(prescription.status, "stopped")
        self.assertEqual(prescription.stopped_on, "2026-11-21")
        self.assertEqual(prescription.stop_reason, "Rash")
        with self.assertRaises(ConflictError):
            self.tracker.stop_prescription(self.kim.id, prescription.id)

    # A recommendation can be added to a completed appointment, and can't be empty.
    def test_add_recommendation(self):
        recommendation = self.tracker.add_recommendation(self.kim.id, "APT-0001", "Rest for 3 days")
        self.assertEqual(recommendation.id, "REC-0001")
        with self.assertRaises(ValidationError):
            self.tracker.add_recommendation(self.kim.id, "APT-0001", "")


# ----- Medical history documents -----

class MedicalHistoryTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = directory.name
        self.tracker = MediTrack()
        self.kim = self.tracker.create_account("Dr Kim Park", "GP", EMAIL, PASSWORD)
        self.sam = self.tracker.create_account("Dr Sam Roy", "GP", "sam@example.com", PASSWORD)
        self.tracker.add_patient(self.kim.id, "Ada Obi", "1990-04-23")

    # Writes a file in the temporary folder and returns its path.
    def make_file(self, name, content=b"%PDF-1.4 test"):
        path = os.path.join(self.folder, name)
        with open(path, "wb") as file:
            file.write(content)
        return path

    # A PDF is copied into medical_history/ and listed for the patient.
    def test_add_document(self):
        source = self.make_file("Discharge letter.pdf")
        document = self.tracker.add_medical_document(
            self.kim.id, "PAT-0001", source, "", self.folder, today=date(2026, 12, 5)
        )
        self.assertEqual(document.id, "DOC-0001")
        self.assertEqual(document.title, "Discharge letter")
        self.assertEqual(document.added_on, "2026-12-05")
        copy = self.tracker.medical_document_path(self.kim.id, "DOC-0001", self.folder)
        self.assertEqual(copy, os.path.join(self.folder, "medical_history", "DOC-0001.pdf"))
        with open(copy, "rb") as file:
            self.assertEqual(file.read(), b"%PDF-1.4 test")
        self.assertEqual(
            self.tracker.list_medical_documents(self.kim.id, "PAT-0001"), [document]
        )

    # Wrong, fake, empty, too-big and missing files are refused, and no ID is used up.
    def test_bad_files_are_refused(self):
        bad = [
            "",
            os.path.join(self.folder, "nothing.pdf"),
            self.make_file("notes.txt", b"hello"),
            self.make_file("renamed.pdf", b"PK\x03\x04 really a zip"),
            self.make_file("empty.pdf", b""),
        ]
        for path in bad:
            with self.assertRaises(ValidationError):
                self.tracker.add_medical_document(self.kim.id, "PAT-0001", path, "", self.folder)
        with mock.patch.object(core.storage, "DOCUMENT_MAX_BYTES", 5):
            with self.assertRaises(ValidationError):
                self.tracker.add_medical_document(
                    self.kim.id, "PAT-0001", self.make_file("big.pdf"), "", self.folder
                )
        self.assertEqual(self.tracker.documents, {})
        document = self.tracker.add_medical_document(
            self.kim.id, "PAT-0001", self.make_file("ok.pdf"), "", self.folder
        )
        self.assertEqual(document.id, "DOC-0001")

    # Another professional can't add to, list or open this patient's history.
    def test_other_professionals_cannot_see_documents(self):
        self.tracker.add_medical_document(
            self.kim.id, "PAT-0001", self.make_file("a.pdf"), "", self.folder
        )
        with self.assertRaises(NotFoundError):
            self.tracker.list_medical_documents(self.sam.id, "PAT-0001")
        with self.assertRaises(NotFoundError):
            self.tracker.medical_document_path(self.sam.id, "DOC-0001", self.folder)

    # Documents are saved and loaded with everything else; a missing copy
    # is reported clearly when opened.
    def test_save_load_and_missing_copy(self):
        self.tracker.add_medical_document(
            self.kim.id, "PAT-0001", self.make_file("a.pdf"), "Old notes", self.folder
        )
        path = os.path.join(self.folder, "data.json")
        self.tracker.save(path)
        loaded = MediTrack.load(path)
        self.assertEqual(loaded.documents, self.tracker.documents)
        os.remove(os.path.join(self.folder, "medical_history", "DOC-0001.pdf"))
        with self.assertRaises(NotFoundError):
            loaded.medical_document_path(self.kim.id, "DOC-0001", self.folder)

    # A data file from before medical history (version 6) still opens.
    def test_version_6_file_still_opens(self):
        path = os.path.join(self.folder, "data.json")
        self.tracker.save(path)
        with open(path, encoding="utf-8") as file:
            data = json.load(file)
        data["version"] = 6
        del data["medical_documents"]
        with open(path, "w", encoding="utf-8") as file:
            json.dump(data, file)
        self.assertEqual(MediTrack.load(path).documents, {})


# ----- Saving and loading -----

class StorageTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = os.path.join(directory.name, "data.json")

    # Everything saved to the file comes back the same, and the password isn't in it.
    def test_save_and_load(self):
        tracker = MediTrack()
        kim = tracker.create_account("Dr Kim Park", "GP", EMAIL, PASSWORD)
        tracker.add_patient(kim.id, "Ada Obi", "1990-04-23", "", ["Peanuts"])
        tracker.book_appointment(kim.id, "PAT-0001", "2026-11-01 09:00", now=datetime(2026, 1, 1))
        tracker.complete_appointment(kim.id, "APT-0001", now=NOW)
        tracker.add_prescription(kim.id, "APT-0001", "Ibuprofen", "200 mg", "daily", "5 days")
        tracker.add_recommendation(kim.id, "APT-0001", "Rest for 3 days")
        tracker.save(self.path)

        with open(self.path, encoding="utf-8") as file:
            self.assertNotIn(PASSWORD, file.read())
        loaded = MediTrack.load(self.path)
        self.assertEqual(loaded.sign_in(EMAIL, PASSWORD).id, "PRO-0001")
        self.assertEqual(loaded.patients, tracker.patients)
        self.assertEqual(loaded.appointments, tracker.appointments)
        self.assertEqual(loaded.prescriptions, tracker.prescriptions)
        self.assertEqual(loaded.recommendations, tracker.recommendations)

    # With no data file yet, the app starts empty.
    def test_missing_file_starts_empty(self):
        tracker = MediTrack.load(self.path)
        self.assertEqual(tracker.accounts, {})

    # A damaged file is refused and left exactly as it was.
    def test_damaged_file_is_refused_and_not_changed(self):
        with open(self.path, "w", encoding="utf-8") as file:
            file.write("{not json")
        with self.assertRaises(DataFileError):
            MediTrack.load(self.path)
        with open(self.path, encoding="utf-8") as file:
            self.assertEqual(file.read(), "{not json")


# ----- The text version -----

class TextAppTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = os.path.join(directory.name, "data.json")

    # Runs the text app with the typed answers and hidden passwords given,
    # and returns everything it printed.
    def run_app(self, *answers, passwords=()):
        tracker = MediTrack.load(self.path)
        output = io.StringIO()
        with mock.patch("builtins.input", side_effect=list(answers)), mock.patch(
            "getpass.getpass", side_effect=list(passwords)
        ):
            with contextlib.redirect_stdout(output):
                text_app.TextApp(tracker, self.path).run()
        return output.getvalue()

    # Signs up Dr Kim Park, then signs out and exits.
    def sign_up_kim(self):
        self.run_app("1", "Dr Kim Park", "GP", "kim@example.com", "0", "0",
                     passwords=[PASSWORD, PASSWORD])

    # Sign up, sign out, a wrong password, then sign in.
    def test_sign_up_and_sign_in(self):
        output = self.run_app(
            "1", "Dr Kim Park", "GP", "kim@example.com",
            "0",  # Sign out.
            "2", "kim@example.com",  # Wrong password.
            "2", "kim@example.com",  # Right password.
            "0", "0",  # Sign out, then exit.
            passwords=[PASSWORD, PASSWORD, "wrong password!", PASSWORD],
        )
        self.assertIn("Created account kim@example.com for Dr Kim Park (PRO-0001).", output)
        self.assertIn("Email or password is incorrect.", output)
        self.assertIn("Welcome back, Dr Kim Park.", output)

    # Add a patient, then book and cancel an appointment for them.
    def test_patient_and_appointment(self):
        self.sign_up_kim()
        output = self.run_app(
            "2", "kim@example.com",
            "1", "Ada Obi", "1990-04-23", "", "Peanuts",  # Add a patient.
            "4", "PAT-0001", "2099-01-05 09:00", "Check-up",  # Book.
            "6", "APT-0001", "y",  # Cancel.
            "0", "0",
            passwords=[PASSWORD],
        )
        self.assertIn("Added patient Ada Obi (PAT-0001).", output)
        self.assertIn("Booked APT-0001", output)
        self.assertIn("Cancelled APT-0001.", output)
        self.assertEqual(MediTrack.load(self.path).appointments["APT-0001"].status, "cancelled")

    # Add a prescription after a completed appointment, with an allergy warning.
    def test_prescription_with_allergy_warning(self):
        self.sign_up_kim()
        tracker = MediTrack.load(self.path)
        tracker.add_patient("PRO-0001", "Ada Obi", "1990-04-23", "", ["Peanuts"])
        tracker.book_appointment("PRO-0001", "PAT-0001", "2020-01-01 09:00", now=datetime(2019, 1, 1))
        tracker.complete_appointment("PRO-0001", "APT-0001")
        tracker.save(self.path)

        output = self.run_app(
            "2", "kim@example.com",
            "8", "APT-0001", "Peanut oil", "n",  # Warning, then no.
            "8", "APT-0001", "Ibuprofen", "200 mg", "3 times a day", "5 days", "",
            "0", "0",
            passwords=[PASSWORD],
        )
        self.assertIn("WARNING: Ada Obi is allergic to Peanuts.", output)
        self.assertIn("Prescription not added.", output)
        self.assertIn("Added RX-0001: Ibuprofen 200 mg for Ada Obi.", output)


# ----- The window (GUI) version -----

class GuiTests(unittest.TestCase):
    # Opens the window hidden, with an empty data file. Error pop-ups are
    # replaced so the tests don't stop to wait for a click.
    def setUp(self):
        try:
            import tkinter

            self.root = tkinter.Tk()
        except Exception as error:  # No Tk or no display on this machine.
            self.skipTest(f"Tk is unavailable: {error}")
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        import gui

        self.gui = gui
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = os.path.join(directory.name, "data.json")
        self.app = gui.MediTrackApp(self.root, MediTrack(), self.path)
        patcher = mock.patch.object(gui.messagebox, "showerror")
        self.showerror = patcher.start()
        self.addCleanup(patcher.stop)

    # Types values into the form boxes.
    def set_fields(self, **values):
        for key, value in values.items():
            self.app.fields[key].set(value)

    # Signs up Dr Ada Obi on the sign-up screen.
    def sign_up(self):
        self.app.show_sign_up()
        self.set_fields(
            sign_up_name="Dr Ada Obi", sign_up_specialty="Cardiology", sign_up_email=EMAIL,
            sign_up_password=PASSWORD, sign_up_confirm=PASSWORD,
        )
        self.app.sign_up()

    # Adds the patient Ada Obi, allergic to Penicillin, using the patient form.
    def add_patient(self):
        self.app.show_add_patient()
        self.set_fields(
            patient_name="Ada Obi", patient_birth="1990-04-23",
            patient_phone="", patient_allergies="Penicillin",
        )
        self.app.save_patient()

    # Signs up, adds Ada, and opens a completed appointment of hers.
    def open_completed_appointment(self):
        self.sign_up()
        self.add_patient()
        self.app.tracker.book_appointment(
            "PRO-0001", "PAT-0001", "2026-01-05 10:00", now=datetime(2025, 1, 1)
        )
        self.app.tracker.complete_appointment("PRO-0001", "APT-0001")
        self.app.show_appointment_details("APT-0001")

    # Adds a prescription from the appointment details screen.
    def prescribe(self, medicine="Ibuprofen"):
        self.app.add_prescription_to_viewed_appointment()
        self.set_fields(
            prescription_medicine=medicine, prescription_dose="200 mg",
            prescription_frequency="Twice a day", prescription_duration="7 days",
        )
        self.app.save_prescription()

    # Each password box can be shown and hidden, and is hidden again on leaving.
    def test_show_and_hide_passwords(self):
        for key in ["sign_in_password", "sign_up_password", "sign_up_confirm"]:
            entry = self.app.entries[key]
            button = self.app.password_buttons[key]
            self.set_fields(**{key: PASSWORD})
            self.assertEqual(entry.cget("show"), "•")
            button.invoke()
            self.assertEqual(entry.cget("show"), "")
            self.assertEqual(button.cget("text"), "Hide")
            self.assertEqual(entry.get(), PASSWORD)
            button.invoke()
            self.assertEqual(entry.cget("show"), "•")
            self.assertEqual(button.cget("text"), "Show")
            button.invoke()
            self.app.show_sign_up()
            self.assertEqual(entry.cget("show"), "•")

    # Sign up, sign out, then sign in again.
    def test_sign_up_and_sign_in(self):
        self.assertEqual(self.app.current_screen, "sign in")
        self.sign_up()
        self.assertEqual(self.app.current_screen, "signed in")
        self.app.sign_out()
        self.set_fields(sign_in_email=EMAIL, sign_in_password=PASSWORD)
        self.app.sign_in()
        self.assertEqual(self.app.current_screen, "signed in")
        self.showerror.assert_not_called()

    # A patient added in the form shows in the table and is saved.
    def test_add_patient(self):
        self.sign_up()
        self.add_patient()
        self.assertEqual(self.app.current_screen, "patients")
        self.assertEqual(self.app.patient_table.get_children(), ("PAT-0001",))
        self.assertIn("PAT-0001", MediTrack.load(self.path).patients)

    # Choose a patient, open their medical history, add a PDF and open it.
    def test_add_and_open_medical_history(self):
        self.sign_up()
        self.add_patient()
        source = os.path.join(os.path.dirname(self.path), "scan.pdf")
        with open(source, "wb") as file:
            file.write(b"%PDF-1.4 test")

        self.app.patient_table.selection_set("PAT-0001")
        self.app.history_of_selected_patient()
        self.assertEqual(self.app.current_screen, "medical history")
        self.app.show_add_document()
        self.app.save_document()  # No file chosen yet.
        self.assertEqual(self.showerror.call_args[0][1], "Choose a file first.")

        with mock.patch.object(self.gui.filedialog, "askopenfilename", return_value=source):
            self.app.choose_document_file()
        self.assertEqual(self.app.chosen_file_text.get(), "scan.pdf")
        self.set_fields(document_title="Blood test results")
        self.app.save_document()
        self.assertEqual(self.app.current_screen, "medical history")
        self.assertEqual(self.app.document_table.get_children(), ("DOC-0001",))
        self.assertIn("DOC-0001", MediTrack.load(self.path).documents)

        with mock.patch.object(self.gui, "open_file") as open_file:
            self.app.open_selected_document()
        open_file.assert_called_once_with(
            os.path.join(os.path.dirname(self.path), "medical_history", "DOC-0001.pdf")
        )

    # Typing in the search box narrows the table; Esc shows everyone again.
    def test_search_patients(self):
        self.sign_up()
        self.add_patient()
        self.app.tracker.add_patient("PRO-0001", "Ben Cole", "1985-01-02")
        self.app.show_patients()
        self.set_fields(patient_search="ben")
        self.assertEqual(self.app.patient_table.get_children(), ("PAT-0002",))
        self.set_fields(patient_search="PAT-0001")
        self.assertEqual(self.app.patient_table.get_children(), ("PAT-0001",))
        self.set_fields(patient_search="nobody")
        self.assertEqual(self.app.patient_table.get_children(), ())
        self.assertIn("No patients match", self.app.no_patients_text.get())
        self.app.clear_patient_search(None)
        self.assertEqual(len(self.app.patient_table.get_children()), 2)

    # Saving a patient the search is hiding clears the search, so they show.
    def test_edited_patient_shows_even_if_search_hides_them(self):
        self.sign_up()
        self.add_patient()
        self.app.show_patients()
        self.set_fields(patient_search="Ada")
        self.app.show_edit_patient("PAT-0001")
        self.set_fields(patient_name="Zoe Obi")
        self.app.save_patient()
        self.assertEqual(self.app.fields["patient_search"].get(), "")
        self.assertEqual(self.app.patient_table.selection(), ("PAT-0001",))

    # The date and time boxes each give their own message, and nothing is booked.
    def test_booking_date_and_time_are_checked_separately(self):
        self.sign_up()
        self.add_patient()
        self.app.show_book_appointment()
        self.set_fields(appointment_patient="Ada Obi (PAT-0001)")
        for date_text, time_text, message in [
            ("", "10:00", "Date is required."),
            ("05/01/2099", "10:00", "Date must look like 2026-11-30."),
            ("2099-01-05", "", "Time is required."),
            ("2099-01-05", "10am", "Time must look like 14:30."),
        ]:
            self.set_fields(appointment_date=date_text, appointment_time=time_text)
            self.app.book_appointment()
            self.assertEqual(self.showerror.call_args[0][1], message)
        self.assertEqual(self.app.tracker.appointments, {})

    # Book an appointment, then cancel it after saying yes.
    def test_book_and_cancel_appointment(self):
        self.sign_up()
        self.add_patient()
        self.app.show_book_appointment()
        self.set_fields(
            appointment_patient="Ada Obi (PAT-0001)", appointment_date="2099-01-05",
            appointment_time="10:00", appointment_reason="Check-up",
        )
        self.app.book_appointment()
        self.assertEqual(self.app.appointment_table.get_children(), ("APT-0001",))
        with mock.patch.object(self.gui.messagebox, "askyesno", return_value=True):
            self.app.cancel_selected_appointment()
        self.assertEqual(MediTrack.load(self.path).appointments["APT-0001"].status, "cancelled")

    # Add a prescription and a recommendation to a completed appointment.
    def test_add_prescription_and_recommendation(self):
        self.open_completed_appointment()
        self.prescribe()
        self.assertEqual(self.app.current_screen, "appointment details")
        self.assertIn("RX-0001", self.app.appointment_prescription_table.get_children())

        self.app.add_recommendation_to_viewed_appointment()
        self.app.recommendation_box.insert("1.0", "Drink more water.")
        self.app.save_recommendation()
        self.assertIn("REC-0001", self.app.recommendation_table.get_children())
        self.showerror.assert_not_called()

    # A medicine that matches an allergy is only added after saying yes.
    def test_allergy_warning(self):
        self.open_completed_appointment()
        with mock.patch.object(self.gui.messagebox, "askyesno", return_value=False):
            self.prescribe("Penicillin V")
        self.assertEqual(self.app.tracker.prescriptions, {})
        with mock.patch.object(self.gui.messagebox, "askyesno", return_value=True):
            self.app.save_prescription()
        self.assertIn("RX-0001", MediTrack.load(self.path).prescriptions)

    # Stop a prescription from its details screen, with a reason.
    def test_stop_prescription(self):
        self.open_completed_appointment()
        self.prescribe()
        self.app.show_prescriptions()
        self.app.prescription_table.selection_set("RX-0001")
        self.app.stop_selected_prescription()
        self.assertEqual(self.app.current_screen, "prescription details")
        self.set_fields(stop_reason="Rash")
        with mock.patch.object(self.gui.messagebox, "askyesno", return_value=True):
            self.app.stop_viewed_prescription()
        saved = MediTrack.load(self.path).prescriptions["RX-0001"]
        self.assertEqual(saved.status, "stopped")
        self.assertEqual(saved.stop_reason, "Rash")


# ----- Running the tests -----

# Prints "Passed", "Failed" or "Skipped" and the test's name as each test
# finishes, instead of unittest's usual dots.
class PrintEachResult(unittest.TestResult):
    def test_name(self, test):
        return f"{type(test).__name__}.{test._testMethodName}"

    def addSuccess(self, test):
        super().addSuccess(test)
        print(f"Passed: {self.test_name(test)}")

    def addFailure(self, test, err):
        super().addFailure(test, err)
        print(f"Failed: {self.test_name(test)}")

    def addError(self, test, err):
        super().addError(test, err)
        print(f"Failed: {self.test_name(test)} (error)")

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        print(f"Skipped: {self.test_name(test)} ({reason})")


def run_tests():
    tests = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    result = PrintEachResult()
    start = time.perf_counter()
    tests.run(result)
    seconds = time.perf_counter() - start

    # Show why each failed test failed.
    for test, details in result.failures + result.errors:
        print()
        print(f"Why {result.test_name(test)} failed:")
        print(details)

    failed = len(result.failures) + len(result.errors)
    passed = result.testsRun - failed - len(result.skipped)
    print()
    print(f"Ran {result.testsRun} tests in {seconds:.2f} seconds.")
    print(f"{passed} passed, {failed} failed, {len(result.skipped)} skipped.")
    return result.wasSuccessful()


if __name__ == "__main__":
    sys.exit(0 if run_tests() else 1)