# AI acknowledgment: Generative AI tools were used to assist with reviewing and debugging.


"""The MediTrack tracker: holds every record and the rules for changing them."""

import os
import secrets
from datetime import date, datetime

from . import storage
from .records import (
    ACTIVE,
    BOOKED,
    CANCELLED,
    COMPLETED,
    DOCUMENT_TITLE_MAX_LENGTH,
    HASH_ITERATIONS,
    NOTES_MAX_LENGTH,
    RECOMMENDATION_MAX_LENGTH,
    SALT_BYTES,
    STOPPED,
    Account,
    Appointment,
    AuthenticationError,
    ConflictError,
    MedicalDocument,
    NotFoundError,
    Patient,
    Prescription,
    Professional,
    Recommendation,
    ValidationError,
    appointment_time,
    check_allergies,
    check_password,
    clean_text,
    hash_password,
    name_words,
    parse_appointment_time,
    parse_date_of_birth,
    parse_duration,
    parse_email,
    parse_frequency,
    parse_optional_text,
    parse_phone,
    parse_reason,
    to_datetime,
)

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

    # Copies a file into the medical_history folder (inside data_folder,
    # the folder that holds the data file) and adds it to the patient's
    # medical history. The title is optional; without one, the file's name
    # is used. Returns the new MedicalDocument.
    def add_medical_document(self, professional_id, patient_id, source_path, title,
                             data_folder, today=None):
        if today is None:
            today = date.today()
        patient = self.get_patient(professional_id, patient_id)
        storage.check_document_file(source_path)
        file_name = os.path.basename(source_path)
        clean_title = parse_optional_text(title, "Title", DOCUMENT_TITLE_MAX_LENGTH)
        if clean_title == "":
            clean_title = os.path.splitext(file_name)[0][:DOCUMENT_TITLE_MAX_LENGTH]

        document = MedicalDocument(
            f"DOC-{self.last_document_number + 1:04d}", patient.professional_id,
            patient.id, clean_title, file_name, today.isoformat(),
        )
        copy_path = os.path.join(data_folder, document.stored_as())
        storage.copy_document(source_path, copy_path)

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
    # The work is done in storage.py. These keep tracker.save(path) and
    # MediTrack.load(path) working as before.

    # Saves everything to the JSON file at path.
    def save(self, path):
        storage.save(self, path)

    # Loads a tracker from the JSON file at path and returns it.
    @classmethod
    def load(cls, path):
        return storage.load(cls, path)
