"""Core logic for MediTrack, shared by the text app (main.py) and the GUI (gui.py)."""

import hashlib
import hmac
import json
import os
import re
import secrets
import shutil
import tempfile
from dataclasses import dataclass
from datetime import date, datetime

# ----- Settings -----

FILE_VERSION = 7
OLDEST_FILE_VERSION =  2 
PASSWORD_MIN_LENGTH = 10
PASSWORD_MAX_LENGTH = 128
EMAIL_MAX_LENGTH = 254
HASH_ITERATIONS = 600_000  
SALT_BYTES = 16 
OLDEST_BIRTH_YEAR = 1900
MAX_ALLERGIES = 20 
TIME_FORMAT = "%Y-%m-%d %H:%M"
REASON_MAX_LENGTH = 200

# An appointment's status is always one of these three.
BOOKED = "booked"
COMPLETED = "completed"
CANCELLED = "cancelled"
STATUSES = [BOOKED, COMPLETED, CANCELLED]


# removes spaces.and checks that the email looks like proper
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

# An optional + at the start, then 7 to 20 digits, spaces, dashes or brackets.
PHONE_PATTERN = re.compile(r"^\+?[0-9 ()-]{7,20}$")


# An appointment's status is always one of these three.
BOOKED = "booked"
COMPLETED = "completed"
CANCELLED = "cancelled"
STATUSES = [BOOKED, COMPLETED, CANCELLED]

# A prescription's status 
ACTIVE = "active"
STOPPED = "stopped"
PRESCRIPTION_STATUSES = [ACTIVE, STOPPED]

NOTES_MAX_LENGTH = 500
RECOMMENDATION_MAX_LENGTH = 1000

# Medical history documents. Each kind of file allowed, and the first bytes
# a real file of that kind starts with, so a renamed file is caught.
DOCUMENT_TYPES = {
    ".pdf": b"%PDF-",
    ".docx": b"PK\x03\x04",
    ".doc": b"\xd0\xcf\x11\xe0",
}
DOCUMENT_MAX_BYTES = 20 * 1024 * 1024  # 20 MB
DOCUMENT_TITLE_MAX_LENGTH = 100
# Copies of the documents are kept in this folder, next to the data file.
DOCUMENTS_FOLDER = "medical_history"


# ----- Errors -----
# The apps catch MediTrackError and show its message to the user.

# The base error for anything the user should be told about.
class MediTrackError(Exception):
    pass


# Something the user typed is missing or not valid.
class ValidationError(MediTrackError):
    pass


# A record that was asked for does not exist.
class NotFoundError(MediTrackError):
    pass


# The action clashes with something that already exists, like a used email.
class ConflictError(MediTrackError):
    pass


# The data file could not be read or written.
class DataFileError(MediTrackError):
    pass


# The email and password do not match an account.
class AuthenticationError(MediTrackError):
    pass


# ----- Checking input -----


# Tidies a piece of text: removes extra spaces at the start, end and middle.
def clean_text(value, label, max_length=100):
    text = " ".join(str(value).split())
    if text == "":
        raise ValidationError(f"{label} is required.")
    if len(text) > max_length:
        raise ValidationError(f"{label} must be {max_length} characters or fewer.")
    return text


# Checks an email looks valid and returns it in lower case, so that
def parse_email(value):
    email = str(value).strip().lower()
    if email == "":
        raise ValidationError("Email is required.")
    if len(email) > EMAIL_MAX_LENGTH or not EMAIL_PATTERN.match(email):
        raise ValidationError("Email must look like name@example.com.")
    return email


# Checks a password is between 10 and 128 characters and returns it unchanged.
def check_password(value):
    password = str(value)
    if len(password) < PASSWORD_MIN_LENGTH or len(password) > PASSWORD_MAX_LENGTH:
        raise ValidationError(
            f"Password must be {PASSWORD_MIN_LENGTH} to {PASSWORD_MAX_LENGTH} characters."
        )
    return password


# Checks a date of birth typed as year-month-day, like 1990-04-23, and returns
# it in that same form. It can't be in the future or before 1900.
# today is only passed in by the tests. Normally it is left out and the real
# date is used.
def parse_date_of_birth(value, today=None):
    if today is None:
        today = date.today()
    text = str(value).strip()
    if text == "":
        raise ValidationError("Date of birth is required.")
    try:
        born = datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError:
        raise ValidationError("Date of birth must look like 1990-04-23 (year-month-day).")
    if born > today:
        raise ValidationError("Date of birth can't be in the future.")
    if born.year < OLDEST_BIRTH_YEAR:
        raise ValidationError(f"Date of birth must be in {OLDEST_BIRTH_YEAR} or later.")
    return born.isoformat()


# Checks an optional phone number. An empty answer is allowed and gives "".
def parse_phone(value):
    phone = " ".join(str(value).split())
    if phone == "":
        return ""
    digits = re.sub(r"[^0-9]", "", phone)  
    if not PHONE_PATTERN.match(phone) or len(digits) < 7:
        raise ValidationError("Phone must be 7 to 20 digits, spaces or dashes, like 0123 456 7890.")
    return phone


# Turns a password and a salt into a hash, using PBKDF2-SHA256 from Python's
def hash_password(password, salt, iterations):
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)



# Checks a list of allergies and returns a tidy copy of it.
def check_allergies(values):
    if not isinstance(values, list):
        raise ValidationError("Allergies must be a list.")
    if len(values) > MAX_ALLERGIES:
        raise ValidationError(f"A patient can have at most {MAX_ALLERGIES} allergies.")
    allergies = []
    seen = [] 
    for value in values:
        allergy = clean_text(value, "Allergy")
        if allergy.lower() in seen:
            raise ValidationError(f"{allergy} is listed twice.")
        seen.append(allergy.lower())
        allergies.append(allergy)
    return allergies


# Turns typed text like "penicillin, peanuts" into a list of allergies.
def parse_allergies(text):
    text = str(text).strip()
    if text == "" or text.lower() == "none":
        return []
    pieces = []
    for piece in text.split(","):
        if piece.strip() != "":  
            pieces.append(piece)
    return check_allergies(pieces)

#Checks an appointment time typed as year-month-day hour:minute, 
# like 2026-11-30 14:30, and returns it in that same form. It can't be in the past.
def parse_appointment_time(value):
    text = " ".join(str(value).split())
    if text == "":
        raise ValidationError("Date and time are required.")
    try:
        when = datetime.strptime(text, TIME_FORMAT)
    except ValueError:
        raise ValidationError("Date and time must look like 2026-11-30 14:30.")
    return when.strftime(TIME_FORMAT)

def to_datetime(when):
    return datetime.strptime(when, TIME_FORMAT)

# Checks the optional reason for an appointment, like "Check-up".
def parse_reason(value):
    reason = " ".join(str(value).split())
    if len(reason) > REASON_MAX_LENGTH:
        raise ValidationError(f"Reason must be {REASON_MAX_LENGTH} characters or fewer.")
    return reason

def appointment_time(appointment):
    return appointment.when

def parse_optional_text(value, label, max_length):
    text = " ".join(str(value).split())
    if len(text) > max_length:
        raise ValidationError(f"{label} must be {max_length} characters or fewer.")
    return text


# Checks how often a medicine is taken. A number on its own, like "3",
# becomes "3 times daily". Anything else is kept as it was typed.
def parse_frequency(value):
    text = clean_text(value, "How often")
    if re.fullmatch(r"[0-9]{1,3}", text):
        return f"{text} time daily" if int(text) == 1 else f"{text} times daily"
    return text


# Checks how long a medicine is taken for. A number on its own, like "7",
# becomes "7 days". Anything else is kept as it was typed.
def parse_duration(value):
    text = clean_text(value, "How long")
    if re.fullmatch(r"[0-9]{1,3}", text):
        return f"{text} day" if int(text) == 1 else f"{text} days"
    return text


def name_words(text):
    words = []
    for word in re.split(r"[^a-z]+", str(text).lower()):
        if word.endswith("s"):
            word = word[:-1]
        if len(word) >= 4:
            words.append(word)
    return words


def appointment_time(appointment):
    return appointment.when
# ----- Records ----

# A medical professional. Every account belongs to one professional.
@dataclass
class Professional:
    id: str  # Like "PRO-0001".
    name: str
    specialty: str


# The sign-in details for one professional.
@dataclass
class Account:
    email: str
    professional_id: str
    salt: str
    password_hash: str
    iterations: int

    # Returns True if password is the right password for this account.

    def matches(self, password):
        salt = bytes.fromhex(self.salt)
        expected = bytes.fromhex(self.password_hash)
        actual = hash_password(password, salt, self.iterations)
        return hmac.compare_digest(actual, expected)
    
# A patient. Each patient belongs to the professional who added them, and
# only that professional can see them.
@dataclass
class Patient:
    id: str  
    professional_id: str  
    name: str
    date_of_birth: str  
    phone: str
    allergies: list


# An appointment between a professional and one of their patients.
@dataclass
class Appointment:
    id: str 
    professional_id: str
    patient_id: str
    when: str 
    reason: str
    status: str 

# A prescription for a patient, written by a professional at a completed appointment.
@dataclass
class Prescription:
    id: str  
    professional_id: str
    patient_id: str
    appointment_id: str  
    medicine: str 
    dose: str  
    frequency: str
    duration: str  
    notes: str 
    status: str  
    stopped_on: str 
    stop_reason: str 


# A recommendation for a patient, written by a professional at a completed appointment.
@dataclass
class Recommendation:
    id: str 
    professional_id: str
    patient_id: str
    appointment_id: str
    text: str


# A medical history document (like a PDF from another hospital) for a patient.
# The file itself is copied to medical_history/<id><extension>, like
# medical_history/DOC-0001.pdf, next to the data file.
@dataclass
class MedicalDocument:
    id: str
    professional_id: str
    patient_id: str
    title: str  # like "Discharge letter, March 2024"
    file_name: str  # the name the file had when it was added
    added_on: str  # year-month-day

    # Where the copy is kept, relative to the data file's folder. It is
    # always worked out from the ID, never read from the data file.
    def stored_as(self):
        extension = os.path.splitext(self.file_name)[1].lower()
        return os.path.join(DOCUMENTS_FOLDER, f"{self.id}{extension}")

# ----- The tracker -----


# MediTrack holds every professional and account, and the rules for them.
class MediTrack:

    # Starts with no records. 
    def __init__(self):
        self.professionals = {}
        self.accounts = {}
        self.patients = {}
        self.appointments = {}
        self.prescriptions = {}
        self.recommendations = {}
        self.documents = {}
        self.last_professional_number = 0
        self.last_patient_number = 0
        self.last_appointment_number = 0
        self.last_prescription_number = 0
        self.last_recommendation_number = 0
        self.last_document_number = 0

    # Finds a professional by ID
    def get_professional(self, professional_id):
        key = str(professional_id).strip().upper()
        if key not in self.professionals:
            raise NotFoundError(f"Professional '{professional_id}' was not found.")
        return self.professionals[key]

    # Makes the next professional ID: PRO-0001, then PRO-0002, and so on.
    def new_professional_id(self):
        self.last_professional_number = self.last_professional_number + 1
        return f"PRO-{self.last_professional_number:04d}"

    # Checks an email is valid and that no account uses it yet.
    def check_email_available(self, email):
        clean_email = parse_email(email)
        if clean_email in self.accounts:
            raise ConflictError("An account with that email already exists.")
        return clean_email

    # Signs up a new professional and returns them.
    def create_account(self, name, specialty, email, password):
        clean_name = clean_text(name, "Name")
        clean_specialty = clean_text(specialty, "Specialty")
        clean_email = self.check_email_available(email)
        clean_password = check_password(password)

        professional = Professional(self.new_professional_id(), clean_name, clean_specialty)
        self.professionals[professional.id] = professional

        salt = secrets.token_bytes(SALT_BYTES)
        password_hash = hash_password(clean_password, salt, HASH_ITERATIONS)
        account = Account(
            clean_email, professional.id, salt.hex(), password_hash.hex(), HASH_ITERATIONS
        )
        self.accounts[clean_email] = account
        return professional

    # Signs in: returns the professional if the email and password match.
    def sign_in(self, email, password):
        clean_email = str(email).strip().lower()
        if clean_email not in self.accounts:
            hash_password(str(password), bytes(SALT_BYTES), HASH_ITERATIONS)
            raise AuthenticationError("Email or password is incorrect.")
        account = self.accounts[clean_email]
        if not account.matches(str(password)):
            raise AuthenticationError("Email or password is incorrect.")
        return self.get_professional(account.professional_id)
    

    # ----- Patients -----

    # Makes the next patient ID: PAT-0001, then PAT-0002, and so on.
    def new_patient_id(self):
        self.last_patient_number = self.last_patient_number + 1
        return f"PAT-{self.last_patient_number:04d}"
    
    # Raises ConflictError if this professional already has a patient with the
    # same name and date of birth.
    def check_patient_is_new(self, professional_id, name, date_of_birth, skip_id=None):
        for patient in self.patients.values():
            if patient.id == skip_id:
                continue
            same_professional = patient.professional_id == professional_id
            same_name = patient.name.lower() == name.lower()
            same_birthday = patient.date_of_birth == date_of_birth
            if same_professional and same_name and same_birthday:
                raise ConflictError(
                    f"You already have {patient.name}, born {date_of_birth} ({patient.id})."
                )
            
    # Adds a patient for the signed-in professional and returns the patient.
    # Every value is checked first, so a rejected patient never uses up an ID.
    def add_patient(self, professional_id, name, date_of_birth, phone="", allergies=None):
        if allergies is None:
            allergies = []
        professional = self.get_professional(professional_id)
        clean_name = clean_text(name, "Name")
        clean_date = parse_date_of_birth(date_of_birth)
        clean_phone = parse_phone(phone)
        clean_allergies = check_allergies(allergies)
        self.check_patient_is_new(professional.id, clean_name, clean_date)

        patient = Patient(
            self.new_patient_id(), professional.id, clean_name, clean_date,
            clean_phone, clean_allergies,
        )
        self.patients[patient.id] = patient
        return patient
    
    # Finds one of this professional's patients by ID
    def get_patient(self, professional_id, patient_id):
        professional = self.get_professional(professional_id)
        key = str(patient_id).strip().upper()
        if key not in self.patients:
            raise NotFoundError(f"You have no patient '{patient_id}'.")
        patient = self.patients[key]
        if patient.professional_id != professional.id:
            raise NotFoundError(f"You have no patient '{patient_id}'.")
        return patient
    
    # Changes a patient's details and returns the patient.
    def edit_patient(self, professional_id, patient_id, name, date_of_birth, phone, allergies):
            patient = self.get_patient(professional_id, patient_id)
            clean_name = clean_text(name, "Name")
            clean_date = parse_date_of_birth(date_of_birth)
            clean_phone = parse_phone(phone)
            clean_allergies = check_allergies(allergies)
            self.check_patient_is_new(patient.professional_id, clean_name, clean_date, patient.id)

            patient.name = clean_name
            patient.date_of_birth = clean_date
            patient.phone = clean_phone
            patient.allergies = clean_allergies
            return patient
    
    # Returns a list of this professional's patients, in the order they were
    # added. Other professionals' patients are left out.
    def list_patients(self, professional_id):
        professional = self.get_professional(professional_id)
        result = []
        for patient in self.patients.values():
            if patient.professional_id == professional.id:
                result.append(patient)
        return result

    # Returns this professional's patients whose name or ID contains the
    # search text, ignoring capitals and extra spaces. So "ada", "OBI" and
    # "pat-0001" all find Ada Obi (PAT-0001). Empty text returns everyone.
    def search_patients(self, professional_id, text):
        search = " ".join(str(text).split()).lower()
        result = []
        for patient in self.list_patients(professional_id):
            if search in patient.name.lower() or search in patient.id.lower():
                result.append(patient)
        return result

    # ----- Appointments -----

    # Makes the next appointment ID.
    def new_appointment_id(self):
        self.last_appointment_number = self.last_appointment_number + 1
        return f"APT-{self.last_appointment_number:04d}"
    
    def check_time_is_free(self, professional_id, when):
        for appointment in self.appointments.values():
            same_professional = appointment.professional_id == professional_id
            same_time = appointment.when == when
            if same_professional and same_time and appointment.status == BOOKED:
                raise ConflictError(f"You already have {appointment.id} booked at {when}.")

    def book_appointment(self, professional_id, patient_id, when, reason="", now=None):
        if now is None:
            now = datetime.now()
        patient = self.get_patient(professional_id, patient_id)
        clean_when = parse_appointment_time(when)
        clean_reason = parse_reason(reason)
        if to_datetime(clean_when) <= now:
            raise ValidationError("The appointment must be in the future.")
        self.check_time_is_free(patient.professional_id, clean_when)

        appointment = Appointment(
            self.new_appointment_id(), patient.professional_id, patient.id,
            clean_when, clean_reason, BOOKED,
        )
        self.appointments[appointment.id] = appointment
        return appointment
    

    def get_appointment(self, professional_id, appointment_id):
        professional = self.get_professional(professional_id)
        key = str(appointment_id).strip().upper()
        if key not in self.appointments:
            raise NotFoundError(f"You have no appointment '{appointment_id}'.")
        appointment = self.appointments[key]
        if appointment.professional_id != professional.id:
            raise NotFoundError(f"You have no appointment '{appointment_id}'.")
        return appointment   

    def list_appointments(self, professional_id):
        professional = self.get_professional(professional_id)
        result = []
        for appointment in self.appointments.values():
            if appointment.professional_id == professional.id:
                result.append(appointment)
        return sorted(result, key=appointment_time)
    

    def next_appointment(self, professional_id, now=None):
        if now is None:
            now = datetime.now()
        for appointment in self.list_appointments(professional_id):
            if appointment.status == BOOKED and to_datetime(appointment.when) > now:
                return appointment  
        return None
    

    def cancel_appointment(self, professional_id, appointment_id):
        appointment = self.get_appointment(professional_id, appointment_id)
        if appointment.status != BOOKED:
            raise ConflictError(f"{appointment.id} is {appointment.status}, so it can't be cancelled.")
        appointment.status = CANCELLED
        return appointment


    def complete_appointment(self, professional_id, appointment_id, now=None):
        if now is None:
            now = datetime.now()
        appointment = self.get_appointment(professional_id, appointment_id)
        if appointment.status != BOOKED:
            raise ConflictError(f"{appointment.id} is {appointment.status}, so it can't be completed.")
        if to_datetime(appointment.when) > now:
            raise ValidationError(f"{appointment.id} hasn't started yet, so it can't be completed.")
        appointment.status = COMPLETED
        return appointment
    


    # ----- Prescriptions and recommendations -----

    # Makes the next prescription ID: RX-0001.
    def new_prescription_id(self):
        self.last_prescription_number = self.last_prescription_number + 1
        return f"RX-{self.last_prescription_number:04d}"

    # Makes the next recommendation ID.
    def new_recommendation_id(self):
        self.last_recommendation_number = self.last_recommendation_number + 1
        return f"REC-{self.last_recommendation_number:04d}"

    # Finds one of this professional's appointments
    def get_completed_appointment(self, professional_id, appointment_id):
        appointment = self.get_appointment(professional_id, appointment_id)
        if appointment.status != COMPLETED:
            raise ValidationError(
                f"{appointment.id} is {appointment.status}. Prescriptions and "
                "recommendations can only be added to completed appointments."
            )
        return appointment

    # Returns a list of the patient's allergies that look like this medicine
    def allergy_matches(self, patient, medicine):
        medicine_text = str(medicine).strip().lower()
        medicine_words = name_words(medicine)
        matches = []
        if medicine_text == "":
            return matches
        for allergy in patient.allergies:
            if allergy.lower() in medicine_text:
                matches.append(allergy)
                continue
            for word in name_words(allergy):
                if word in medicine_words:
                    matches.append(allergy)
                    break
        return matches

    # Adds a prescription to a completed appointment and returns it
    def add_prescription(self, professional_id, appointment_id, medicine, dose, frequency,
                         duration, notes="", allow_allergy=False):
        appointment = self.get_completed_appointment(professional_id, appointment_id)
        patient = self.get_patient(professional_id, appointment.patient_id)
        clean_medicine = clean_text(medicine, "Medicine")
        clean_dose = clean_text(dose, "Dose")
        clean_frequency = parse_frequency(frequency)
        clean_duration = parse_duration(duration)
        clean_notes = parse_optional_text(notes, "Notes", NOTES_MAX_LENGTH)
        matches = self.allergy_matches(patient, clean_medicine)
        if len(matches) > 0 and not allow_allergy:
            raise ConflictError(
                f"{patient.name} is allergic to {', '.join(matches)}. "
                "The prescription was not added."
            )

        prescription = Prescription(
            self.new_prescription_id(), appointment.professional_id, patient.id,
            appointment.id, clean_medicine, clean_dose, clean_frequency, clean_duration,
            clean_notes, ACTIVE, "", "",
        )
        self.prescriptions[prescription.id] = prescription
        return prescription

    # Finds one of this professional's prescriptions by ID
    def get_prescription(self, professional_id, prescription_id):
        professional = self.get_professional(professional_id)
        key = str(prescription_id).strip().upper()
        if key not in self.prescriptions:
            raise NotFoundError(f"You have no prescription '{prescription_id}'.")
        prescription = self.prescriptions[key]
        if prescription.professional_id != professional.id:
            raise NotFoundError(f"You have no prescription '{prescription_id}'.")
        return prescription

    # Returns a list of this professional's prescriptions, in the order they were added.
    def list_prescriptions(self, professional_id, patient_id=None):
        professional = self.get_professional(professional_id)
        if patient_id is not None:
            patient_id = self.get_patient(professional.id, patient_id).id
        active = []
        stopped = []
        for prescription in self.prescriptions.values():
            if prescription.professional_id != professional.id:
                continue
            if patient_id is not None and prescription.patient_id != patient_id:
                continue
            if prescription.status == ACTIVE:
                active.append(prescription)
            else:
                stopped.append(prescription)
        return active + stopped

    # Returns a list of the prescriptions given at one appointment.
    def prescriptions_for_appointment(self, professional_id, appointment_id):
        appointment = self.get_appointment(professional_id, appointment_id)
        result = []
        for prescription in self.prescriptions.values():
            if prescription.appointment_id == appointment.id:
                result.append(prescription)
        return result

    # Stops a prescription and returns it. The reason is optional.
    def stop_prescription(self, professional_id, prescription_id, reason="", today=None):
        if today is None:
            today = date.today()
        prescription = self.get_prescription(professional_id, prescription_id)
        clean_reason = parse_optional_text(reason, "Reason", NOTES_MAX_LENGTH)
        if prescription.status != ACTIVE:
            raise ConflictError(f"{prescription.id} is already stopped.")
        prescription.status = STOPPED
        prescription.stopped_on = today.isoformat()
        prescription.stop_reason = clean_reason
        return prescription

    # Adds a recommendation to a completed appointment and returns it.
    def add_recommendation(self, professional_id, appointment_id, text):
        appointment = self.get_completed_appointment(professional_id, appointment_id)
        clean = clean_text(text, "Recommendation", RECOMMENDATION_MAX_LENGTH)
        recommendation = Recommendation(
            self.new_recommendation_id(), appointment.professional_id,
            appointment.patient_id, appointment.id, clean,
        )
        self.recommendations[recommendation.id] = recommendation
        return recommendation

    # Returns a list of the recommendations given at one appointment.
    def recommendations_for_appointment(self, professional_id, appointment_id):
        appointment = self.get_appointment(professional_id, appointment_id)
        result = []
        for recommendation in self.recommendations.values():
            if recommendation.appointment_id == appointment.id:
                result.append(recommendation)
        return result

    # ----- Medical history documents -----

    # Checks a file can be added as medical history: it exists, is one of
    # the allowed kinds (and really is, not just renamed), is not empty and
    # is not too big. Returns its extension, like ".pdf".
    def check_document_file(self, source_path):
        if str(source_path).strip() == "":
            raise ValidationError("Choose a file first.")
        if not os.path.isfile(source_path):
            raise ValidationError("That file could not be found.")
        extension = os.path.splitext(source_path)[1].lower()
        if extension not in DOCUMENT_TYPES:
            raise ValidationError("Only PDF and Word documents (.pdf, .doc, .docx) can be added.")
        size = os.path.getsize(source_path)
        if size == 0:
            raise ValidationError("That file is empty.")
        if size > DOCUMENT_MAX_BYTES:
            limit = DOCUMENT_MAX_BYTES // (1024 * 1024)
            raise ValidationError(f"That file is too big. The limit is {limit} MB.")
        try:
            with open(source_path, "rb") as file:
                start = file.read(len(DOCUMENT_TYPES[extension]))
        except OSError as error:
            raise ValidationError(f"That file could not be read: {error}") from error
        if start != DOCUMENT_TYPES[extension]:
            raise ValidationError(
                f"That file doesn't look like a real {extension[1:].upper()} file."
            )
        return extension

    # Copies a file into the medical_history folder (inside data_folder,
    # the folder that holds the data file) and adds it to the patient's
    # medical history. The title is optional; without one, the file's name
    # is used. Returns the new MedicalDocument.
    def add_medical_document(self, professional_id, patient_id, source_path, title,
                             data_folder, today=None):
        if today is None:
            today = date.today()
        patient = self.get_patient(professional_id, patient_id)
        self.check_document_file(source_path)
        file_name = os.path.basename(source_path)
        clean_title = parse_optional_text(title, "Title", DOCUMENT_TITLE_MAX_LENGTH)
        if clean_title == "":
            clean_title = os.path.splitext(file_name)[0][:DOCUMENT_TITLE_MAX_LENGTH]

        document = MedicalDocument(
            f"DOC-{self.last_document_number + 1:04d}", patient.professional_id,
            patient.id, clean_title, file_name, today.isoformat(),
        )
        copy_path = os.path.join(data_folder, document.stored_as())
        try:
            # Only the computer's user can open the folder and the copies.
            os.makedirs(os.path.dirname(copy_path), mode=0o700, exist_ok=True)
            shutil.copyfile(source_path, copy_path)
            os.chmod(copy_path, 0o600)
        except OSError as error:
            raise DataFileError(f"Could not copy the file: {error}") from error

        self.last_document_number = self.last_document_number + 1
        self.documents[document.id] = document
        return document

    # Finds one of this professional's documents by ID.
    def get_medical_document(self, professional_id, document_id):
        professional = self.get_professional(professional_id)
        key = str(document_id).strip().upper()
        if key not in self.documents or self.documents[key].professional_id != professional.id:
            raise NotFoundError(f"You have no document '{document_id}'.")
        return self.documents[key]

    # Returns a list of one patient's documents, in the order they were added.
    def list_medical_documents(self, professional_id, patient_id):
        patient = self.get_patient(professional_id, patient_id)
        result = []
        for document in self.documents.values():
            if document.patient_id == patient.id:
                result.append(document)
        return result

    # Returns the full path of a document's copy, or raises NotFoundError
    # if the copy has been moved or deleted.
    def medical_document_path(self, professional_id, document_id, data_folder):
        document = self.get_medical_document(professional_id, document_id)
        path = os.path.join(data_folder, document.stored_as())
        if not os.path.isfile(path):
            raise NotFoundError(
                f"The file for {document.id} is missing. It should be at {path}."
            )
        return path


    # ----- Saving and loading -----

    # Saves every professional and account to the JSON file at path.
    def save(self, path):
        professionals = []
        for professional in self.professionals.values():
            professionals.append(vars(professional))
        accounts = []
        for account in self.accounts.values():
            accounts.append(vars(account))
        patients = []
        for patient in self.patients.values():
            patients.append(vars(patient))
        appointments = []
        for appointment in self.appointments.values():
            appointments.append(vars(appointment))
        prescriptions = []
        for prescription in self.prescriptions.values():
            prescriptions.append(vars(prescription))
        recommendations = []
        for recommendation in self.recommendations.values():
            recommendations.append(vars(recommendation))
        documents = []
        for document in self.documents.values():
            documents.append(vars(document))
        data = {
            "version": FILE_VERSION,
            "professionals": professionals,
            "accounts": accounts,
            "patients": patients,
            "appointments": appointments,
            "prescriptions": prescriptions,
            "recommendations": recommendations,
            "medical_documents": documents,
        }

        folder = os.path.dirname(os.path.abspath(path))
        temp_path = None
        try:
            os.makedirs(folder, exist_ok=True)
            # mkstemp makes a file only its owner can read and write.
            handle, temp_path = tempfile.mkstemp(dir=folder, suffix=".tmp")
            with os.fdopen(handle, "w", encoding="utf-8") as file:
                json.dump(data, file, indent=2)
            os.replace(temp_path, path)
        except OSError as error:
            if temp_path is not None and os.path.exists(temp_path):
                os.remove(temp_path)
            raise DataFileError(f"Could not save '{path}': {error}") from error

    # Loads a tracker from the JSON file at path and returns it.
    @classmethod
    def load(cls, path):
        if not os.path.exists(path):
            return cls()
        try:
            with open(path, encoding="utf-8") as file:
                data = json.load(file)
            return cls.from_data(data)
        except (OSError, ValueError, KeyError, TypeError, AttributeError, MediTrackError) as error:
            raise DataFileError(f"Could not load '{path}': {error}") from error

    # Builds a tracker from the data read out of the JSON file.
    @classmethod
    def from_data(cls, data):
        version = data["version"]
        if version < OLDEST_FILE_VERSION or version > FILE_VERSION:
            raise ValidationError(f"unsupported file version {version}")
        tracker = cls()
        for item in data["professionals"]:
            tracker.load_professional(item)
        for item in data["accounts"]:
            tracker.load_account(item)
        if version >= 3:
            for item in data["patients"]:
                tracker.load_patient(item, version)
        if version >= 5:
            for item in data["appointments"]:
                tracker.load_appointment(item)
        if version >= 6:
            for item in data["prescriptions"]:
                tracker.load_prescription(item)
            for item in data["recommendations"]:
                tracker.load_recommendation(item)
        if version >= 7:
            for item in data["medical_documents"]:
                tracker.load_medical_document(item)
        return tracker

    # Checks one professional from the file and adds it.
    def load_professional(self, item):
        professional_id = str(item["id"])
        prefix, _, number = professional_id.partition("-")
        if prefix != "PRO" or not number.isdigit():
            raise ValidationError(f"unexpected ID '{professional_id}'")
        if professional_id in self.professionals:
            raise ValidationError(f"duplicate ID '{professional_id}'")
        professional = Professional(
            professional_id,
            clean_text(item["name"], "Name"),
            clean_text(item["specialty"], "Specialty"),
        )
        self.professionals[professional_id] = professional
        if int(number) > self.last_professional_number:
            self.last_professional_number = int(number)

    # Checks one account from the file and adds it
    def load_account(self, item):
        email = parse_email(item["email"])
        professional = self.get_professional(item["professional_id"])
        salt = bytes.fromhex(item["salt"]).hex()
        password_hash = bytes.fromhex(item["password_hash"]).hex()
        iterations = int(item["iterations"])
        if iterations < 1:
            raise ValidationError("iterations must be at least 1")
        if email in self.accounts:
            raise ValidationError(f"duplicate account email '{email}'")
        for account in self.accounts.values():
            if account.professional_id == professional.id:
                raise ValidationError(f"{professional.id} has more than one account")
        self.accounts[email] = Account(email, professional.id, salt, password_hash, iterations)

    # Checks one patient from the file and adds it.
    def load_patient(self, item, version):
        patient_id = str(item["id"])
        prefix, _, number = patient_id.partition("-")
        if prefix != "PAT" or not number.isdigit():
            raise ValidationError(f"unexpected ID '{patient_id}'")
        if patient_id in self.patients:
            raise ValidationError(f"duplicate ID '{patient_id}'")
        professional = self.get_professional(item["professional_id"])
        name = clean_text(item["name"], "Name")
        date_of_birth = parse_date_of_birth(item["date_of_birth"])
        phone = parse_phone(item["phone"])
        if version >= 4:
            allergies = check_allergies(item["allergies"])
        else:
            allergies = []
        self.check_patient_is_new(professional.id, name, date_of_birth)
        self.patients[patient_id] = Patient(
            patient_id, professional.id, name, date_of_birth, phone, allergies
        )
        if int(number) > self.last_patient_number:
            self.last_patient_number = int(number)

    # Checks one appointment from the file and adds it.
    def load_appointment(self, item):
        appointment_id = str(item["id"])
        prefix, _, number = appointment_id.partition("-")
        if prefix != "APT" or not number.isdigit():
            raise ValidationError(f"unexpected ID '{appointment_id}'")
        if appointment_id in self.appointments:
            raise ValidationError(f"duplicate ID '{appointment_id}'")
        patient = self.get_patient(item["professional_id"], item["patient_id"])
        when = parse_appointment_time(item["when"])
        reason = parse_reason(item["reason"])
        status = str(item["status"])
        if status not in STATUSES:
            raise ValidationError(f"unknown status '{status}'")
        if status == BOOKED:
            self.check_time_is_free(patient.professional_id, when)
        self.appointments[appointment_id] = Appointment(
            appointment_id, patient.professional_id, patient.id, when, reason, status
        )
        if int(number) > self.last_appointment_number:
            self.last_appointment_number = int(number)


    # A prescription for a patient, written by a professional at a completed appointment.
    def load_prescription(self, item):
        prescription_id = str(item["id"])
        prefix, _, number = prescription_id.partition("-")
        if prefix != "RX" or not number.isdigit():
            raise ValidationError(f"unexpected ID '{prescription_id}'")
        if prescription_id in self.prescriptions:
            raise ValidationError(f"duplicate ID '{prescription_id}'")
        appointment = self.get_completed_appointment(
            item["professional_id"], item["appointment_id"]
        )
        if item["patient_id"] != appointment.patient_id:
            raise ValidationError(f"{prescription_id} has the wrong patient")
        status = str(item["status"])
        if status not in PRESCRIPTION_STATUSES:
            raise ValidationError(f"unknown status '{status}'")
        if status == STOPPED:
            stopped_on = datetime.strptime(str(item["stopped_on"]), "%Y-%m-%d").date().isoformat()
        else:
            stopped_on = ""
            if item["stopped_on"] != "" or item["stop_reason"] != "":
                raise ValidationError(f"{prescription_id} is active but has a stop date or reason")
        prescription = Prescription(
            prescription_id,
            appointment.professional_id,
            appointment.patient_id,
            appointment.id,
            clean_text(item["medicine"], "Medicine"),
            clean_text(item["dose"], "Dose"),
            parse_frequency(item["frequency"]),
            parse_duration(item["duration"]),
            parse_optional_text(item["notes"], "Notes", NOTES_MAX_LENGTH),
            status,
            stopped_on,
            parse_optional_text(item["stop_reason"], "Reason", NOTES_MAX_LENGTH),
        )
        self.prescriptions[prescription_id] = prescription
        if int(number) > self.last_prescription_number:
            self.last_prescription_number = int(number)



    # A recommendation for a patient, written by a professional at a completed appointment.
    def load_recommendation(self, item):
        recommendation_id = str(item["id"])
        prefix, _, number = recommendation_id.partition("-")
        if prefix != "REC" or not number.isdigit():
            raise ValidationError(f"unexpected ID '{recommendation_id}'")
        if recommendation_id in self.recommendations:
            raise ValidationError(f"duplicate ID '{recommendation_id}'")
        appointment = self.get_completed_appointment(
            item["professional_id"], item["appointment_id"]
        )
        if item["patient_id"] != appointment.patient_id:
            raise ValidationError(f"{recommendation_id} has the wrong patient")
        text = clean_text(item["text"], "Recommendation", RECOMMENDATION_MAX_LENGTH)
        self.recommendations[recommendation_id] = Recommendation(
            recommendation_id, appointment.professional_id, appointment.patient_id,
            appointment.id, text,
        )
        if int(number) > self.last_recommendation_number:
            self.last_recommendation_number = int(number)

    # Checks one medical history document from the file and adds it. Only
    # the record is checked here; a missing copy is reported when opened.
    def load_medical_document(self, item):
        document_id = str(item["id"])
        prefix, _, number = document_id.partition("-")
        if prefix != "DOC" or not number.isdigit():
            raise ValidationError(f"unexpected ID '{document_id}'")
        if document_id in self.documents:
            raise ValidationError(f"duplicate ID '{document_id}'")
        patient = self.get_patient(item["professional_id"], item["patient_id"])
        file_name = os.path.basename(str(item["file_name"]))
        if os.path.splitext(file_name)[1].lower() not in DOCUMENT_TYPES:
            raise ValidationError(f"{document_id} has an unsupported file '{file_name}'")
        added_on = datetime.strptime(str(item["added_on"]), "%Y-%m-%d").date().isoformat()
        self.documents[document_id] = MedicalDocument(
            document_id, patient.professional_id, patient.id,
            clean_text(item["title"], "Title", DOCUMENT_TITLE_MAX_LENGTH),
            file_name, added_on,
        )
        if int(number) > self.last_document_number:
            self.last_document_number = int(number)
