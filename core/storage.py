# AI acknowledgment: Generative AI tools were used to assist with reviewing and debugging.


"""Saving MediTrack to its JSON data file, loading it back, and copying
medical history documents in next to it."""

import json
import os
import shutil
import tempfile
from datetime import datetime

from .records import (
    BOOKED,
    DOCUMENT_MAX_BYTES,
    DOCUMENT_TITLE_MAX_LENGTH,
    DOCUMENT_TYPES,
    FILE_VERSION,
    NOTES_MAX_LENGTH,
    OLDEST_FILE_VERSION,
    PRESCRIPTION_STATUSES,
    RECOMMENDATION_MAX_LENGTH,
    STATUSES,
    STOPPED,
    Account,
    Appointment,
    DataFileError,
    MediTrackError,
    MedicalDocument,
    Patient,
    Prescription,
    Professional,
    Recommendation,
    ValidationError,
    check_allergies,
    clean_text,
    parse_appointment_time,
    parse_date_of_birth,
    parse_duration,
    parse_email,
    parse_frequency,
    parse_optional_text,
    parse_phone,
    parse_reason,
)


# ----- Medical history documents -----

# Checks a file can be added as medical history: it exists, is one of
# the allowed kinds (and really is, not just renamed), is not empty and
# is not too big. Returns its extension, like ".pdf".
def check_document_file(source_path):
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


# Copies a medical history document to copy_path, making its folder if
# needed. Only the computer's user can open the folder and the copies.
def copy_document(source_path, copy_path):
    try:
        os.makedirs(os.path.dirname(copy_path), mode=0o700, exist_ok=True)
        shutil.copyfile(source_path, copy_path)
        os.chmod(copy_path, 0o600)
    except OSError as error:
        raise DataFileError(f"Could not copy the file: {error}") from error


# ----- Saving and loading -----

# Saves every record in the tracker to the JSON file at path.
def save(tracker, path):
    professionals = []
    for professional in tracker.professionals.values():
        professionals.append(vars(professional))
    accounts = []
    for account in tracker.accounts.values():
        accounts.append(vars(account))
    patients = []
    for patient in tracker.patients.values():
        patients.append(vars(patient))
    appointments = []
    for appointment in tracker.appointments.values():
        appointments.append(vars(appointment))
    prescriptions = []
    for prescription in tracker.prescriptions.values():
        prescriptions.append(vars(prescription))
    recommendations = []
    for recommendation in tracker.recommendations.values():
        recommendations.append(vars(recommendation))
    documents = []
    for document in tracker.documents.values():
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
# tracker_class is MediTrack; it is passed in so this file needs no import of it.
def load(tracker_class, path):
    if not os.path.exists(path):
        return tracker_class()
    try:
        with open(path, encoding="utf-8") as file:
            data = json.load(file)
        return from_data(tracker_class, data)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, MediTrackError) as error:
        raise DataFileError(f"Could not load '{path}': {error}") from error

# Builds a tracker from the data read out of the JSON file.
def from_data(tracker_class, data):
    version = data["version"]
    if version < OLDEST_FILE_VERSION or version > FILE_VERSION:
        raise ValidationError(f"unsupported file version {version}")
    tracker = tracker_class()
    for item in data["professionals"]:
        load_professional(tracker, item)
    for item in data["accounts"]:
        load_account(tracker, item)
    if version >= 3:
        for item in data["patients"]:
            load_patient(tracker, item, version)
    if version >= 5:
        for item in data["appointments"]:
            load_appointment(tracker, item)
    if version >= 6:
        for item in data["prescriptions"]:
            load_prescription(tracker, item)
        for item in data["recommendations"]:
            load_recommendation(tracker, item)
    if version >= 7:
        for item in data["medical_documents"]:
            load_medical_document(tracker, item)
    return tracker

# Checks one professional from the file and adds it.
def load_professional(tracker, item):
    professional_id = str(item["id"])
    prefix, _, number = professional_id.partition("-")
    if prefix != "PRO" or not number.isdigit():
        raise ValidationError(f"unexpected ID '{professional_id}'")
    if professional_id in tracker.professionals:
        raise ValidationError(f"duplicate ID '{professional_id}'")
    professional = Professional(
        professional_id,
        clean_text(item["name"], "Name"),
        clean_text(item["specialty"], "Specialty"),
    )
    tracker.professionals[professional_id] = professional
    if int(number) > tracker.last_professional_number:
        tracker.last_professional_number = int(number)

# Checks one account from the file and adds it
def load_account(tracker, item):
    email = parse_email(item["email"])
    professional = tracker.get_professional(item["professional_id"])
    salt = bytes.fromhex(item["salt"]).hex()
    password_hash = bytes.fromhex(item["password_hash"]).hex()
    iterations = int(item["iterations"])
    if iterations < 1:
        raise ValidationError("iterations must be at least 1")
    if email in tracker.accounts:
        raise ValidationError(f"duplicate account email '{email}'")
    for account in tracker.accounts.values():
        if account.professional_id == professional.id:
            raise ValidationError(f"{professional.id} has more than one account")
    tracker.accounts[email] = Account(email, professional.id, salt, password_hash, iterations)

# Checks one patient from the file and adds it.
def load_patient(tracker, item, version):
    patient_id = str(item["id"])
    prefix, _, number = patient_id.partition("-")
    if prefix != "PAT" or not number.isdigit():
        raise ValidationError(f"unexpected ID '{patient_id}'")
    if patient_id in tracker.patients:
        raise ValidationError(f"duplicate ID '{patient_id}'")
    professional = tracker.get_professional(item["professional_id"])
    name = clean_text(item["name"], "Name")
    date_of_birth = parse_date_of_birth(item["date_of_birth"])
    phone = parse_phone(item["phone"])
    if version >= 4:
        allergies = check_allergies(item["allergies"])
    else:
        allergies = []
    tracker.check_patient_is_new(professional.id, name, date_of_birth)
    tracker.patients[patient_id] = Patient(
        patient_id, professional.id, name, date_of_birth, phone, allergies
    )
    if int(number) > tracker.last_patient_number:
        tracker.last_patient_number = int(number)

# Checks one appointment from the file and adds it.
def load_appointment(tracker, item):
    appointment_id = str(item["id"])
    prefix, _, number = appointment_id.partition("-")
    if prefix != "APT" or not number.isdigit():
        raise ValidationError(f"unexpected ID '{appointment_id}'")
    if appointment_id in tracker.appointments:
        raise ValidationError(f"duplicate ID '{appointment_id}'")
    patient = tracker.get_patient(item["professional_id"], item["patient_id"])
    when = parse_appointment_time(item["when"])
    reason = parse_reason(item["reason"])
    status = str(item["status"])
    if status not in STATUSES:
        raise ValidationError(f"unknown status '{status}'")
    if status == BOOKED:
        tracker.check_time_is_free(patient.professional_id, when)
    tracker.appointments[appointment_id] = Appointment(
        appointment_id, patient.professional_id, patient.id, when, reason, status
    )
    if int(number) > tracker.last_appointment_number:
        tracker.last_appointment_number = int(number)


# A prescription for a patient, written by a professional at a completed appointment.
def load_prescription(tracker, item):
    prescription_id = str(item["id"])
    prefix, _, number = prescription_id.partition("-")
    if prefix != "RX" or not number.isdigit():
        raise ValidationError(f"unexpected ID '{prescription_id}'")
    if prescription_id in tracker.prescriptions:
        raise ValidationError(f"duplicate ID '{prescription_id}'")
    appointment = tracker.get_completed_appointment(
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
    tracker.prescriptions[prescription_id] = prescription
    if int(number) > tracker.last_prescription_number:
        tracker.last_prescription_number = int(number)



# A recommendation for a patient, written by a professional at a completed appointment.
def load_recommendation(tracker, item):
    recommendation_id = str(item["id"])
    prefix, _, number = recommendation_id.partition("-")
    if prefix != "REC" or not number.isdigit():
        raise ValidationError(f"unexpected ID '{recommendation_id}'")
    if recommendation_id in tracker.recommendations:
        raise ValidationError(f"duplicate ID '{recommendation_id}'")
    appointment = tracker.get_completed_appointment(
        item["professional_id"], item["appointment_id"]
    )
    if item["patient_id"] != appointment.patient_id:
        raise ValidationError(f"{recommendation_id} has the wrong patient")
    text = clean_text(item["text"], "Recommendation", RECOMMENDATION_MAX_LENGTH)
    tracker.recommendations[recommendation_id] = Recommendation(
        recommendation_id, appointment.professional_id, appointment.patient_id,
        appointment.id, text,
    )
    if int(number) > tracker.last_recommendation_number:
        tracker.last_recommendation_number = int(number)

# Checks one medical history document from the file and adds it. Only
# the record is checked here; a missing copy is reported when opened.
def load_medical_document(tracker, item):
    document_id = str(item["id"])
    prefix, _, number = document_id.partition("-")
    if prefix != "DOC" or not number.isdigit():
        raise ValidationError(f"unexpected ID '{document_id}'")
    if document_id in tracker.documents:
        raise ValidationError(f"duplicate ID '{document_id}'")
    patient = tracker.get_patient(item["professional_id"], item["patient_id"])
    file_name = os.path.basename(str(item["file_name"]))
    if os.path.splitext(file_name)[1].lower() not in DOCUMENT_TYPES:
        raise ValidationError(f"{document_id} has an unsupported file '{file_name}'")
    added_on = datetime.strptime(str(item["added_on"]), "%Y-%m-%d").date().isoformat()
    tracker.documents[document_id] = MedicalDocument(
        document_id, patient.professional_id, patient.id,
        clean_text(item["title"], "Title", DOCUMENT_TITLE_MAX_LENGTH),
        file_name, added_on,
    )
    if int(number) > tracker.last_document_number:
        tracker.last_document_number = int(number)
