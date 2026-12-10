# AI acknowledgment: Generative AI tools were used to assist with reviewing, debugging,
# and suggesting improvements in some areas of this work.

"""MediTrack text-based application."""

import datetime
import getpass
import os
import sys
from datetime import datetime


from core import ACTIVE, BOOKED, COMPLETED, NOTES_MAX_LENGTH, RECOMMENDATION_MAX_LENGTH, MediTrack,MediTrackError, check_password, clean_text, parse_appointment_time, parse_date_of_birth, parse_optional_text, parse_phone, parse_allergies, parse_reason, to_datetime


## Constants
APP_FOLDER = os.path.dirname(os.path.abspath(__file__))
# The data file and the medical_history folder of documents live in data/.
DATA_FILE = os.path.join(APP_FOLDER, "data", "meditrack_data.json")

# A special error we raise when the user types "cancel" at any question.
# The menu catches it, prints "Cancelled." and shows the menu again.
class CancelledInput(Exception):
    pass


# ----- Asking questions -----

# Asks for a password. getpass hides what the user types, so the password
def ask(question):
    answer = input(question + ": ").strip()
    if answer.lower() == "cancel":
        raise CancelledInput()
    return answer

# Asks for a password. getpass hides what the user types, so the password
# never shows on screen
def ask_password(question):
    answer = getpass.getpass(question + ": ")
    if answer.lower() == "cancel":
        raise CancelledInput()
    return answer


# Asks for a piece of text such as a name, and keeps asking until it is valid.
def ask_text(question, label):
    while True:
        answer = ask(question)
        try:
            return clean_text(answer, label)
        except MediTrackError as error:
            print(f"  {error}")

# Turns a phone number into text for the screen: "none" if it is empty.
def describe_phone(phone):
    if phone == "":
        return "none"
    return phone


# Adds the current value in [brackets] to a question, when editing.
def with_current(question, current_text):
    if current_text is None:
        return question
    return f"{question} [{current_text}]"


# Asks for the patient's name until it is valid.
def ask_patient_name(current=None):
    while True:
        answer = ask(with_current("Patient name", current))
        if answer == "" and current is not None:
            return current
        try:
            return clean_text(answer, "Name")
        except MediTrackError as error:
            print(f"  {error}")

# Turns a list of allergies into text for the screen, like
# "Penicillin, Peanuts", or "none" if the list is empty.
def describe_allergies(allergies):
    if len(allergies) == 0:
        return "none"
    return ", ".join(allergies)


# Asks for the date of birth until it looks like 1990-04-23
def ask_date_of_birth(current=None):
    while True:
        answer = ask(with_current("Date of birth (year-month-day, like 1990-04-23)", current))
        if answer == "" and current is not None:
            return current
        try:
            return parse_date_of_birth(answer)
        except MediTrackError as error:
            print(f"  {error}")


# Asks for an optional phone number. When adding, Enter skips it.
# When editing, Enter keeps the old number and "none" removes it.
def ask_phone(current=None):
    if current is None:
        question = "Phone (optional, press Enter to skip)"
    else:
        question = with_current("Phone (type 'none' to remove)", describe_phone(current))
    while True:
        answer = ask(question)
        if answer == "" and current is not None:
            return current
        try:
            return parse_phone(answer)
        except MediTrackError as error:
            print(f"  {error}")


# Asks for allergies, separated by commas, like "penicillin, peanuts".
def ask_allergies(current=None):
    if current is None:
        question = "Allergies (separate with commas, press Enter if none)"
    else:
        question = with_current(
            "Allergies (type the whole new list, or 'none')", describe_allergies(current)
        )
    while True:
        answer = ask(question)
        if answer == "" and current is not None:
            return current
        try:
            return parse_allergies(answer)
        except MediTrackError as error:
            print(f"  {error}")


# Turns a saved time like "2026-11-30 14:30" into "Mon 30 Nov 2026 at 14:30",
# which is easier to read on screen.
def describe_time(when):
    return to_datetime(when).strftime("%a %d %b %Y at %H:%M")

# Returns a line like "You have 3 patients." for one professional.
# It says "patient" for one and "patients" for any other number.
def patient_count_text(tracker, professional_id):
    count = len(tracker.list_patients(professional_id))
    if count == 1:
        return "You have 1 patient."
    return f"You have {count} patients."

# Returns a line about the professional's next upcoming appointment.
def next_appointment_text(tracker, professional_id):
    appointment = tracker.next_appointment(professional_id)
    if appointment is None:
        return "No upcoming appointments."
    patient = tracker.get_patient(professional_id, appointment.patient_id)
    return f"Next appointment: {patient.name}, {describe_time(appointment.when)}."

# Returns a line like "You have 3 active prescriptions." for one professional.
def active_prescription_text(tracker, professional_id):
    count = 0
    for prescription in tracker.list_prescriptions(professional_id):
        if prescription.status == ACTIVE:
            count = count + 1
    if count == 1:
        return "You have 1 active prescription."
    return f"You have {count} active prescriptions."

# Asks for an optional piece of text, like notes or a reason. Enter skips it.
def ask_optional_text(question, label, max_length):
    while True:
        answer = ask(question)
        try:
            return parse_optional_text(answer, label, max_length)
        except MediTrackError as error:
            print(f"  {error}")

# TextApp is the whole text-based app. It remembers the data (tracker),
# where to save it (path) and who is signed in (user).
class TextApp:

    # Sets up the app. Nobody is signed in when the app starts, so user is None.
    def __init__(self, tracker, path):
        self.tracker = tracker
        self.path = path 
        self.user = None  



    # Runs the app. It shows the start menu until someone signs in, then the
    # signed-in menu until they sign out, and repeats until the user exits.
    def run(self):
        print("MediTrack: appointments and prescriptions. Type 'cancel' at any prompt to go back.")
        while True:
            if self.user is None:
                signed_in = self.start_menu()
                if not signed_in:
                    print("Goodbye.")
                    return
            else:
                self.signed_in_menu()

        
    def start_menu(self):
        while self.user is None:
            print()
            print("Welcome. Sign up or sign in.")
            print(" 1. Sign up")
            print(" 2. Sign in")
            print(" 0. Exit")
            choice = input("Choose an option: ").strip()
            if choice == "0":
                return False
            print()
            try:
                if choice == "1":
                    self.sign_up()
                elif choice == "2":
                    self.sign_in()
                else:
                    print("Please enter a number from 0 to 2.")
            except CancelledInput:
                print("Cancelled.")
            except MediTrackError as error:
                print(f"Could not do that: {error}")
        return True


    # Shows who is signed in, how many patients they have and their next
    # appointment, then the menu of patient and appointment options.
    # Signing out sets user back to None and returns to the start menu.
    # Any error is printed, and the menu shows again.
    def start_menu(self):
        while self.user is None:
            print()
            print("Welcome. Sign up or sign in.")
            print(" 1. Sign up")
            print(" 2. Sign in")
            print(" 0. Exit")
            choice = input("Choose an option: ").strip()
            if choice == "0":
                return False
            print()
            try:
                if choice == "1":
                    self.sign_up()
                elif choice == "2":
                    self.sign_in()
                else:
                    print("Please enter a number from 0 to 2.")
            except CancelledInput:
                print("Cancelled.")
            except MediTrackError as error:
                print(f"Could not do that: {error}")
        return True

    # Shows who is signed in, how many patients they have and their next
    # appointment, then the menu of patient and appointment options.
    # Signing out sets user back to None and returns to the start menu.
    # Any error is printed, and the menu shows again.
    def signed_in_menu(self):
        while True:
            print()
            print(f"Signed in as {self.user.name} ({self.user.id}).")
            print(self.patient_count_text())
            print(self.next_appointment_text())
            print(self.active_prescription_text())
            print(" 1. Add a patient")
            print(" 2. List my patients")
            print(" 3. Edit a patient")
            print(" 4. Book an appointment")
            print(" 5. List my appointments")
            print(" 6. Cancel an appointment")
            print(" 7. Mark an appointment as completed")
            print(" 8. Add a prescription")
            print(" 9. Add a recommendation")
            print(" 10. List a patient's prescriptions")
            print(" 11. Stop a prescription")
            print(" 12. View an appointment")
            print(" 0. Sign out")
            choice = input("Choose an option: ").strip()
            if choice == "0":
                print(f"Signed out {self.user.name}.")
                self.user = None
                return
            print()
            try:
                if choice == "1":
                    self.add_patient()
                elif choice == "2":
                    self.list_patients()
                elif choice == "3":
                    self.edit_patient()
                elif choice == "4":
                    self.book_appointment()
                elif choice == "5":
                    self.list_appointments()
                elif choice == "6":
                    self.cancel_appointment()
                elif choice == "7":
                    self.complete_appointment()
                elif choice == "8":
                    self.add_prescription()
                elif choice == "9":
                    self.add_recommendation()
                elif choice == "10":
                    self.list_patient_prescriptions()
                elif choice == "11":
                    self.stop_prescription()
                elif choice == "12":
                    self.view_appointment()
                else:
                    print("Please enter a number from 0 to 12.")
            except CancelledInput:
                print("Cancelled.")
            except MediTrackError as error:
                print(f"Could not do that: {error}")


    # Summary lines for the signed-in user. The shared functions above
    # do the work, so the text app and the GUI show the same wording.
    def patient_count_text(self):
        return patient_count_text(self.tracker, self.user.id)

    def next_appointment_text(self):
        return next_appointment_text(self.tracker, self.user.id)

    def active_prescription_text(self):
        return active_prescription_text(self.tracker, self.user.id)

    # Prints a message about what changed, then saves all the data to the JSON file. 
    def save(self, message):
        print(message)
        self.tracker.save(self.path)

   # Creates a new account, then signs the new user in.
    def sign_up(self):
        name = ask_text("Name", "Name")
        specialty = ask_text("Specialty", "Specialty")

        while True:
            email = ask("Email")
            try:
                email = self.tracker.check_email_available(email)
                break
            except MediTrackError as error:
                print(f"  {error}")

        while True:
            password = ask_password("Password (10 to 128 characters)")
            try:
                check_password(password)
                break
            except MediTrackError as error:
                print(f"  {error}")

        while True:
            confirm = ask_password("Confirm password")
            if confirm == password:
                break
            print("  Passwords do not match. Type the same password again.")

        professional = self.tracker.create_account(name, specialty, email, password)
        self.save(f"Created account {email} for {professional.name} ({professional.id}).")
        self.user = professional

    # Signs in an existing user. If the email is not found or the password is wrong, it prints an error and returns to the start menu.
    def sign_in(self):
        email = ask("Email")
        password = ask_password("Password")
        professional = self.tracker.sign_in(email, password)
        print(f"Welcome back, {professional.name}.")
        self.user = professional
    # Adds a patient for the signed-in user.
    def add_patient(self):
        name = ask_patient_name()
        date_of_birth = ask_date_of_birth()
        phone = ask_phone()
        allergies = ask_allergies()
        patient = self.tracker.add_patient(self.user.id, name, date_of_birth, phone, allergies)
        self.save(f"Added patient {patient.name} ({patient.id}).")

    # Prints every patient the signed-in user has added
    def list_patients(self):
        patients = self.tracker.list_patients(self.user.id)
        if len(patients) == 0:
            print("You have no patients yet. Choose 1 to add one.")
            return False
        print("Your patients:")
        for patient in patients:
            line = f"  {patient.id}  {patient.name}, born {patient.date_of_birth}"
            if patient.phone != "":
                line = line + f", phone {patient.phone}"
            print(line)
            print(f"Allergies: {describe_allergies(patient.allergies)}")
        return True
    
    # Edits one of the signed-in user's patients.
    # Shows the list of patiients.
    def edit_patient(self):
        has_patients = self.list_patients()
        if not has_patients:
            return
        print()
        patient_id = ask("Which patient? Type their ID, like PAT-0001")
        patient = self.tracker.get_patient(self.user.id, patient_id)
        print(f"Editing {patient.name} ({patient.id}). Press Enter to keep an answer.")

        name = ask_patient_name(patient.name)
        date_of_birth = ask_date_of_birth(patient.date_of_birth)
        phone = ask_phone(patient.phone)
        allergies = ask_allergies(patient.allergies)

        same_name = name == patient.name
        same_birthday = date_of_birth == patient.date_of_birth
        same_phone = phone == patient.phone
        same_allergies = allergies == patient.allergies
        if same_name and same_birthday and same_phone and same_allergies:
            print("No changes made.")
            return

        self.tracker.edit_patient(
            self.user.id, patient.id, name, date_of_birth, phone, allergies
        )
        self.save(f"Saved changes to {patient.name} ({patient.id}).")


    # ----- Appointments -----
    # Prints one appointment on one line, like:
    #   APT-0001  Mon 30 Nov 2026 at 14:30  Ada Obi (PAT-0001)  booked  Check-up
    def print_appointment(self, appointment):
        patient = self.tracker.get_patient(self.user.id, appointment.patient_id)
        line = (
            f"  {appointment.id}  {describe_time(appointment.when)}"
            f"  {patient.name} ({patient.id})  {appointment.status}"
        )
        if appointment.reason != "":
            line = line + f"  {appointment.reason}"
        print(line)

    # Asks for the appointment time until it is valid, in the future, and
    # not already taken by another booked appointment.
    def ask_free_time(self):
        while True:
            answer = ask("Date and time (year-month-day hour:minute, like 2026-11-30 14:30)")
            try:
                when = parse_appointment_time(answer)
                if to_datetime(when) <= datetime.now():
                    print("  The appointment must be in the future.")
                    continue
                self.tracker.check_time_is_free(self.user.id, when)
                return when
            except MediTrackError as error:
                print(f"  {error}")

    # Books a new appointment for one of the signed-in user's patients.
    def book_appointment(self):
        has_patients = self.list_patients()
        if not has_patients:
            return
        print()
        patient_id = ask("Which patient? Type their ID, like PAT-0001")
        patient = self.tracker.get_patient(self.user.id, patient_id)
        when = self.ask_free_time()

        while True:
            reason = ask("Reason (optional, press Enter to skip)")
            try:
                reason = parse_reason(reason)
                break
            except MediTrackError as error:
                print(f"  {error}")

        appointment = self.tracker.book_appointment(self.user.id, patient.id, when, reason)
        self.save(f"Booked {appointment.id}: {patient.name}, {describe_time(appointment.when)}.")



    # Lists all the signed-in user's appointments, with upcoming ones first.
    def list_appointments(self):
        appointments = self.tracker.list_appointments(self.user.id)
        if len(appointments) == 0:
            print("You have no appointments yet. Choose 4 to book one.")
            return
        now = datetime.now()
        upcoming = []
        others = []
        for appointment in appointments:
            if appointment.status == BOOKED and to_datetime(appointment.when) > now:
                upcoming.append(appointment)
            else:
                others.append(appointment)

        print("Upcoming:")
        if len(upcoming) == 0:
            print("  None.")
        for appointment in upcoming:
            self.print_appointment(appointment)
        if len(others) > 0:
            print("Earlier or closed:")
            for appointment in others:
                self.print_appointment(appointment)


    # Cancels one of the signed-in user's booked appointments.
    def cancel_appointment(self):
        can_cancel = []
        for appointment in self.tracker.list_appointments(self.user.id):
            if appointment.status == BOOKED:
                can_cancel.append(appointment)
        if len(can_cancel) == 0:
            print("You have no booked appointments to cancel.")
            return
        print("Booked appointments:")
        for appointment in can_cancel:
            self.print_appointment(appointment)
        print()

        appointment_id = ask("Which appointment? Type its ID, like APT-0001")
        appointment = self.tracker.get_appointment(self.user.id, appointment_id)
        patient = self.tracker.get_patient(self.user.id, appointment.patient_id)
        sure = ask(
            f"Cancel {appointment.id} with {patient.name}, {describe_time(appointment.when)}? "
            "Type y to confirm"
        )
        if sure.lower() != "y":
            print("Not cancelled.")
            return
        self.tracker.cancel_appointment(self.user.id, appointment.id)
        self.save(f"Cancelled {appointment.id}.")

    # Marks one of the signed-in user's booked appointments as completed.
    def complete_appointment(self):
        now = datetime.now()
        can_complete = []
        for appointment in self.tracker.list_appointments(self.user.id):
            if appointment.status == BOOKED and to_datetime(appointment.when) <= now:
                can_complete.append(appointment)
        if len(can_complete) == 0:
            print("No appointments are ready to complete. An appointment can be")
            print("completed once its start time has passed.")
            return
        print("Ready to complete:")
        for appointment in can_complete:
            self.print_appointment(appointment)
        print()

        appointment_id = ask("Which appointment? Type its ID, like APT-0001")
        appointment = self.tracker.complete_appointment(self.user.id, appointment_id)
        self.save(f"Marked {appointment.id} as completed.")



    # ----- Prescriptions and recommendations -----

    # Prints  prescriptions 
    def print_prescription(self, prescription):
        patient = self.tracker.get_patient(self.user.id, prescription.patient_id)
        print(
            f"  {prescription.id}  {patient.name}: {prescription.medicine} {prescription.dose}, "
            f"{prescription.frequency}, for {prescription.duration} "
            f"(from {prescription.appointment_id})"
        )
        if prescription.notes != "":
            print(f"    Notes: {prescription.notes}")
        if prescription.status != ACTIVE:
            line = f"    Stopped on {prescription.stopped_on}"
            if prescription.stop_reason != "":
                line = line + f": {prescription.stop_reason}"
            print(line)


# Chooses one of the signed-in user's completed appointments. 
    def choose_completed_appointment(self):
        completed = []
        for appointment in self.tracker.list_appointments(self.user.id):
            if appointment.status == COMPLETED:
                completed.append(appointment)
        if len(completed) == 0:
            print("You have no completed appointments. Prescriptions and recommendations")
            print("are added after an appointment. Choose 7 to mark one as completed.")
            return None
        print("Completed appointments:")
        for appointment in completed:
            self.print_appointment(appointment)
        print()
        appointment_id = ask("Which appointment? Type its ID, like APT-0001")
        return self.tracker.get_completed_appointment(self.user.id, appointment_id)
    
    # Adds a prescription for one of the signed-in user's completed appointments.
    def add_prescription(self):
        appointment = self.choose_completed_appointment()
        if appointment is None:
            return
        patient = self.tracker.get_patient(self.user.id, appointment.patient_id)
        print(f"Prescribing for {patient.name}. Allergies: {describe_allergies(patient.allergies)}")

        medicine = ask_text("Medicine", "Medicine")
        matches = self.tracker.allergy_matches(patient, medicine)
        allow_allergy = False
        if len(matches) > 0:
            print(f"WARNING: {patient.name} is allergic to {', '.join(matches)}.")
            sure = ask("Type y to prescribe it anyway")
            if sure.lower() != "y":
                print("Prescription not added.")
                return
            allow_allergy = True

        dose = ask_text("Dose (like 500 mg)", "Dose")
        frequency = ask_text("How often (like 3 times a day)", "How often")
        duration = ask_text("How long (like 7 days)", "How long")
        notes = ask_optional_text("Notes (optional, press Enter to skip)", "Notes", NOTES_MAX_LENGTH)

        prescription = self.tracker.add_prescription(
            self.user.id, appointment.id, medicine, dose, frequency, duration, notes, allow_allergy
        )
        self.save(
            f"Added {prescription.id}: {prescription.medicine} {prescription.dose} "
            f"for {patient.name}."
        )
    # Adds a recommendation (advice, like "Rest for 3 days") to a completed
    # appointment.
    def add_recommendation(self):
        appointment = self.choose_completed_appointment()
        if appointment is None:
            return
        patient = self.tracker.get_patient(self.user.id, appointment.patient_id)
        print(f"Recommendation for {patient.name}.")
        while True:
            text = ask("Recommendation")
            try:
                text = clean_text(text, "Recommendation", RECOMMENDATION_MAX_LENGTH)
                break
            except MediTrackError as error:
                print(f"  {error}")
        recommendation = self.tracker.add_recommendation(self.user.id, appointment.id, text)
        self.save(f"Added {recommendation.id} for {patient.name}.")

    # Shows the patients, asks which one, then prints that patient's
    def list_patient_prescriptions(self):
        has_patients = self.list_patients()
        if not has_patients:
            return
        print()
        patient_id = ask("Which patient? Type their ID, like PAT-0001")
        patient = self.tracker.get_patient(self.user.id, patient_id)
        prescriptions = self.tracker.list_prescriptions(self.user.id, patient.id)
        if len(prescriptions) == 0:
            print(f"{patient.name} has no prescriptions yet.")
            return

        active = []
        stopped = []
        for prescription in prescriptions:
            if prescription.status == ACTIVE:
                active.append(prescription)
            else:
                stopped.append(prescription)
        print(f"Active prescriptions for {patient.name}:")
        if len(active) == 0:
            print("  None.")
        for prescription in active:
            self.print_prescription(prescription)
        if len(stopped) > 0:
            print("Stopped:")
            for prescription in stopped:
                self.print_prescription(prescription)


    def stop_prescription(self):
        active = []
        for prescription in self.tracker.list_prescriptions(self.user.id):
            if prescription.status == ACTIVE:
                active.append(prescription)
        if len(active) == 0:
            print("You have no active prescriptions to stop.")
            return
        print("Active prescriptions:")
        for prescription in active:
            self.print_prescription(prescription)
        print()

        prescription_id = ask("Which prescription? Type its ID, like RX-0001")
        prescription = self.tracker.get_prescription(self.user.id, prescription_id)
        if prescription.status != ACTIVE:
            print(f"{prescription.id} is already stopped.")
            return
        sure = ask(f"Stop {prescription.id} ({prescription.medicine})? Type y to confirm")
        if sure.lower() != "y":
            print("Not stopped.")
            return
        reason = ask_optional_text("Reason (optional, press Enter to skip)", "Reason",
                                   NOTES_MAX_LENGTH)
        self.tracker.stop_prescription(self.user.id, prescription.id, reason)
        self.save(f"Stopped {prescription.id}.")


    def view_appointment(self):
        appointments = self.tracker.list_appointments(self.user.id)
        if len(appointments) == 0:
            print("You have no appointments yet. Choose 4 to book one.")
            return
        print("Your appointments:")
        for appointment in appointments:
            self.print_appointment(appointment)
        print()

        appointment_id = ask("Which appointment? Type its ID, like APT-0001")
        appointment = self.tracker.get_appointment(self.user.id, appointment_id)
        patient = self.tracker.get_patient(self.user.id, appointment.patient_id)
        print()
        print(f"{appointment.id}: {patient.name} ({patient.id})")
        print(f"  When: {describe_time(appointment.when)}")
        print(f"  Status: {appointment.status}")
        if appointment.reason != "":
            print(f"  Reason: {appointment.reason}")
        print(f"  Allergies: {describe_allergies(patient.allergies)}")

        prescriptions = self.tracker.prescriptions_for_appointment(self.user.id, appointment.id)
        print("Prescriptions:")
        if len(prescriptions) == 0:
            print("  None.")
        for prescription in prescriptions:
            line = (
                f"  {prescription.id}  {prescription.medicine} {prescription.dose}, "
                f"{prescription.frequency}, for {prescription.duration}  [{prescription.status}]"
            )
            print(line)

        recommendations = self.tracker.recommendations_for_appointment(
            self.user.id, appointment.id
        )
        print("Recommendations:")
        if len(recommendations) == 0:
            print("  None.")
        for recommendation in recommendations:
            print(f"  {recommendation.id}  {recommendation.text}")

def main():
    try:
        tracker = MediTrack.load(DATA_FILE)
    except MediTrackError as error:
        print(error)
        print("Fix or move the file, then try again. It has not been changed.")
        return 1

    try:
        app = TextApp(tracker, DATA_FILE)
        app.run()
    except (EOFError, KeyboardInterrupt):
        print("\nGoodbye.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
