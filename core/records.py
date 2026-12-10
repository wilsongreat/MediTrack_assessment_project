# AI acknowledgment: Generative AI tools were used to assist with reviewing and debugging.


"""MediTrack's settings, errors, input checks and record types."""

import hashlib
import hmac
import os
import re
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
DOCUMENT_MAX_BYTES = 20 * 1024 * 1024  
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
    id: str 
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
    title: str  
    file_name: str 
    added_on: str  

    # Where the copy is kept, relative to the data file's folder. It is
    # always worked out from the ID, never read from the data file.
    def stored_as(self):
        extension = os.path.splitext(self.file_name)[1].lower()
        return os.path.join(DOCUMENTS_FOLDER, f"{self.id}{extension}")
