"""MediTrack's core, shared by the text app (main.py) and the window app (gui.py).

- records.py: settings, errors, input checks and the record types
- tracker.py: the MediTrack class and its rules
- storage.py: the JSON data file and the medical history copies

Everything is also available straight from core, like
"from core import MediTrack, ValidationError".
"""

from . import records, storage, tracker
from .records import (
    FILE_VERSION,
    OLDEST_FILE_VERSION,
    PASSWORD_MIN_LENGTH,
    PASSWORD_MAX_LENGTH,
    EMAIL_MAX_LENGTH,
    HASH_ITERATIONS,
    SALT_BYTES,
    OLDEST_BIRTH_YEAR,
    MAX_ALLERGIES,
    TIME_FORMAT,
    REASON_MAX_LENGTH,
    BOOKED,
    COMPLETED,
    CANCELLED,
    STATUSES,
    EMAIL_PATTERN,
    PHONE_PATTERN,
    ACTIVE,
    STOPPED,
    PRESCRIPTION_STATUSES,
    NOTES_MAX_LENGTH,
    RECOMMENDATION_MAX_LENGTH,
    DOCUMENT_TYPES,
    DOCUMENT_MAX_BYTES,
    DOCUMENT_TITLE_MAX_LENGTH,
    DOCUMENTS_FOLDER,
    MediTrackError,
    ValidationError,
    NotFoundError,
    ConflictError,
    DataFileError,
    AuthenticationError,
    clean_text,
    parse_email,
    check_password,
    parse_date_of_birth,
    parse_phone,
    hash_password,
    check_allergies,
    parse_allergies,
    parse_appointment_time,
    to_datetime,
    parse_reason,
    appointment_time,
    parse_optional_text,
    parse_frequency,
    parse_duration,
    name_words,
    Professional,
    Account,
    Patient,
    Appointment,
    Prescription,
    Recommendation,
    MedicalDocument,
)
from .tracker import MediTrack
