import os
import subprocess
import sys
import tkinter as tk
from datetime import datetime
from tkinter import filedialog, messagebox, ttk

from main import (
    DATA_FILE,
    active_prescription_text,
    describe_allergies,
    describe_phone,
    describe_time,
    next_appointment_text,
    patient_count_text,
)
from core import (
    ACTIVE,
    BOOKED,
    COMPLETED,
    ConflictError,
    MediTrack,
    MediTrackError,
    ValidationError,
    check_password,
    clean_text,
    parse_allergies,
    parse_date_of_birth,
    parse_phone,
    to_datetime,
)

# ----- Styles and constants -----
PAGE_COLOUR = "#262624"      
CARD_COLOUR = "#1f1f1e"   
CARD_BORDER = "#3a3a38"     
TEXT_COLOUR = "#ededed"     
MUTED_COLOUR = "#9a9a96"    
HINT_COLOUR = "#7d7d79"      
FIELD_COLOUR = "#1f1f1e"    
BORDER_COLOUR = "#55554f"    
FOCUS_COLOUR = "#4d8fe0"    
BUTTON_COLOUR = "#efefef"   
BUTTON_TEXT = "#191919"     
BUTTON_HOVER = "#d7d7d7"    
LINK_COLOUR = "#7fb0f0"      
LINK_HOVER = "#a8c8f5"
SECONDARY_HOVER = "#2c2c2a"  
ROW_SELECTED = "#2f4f7a"   

TITLE_FONT = ("Helvetica", 20, "bold")
BODY_FONT = ("Helvetica", 13)
SMALL_FONT = ("Helvetica", 11)
BUTTON_FONT = ("Helvetica", 13, "bold")

SECTION_FONT = ("Helvetica", 14, "bold")

PADDING = 8
COLUMN_WIDTH = 34

# The first choice in the prescriptions filter, meaning "don't filter".
ALL_PATIENTS = "All patients"

def set_up_styles(root):
    root.configure(background=PAGE_COLOUR)
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(".", background=CARD_COLOUR, foreground=TEXT_COLOUR, font=BODY_FONT)
    style.configure("Page.TFrame", background=PAGE_COLOUR)
    style.configure("Title.TLabel", font=TITLE_FONT)
    style.configure("Muted.TLabel", foreground=MUTED_COLOUR)
    style.configure("Hint.TLabel", foreground=HINT_COLOUR, font=SMALL_FONT)
    style.configure("Section.TLabel", font=SECTION_FONT)
    style.configure(
        "Status.TLabel", background=PAGE_COLOUR, foreground=MUTED_COLOUR,
        font=SMALL_FONT, padding=(PADDING, 4),
    )
    style.configure("TSeparator", background=CARD_BORDER)
    style.configure(
        "TEntry", fieldbackground=FIELD_COLOUR, foreground=TEXT_COLOUR,
        insertcolor=TEXT_COLOUR, padding=6,
        selectbackground=FOCUS_COLOUR, selectforeground=TEXT_COLOUR,
        bordercolor=BORDER_COLOUR, lightcolor=BORDER_COLOUR, darkcolor=BORDER_COLOUR,
    )
    style.map(
        "TEntry",
        bordercolor=[("focus", FOCUS_COLOUR)],
        lightcolor=[("focus", FOCUS_COLOUR)],
    )

    style.configure(
        "Primary.TButton", background=BUTTON_COLOUR, foreground=BUTTON_TEXT, font=BUTTON_FONT,
        bordercolor=BUTTON_COLOUR, lightcolor=BUTTON_COLOUR, darkcolor=BUTTON_COLOUR,
        focuscolor=BUTTON_COLOUR, padding=(12, 8),
    )
    style.map(
        "Primary.TButton",
        background=[("disabled", CARD_BORDER), ("active", BUTTON_HOVER)],
        foreground=[("disabled", MUTED_COLOUR)],
        bordercolor=[("disabled", CARD_BORDER)],
        lightcolor=[("disabled", CARD_BORDER), ("active", BUTTON_HOVER)],
        darkcolor=[("disabled", CARD_BORDER), ("active", BUTTON_HOVER)],
    )

    style.configure(
        "Link.TButton", background=CARD_COLOUR, foreground=LINK_COLOUR, borderwidth=0,
        relief="flat", padding=0, focuscolor=CARD_COLOUR,
        lightcolor=CARD_COLOUR, darkcolor=CARD_COLOUR, bordercolor=CARD_COLOUR,
    )
    style.map(
        "Link.TButton",
        background=[("active", CARD_COLOUR)],
        foreground=[("active", LINK_HOVER)],
    )

   
    style.configure(
        "Secondary.TButton", background=CARD_COLOUR, foreground=TEXT_COLOUR, font=BUTTON_FONT,
        bordercolor=BORDER_COLOUR, lightcolor=CARD_COLOUR, darkcolor=CARD_COLOUR,
        focuscolor=CARD_COLOUR, padding=(12, 8),
    )
    style.map(
        "Secondary.TButton",
        foreground=[("disabled", HINT_COLOUR)],
        background=[("active", SECONDARY_HOVER)],
        lightcolor=[("active", SECONDARY_HOVER)],
        darkcolor=[("active", SECONDARY_HOVER)],
    )


    style.configure(
        "Treeview", background=FIELD_COLOUR, fieldbackground=FIELD_COLOUR,
        foreground=TEXT_COLOUR, rowheight=28,
        bordercolor=CARD_BORDER, lightcolor=CARD_BORDER, darkcolor=CARD_BORDER,
    )
    style.map(
        "Treeview",
        background=[("selected", ROW_SELECTED)],
        foreground=[("selected", TEXT_COLOUR)],
    )
    style.configure(
        "Treeview.Heading", background=CARD_COLOUR, foreground=MUTED_COLOUR, font=SMALL_FONT,
        relief="flat", padding=(6, 4),
        bordercolor=CARD_BORDER, lightcolor=CARD_COLOUR, darkcolor=CARD_COLOUR,
    )
    style.map("Treeview.Heading", background=[("active", CARD_COLOUR)])

    style.configure(
        "TCombobox", fieldbackground=FIELD_COLOUR, background=CARD_COLOUR,
        foreground=TEXT_COLOUR, arrowcolor=MUTED_COLOUR, padding=6,
        bordercolor=BORDER_COLOUR, lightcolor=BORDER_COLOUR, darkcolor=BORDER_COLOUR,
    )
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", FIELD_COLOUR)],
        foreground=[("readonly", TEXT_COLOUR)],
        background=[("readonly", CARD_COLOUR)],
        selectbackground=[("readonly", FIELD_COLOUR)],
        selectforeground=[("readonly", TEXT_COLOUR)],
        bordercolor=[("focus", FOCUS_COLOUR)],
        lightcolor=[("focus", FOCUS_COLOUR)],
    )
    root.option_add("*TCombobox*Listbox.background", FIELD_COLOUR)
    root.option_add("*TCombobox*Listbox.foreground", TEXT_COLOUR)
    root.option_add("*TCombobox*Listbox.selectBackground", ROW_SELECTED)
    root.option_add("*TCombobox*Listbox.selectForeground", TEXT_COLOUR)
    style.configure(
        "Vertical.TScrollbar", background=CARD_BORDER, troughcolor=FIELD_COLOUR,
        arrowcolor=MUTED_COLOUR, bordercolor=CARD_BORDER,
        lightcolor=CARD_BORDER, darkcolor=CARD_BORDER,
    )


# Checks the date and time boxes of the booking form separately, so each
# gets its own clear message, then joins them into "2026-11-30 14:30".
def join_date_and_time(date_text, time_text):
    date_text = date_text.strip()
    time_text = time_text.strip()
    if date_text == "":
        raise ValidationError("Date is required.")
    try:
        datetime.strptime(date_text, "%Y-%m-%d")
    except ValueError:
        raise ValidationError("Date must look like 2026-11-30.")
    if time_text == "":
        raise ValidationError("Time is required.")
    try:
        datetime.strptime(time_text, "%H:%M")
    except ValueError:
        raise ValidationError("Time must look like 14:30.")
    return f"{date_text} {time_text}"


# Opens a file in the computer's usual app for it.
def open_file(path):
    if sys.platform == "darwin":
        subprocess.run(["open", path], check=True)
    elif sys.platform.startswith("win"):
        os.startfile(path)
    else:
        subprocess.run(["xdg-open", path], check=True)


def describe_status(appointment, now):
    if appointment.status == BOOKED and to_datetime(appointment.when) <= now:
        return "booked, ready to complete"
    return appointment.status


class MediTrackApp(ttk.Frame):


    def __init__(self, root, tracker, path):
        set_up_styles(root)
        super().__init__(root, style="Page.TFrame")
        self.tracker = tracker
        self.path = path
        self.user = None  
        self.fields = {}
        self.entries = {}
  
        self.current_screen = None
        self.editing_patient_id = None

        self.patient_choices = {}
        # Picker labels like "APT-0003 · Ada Obi · ..." mapped to appointment IDs.
        self.appointment_choices = {}
        # Prescription filter labels mapped to patient IDs (None means all).
        self.filter_choices = {}
        # The appointment or prescription whose details screen is open.
        self.viewing_appointment_id = None
        self.viewing_prescription_id = None
        # Where the prescription details screen and the two forms go back to:
        # "appointment" (the appointment details) or "prescriptions" (the list).
        self.prescription_back_to = "prescriptions"
        self.form_back_to = "prescriptions"
        # The patient whose medical history is open, and the file chosen to add.
        self.history_patient_id = None
        self.chosen_document_path = ""
        # Copies of documents are kept next to the data file.
        self.data_folder = os.path.dirname(os.path.abspath(path))
        self.pack(fill="both", expand=True)


        self.status = tk.StringVar(value="Sign in or create an account.")
        ttk.Label(self, textvariable=self.status, style="Status.TLabel", anchor="w").pack(
            side="bottom", fill="x"
        )
        ttk.Separator(self).pack(side="bottom", fill="x")


        self.middle = tk.Frame(
            self, background=CARD_COLOUR, padx=PADDING * 4, pady=PADDING * 4,
            highlightthickness=1, highlightbackground=CARD_BORDER,
            highlightcolor=CARD_BORDER,
        )
        self.middle.pack(expand=True, padx=PADDING * 3, pady=PADDING * 3)

        self.sign_in_screen = self.build_sign_in_screen()
        self.sign_up_screen = self.build_sign_up_screen()
        self.signed_in_screen = self.build_signed_in_screen()
        self.patients_screen = self.build_patients_screen()
        self.patient_form_screen = self.build_patient_form_screen()
        self.appointments_screen = self.build_appointments_screen()
        self.appointment_form_screen = self.build_appointment_form_screen()
        self.appointment_details_screen = self.build_appointment_details_screen()
        self.prescriptions_screen = self.build_prescriptions_screen()
        self.prescription_details_screen = self.build_prescription_details_screen()
        self.prescription_form_screen = self.build_prescription_form_screen()
        self.recommendation_form_screen = self.build_recommendation_form_screen()
        self.history_screen = self.build_history_screen()
        self.document_form_screen = self.build_document_form_screen()

        # Every screen, so show_screen can hide them all.
        self.all_screens = [
            self.sign_in_screen, self.sign_up_screen, self.signed_in_screen,
            self.patients_screen, self.patient_form_screen,
            self.appointments_screen, self.appointment_form_screen,
            self.appointment_details_screen, self.prescriptions_screen,
            self.prescription_details_screen, self.prescription_form_screen,
            self.recommendation_form_screen, self.history_screen,
            self.document_form_screen,
        ]

        self.show_sign_in()

    # ----- Building the screens -----

    def add_heading(self, screen, title, subtitle):
        ttk.Label(screen, text=title, style="Title.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(screen, text=subtitle, style="Muted.TLabel").grid(
            row=1, column=0, sticky="w", pady=(2, PADDING * 2)
        )
        return 2


    def add_changing_heading(self, screen, title, subtitle):
        ttk.Label(screen, textvariable=title, style="Title.TLabel").grid(
            row=0, column=0, sticky="w"
        )
        ttk.Label(screen, textvariable=subtitle, style="Muted.TLabel").grid(
            row=1, column=0, sticky="w", pady=(2, PADDING * 2)
        )
        return 2


    def add_field(self, screen, row, key, label, hidden=False, hint=None):
        ttk.Label(screen, text=label, style="Muted.TLabel").grid(
            row=row, column=0, sticky="w", pady=(PADDING, 2)
        )
        variable = tk.StringVar()
        self.fields[key] = variable
        if hidden:
            entry = ttk.Entry(screen, textvariable=variable, width=COLUMN_WIDTH, show="•")
        else:
            entry = ttk.Entry(screen, textvariable=variable, width=COLUMN_WIDTH)
        entry.grid(row=row + 1, column=0, sticky="ew")
        entry.bind("<Return>", self.press_enter)
        self.entries[key] = entry
        row = row + 2
        if hint is not None:
            ttk.Label(screen, text=hint, style="Hint.TLabel").grid(
                row=row, column=0, sticky="w", pady=(2, 0)
            )
            row = row + 1
        return row

    # Adds the main button, full width, on the given row. Returns the next free row.
    def add_main_button(self, screen, row, text, command):
        ttk.Button(screen, text=text, style="Primary.TButton", command=command).grid(
            row=row, column=0, sticky="ew", pady=(PADDING * 2, 0)
        )
        return row + 1

    # Adds a line like "New here? Create an account" under the main button.
    def add_switch_line(self, screen, row, question, link_text, command):
        line = ttk.Frame(screen)
        line.grid(row=row, column=0, pady=(PADDING * 2, 0))
        ttk.Label(line, text=question, style="Muted.TLabel").pack(side="left")
        ttk.Button(
            line, text=link_text, style="Link.TButton", command=command, cursor="hand2"
        ).pack(side="left", padx=(4, 0))

    # Builds the sign-in screen: email, password, the Sign in button and a
    # link to the sign-up screen.
    def build_sign_in_screen(self):
        screen = ttk.Frame(self.middle)
        row = self.add_heading(screen, "MediTrack", "Sign in to your account")
        row = self.add_field(screen, row, "sign_in_email", "Email")
        row = self.add_field(screen, row, "sign_in_password", "Password", hidden=True)
        row = self.add_main_button(screen, row, "Sign in", self.sign_in)
        self.add_switch_line(screen, row, "New here?", "Create an account", self.show_sign_up)
        return screen

    # Builds the sign-up screen: name, specialty, email, password typed twice,
    # the Create account button and a link back to the sign-in screen.
    def build_sign_up_screen(self):
        screen = ttk.Frame(self.middle)
        row = self.add_heading(screen, "Create an account", "For medical professionals")
        row = self.add_field(screen, row, "sign_up_name", "Full name")
        row = self.add_field(screen, row, "sign_up_specialty", "Specialty")
        row = self.add_field(screen, row, "sign_up_email", "Email")
        row = self.add_field(
            screen, row, "sign_up_password", "Password", hidden=True,
            hint="10 to 128 characters",
        )
        row = self.add_field(screen, row, "sign_up_confirm", "Confirm password", hidden=True)
        row = self.add_main_button(screen, row, "Create account", self.sign_up)
        self.add_switch_line(
            screen, row, "Already have an account?", "Sign in", self.show_sign_in
        )
        return screen

    # Builds the home screen, shown after signing in
    def build_signed_in_screen(self):
        screen = ttk.Frame(self.middle)
        self.home_title = tk.StringVar()
        self.signed_in_text = tk.StringVar()
        row = self.add_changing_heading(screen, self.home_title, self.signed_in_text)

        self.summary_lines = []
        for number in range(3):
            line = tk.StringVar()
            ttk.Label(screen, textvariable=line).grid(row=row, column=0, sticky="w", pady=2)
            self.summary_lines.append(line)
            row = row + 1

        row = self.add_main_button(screen, row, "Patients", self.show_patients)
        ttk.Button(
            screen, text="Appointments", style="Secondary.TButton",
            command=self.show_appointments,
        ).grid(row=row, column=0, sticky="ew", pady=(PADDING, 0))
        row = row + 1
        ttk.Button(
            screen, text="Prescriptions", style="Secondary.TButton",
            command=self.show_prescriptions,
        ).grid(row=row, column=0, sticky="ew", pady=(PADDING, 0))
        row = row + 1
        ttk.Button(
            screen, text="Sign out", style="Link.TButton", command=self.sign_out, cursor="hand2"
        ).grid(row=row, column=0, pady=(PADDING * 2, 0))
        return screen

    # Builds the patients screen: a table of patients, then the buttons.
    def build_patients_screen(self):
        screen = ttk.Frame(self.middle)
        self.patients_title = tk.StringVar(value="Your patients")
        self.patients_subtitle = tk.StringVar()
        row = self.add_changing_heading(screen, self.patients_title, self.patients_subtitle)

        # The search box. The table updates on every key press.
        row = self.add_field(
            screen, row, "patient_search", "Search patients",
            hint="Type a name or ID",
        )
        self.fields["patient_search"].trace_add("write", self.search_changed)
        self.entries["patient_search"].bind("<Escape>", self.clear_patient_search)

        table_area = ttk.Frame(screen)
        table_area.grid(row=row, column=0, sticky="ew", pady=(PADDING, 0))
        columns = ("id", "name", "born", "phone", "allergies")
        self.patient_table = ttk.Treeview(
            table_area, columns=columns, show="headings", height=10, selectmode="browse"
        )
        self.patient_table.heading("id", text="ID", anchor="w")
        self.patient_table.heading("name", text="Name", anchor="w")
        self.patient_table.heading("born", text="Date of birth", anchor="w")
        self.patient_table.heading("phone", text="Phone", anchor="w")
        self.patient_table.heading("allergies", text="Allergies", anchor="w")
        self.patient_table.column("id", width=90, stretch=False)
        self.patient_table.column("name", width=180)
        self.patient_table.column("born", width=110, stretch=False)
        self.patient_table.column("phone", width=140)
        self.patient_table.column("allergies", width=220)
        scrollbar = ttk.Scrollbar(
            table_area, orient="vertical", command=self.patient_table.yview
        )
        self.patient_table.configure(yscrollcommand=scrollbar.set)
        self.patient_table.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="left", fill="y")
        self.patient_table.bind("<Double-1>", self.double_click_patient)
        row = row + 1

        self.no_patients_text = tk.StringVar()
        self.no_patients_label = ttk.Label(
            screen, textvariable=self.no_patients_text, style="Muted.TLabel"
        )
        self.no_patients_label.grid(row=row, column=0, sticky="w", pady=(PADDING, 0))
        row = row + 1

        buttons = ttk.Frame(screen)
        buttons.grid(row=row, column=0, sticky="ew", pady=(PADDING * 2, 0))
        ttk.Button(
            buttons, text="Add patient", style="Primary.TButton", command=self.show_add_patient
        ).pack(side="left")
        ttk.Button(
            buttons, text="Edit selected", style="Secondary.TButton",
            command=self.edit_selected_patient,
        ).pack(side="left", padx=(PADDING, 0))
        ttk.Button(
            buttons, text="Medical history", style="Secondary.TButton",
            command=self.history_of_selected_patient,
        ).pack(side="left", padx=(PADDING, 0))
        ttk.Button(
            buttons, text="Back to home", style="Link.TButton",
            command=self.show_signed_in, cursor="hand2",
        ).pack(side="right")
        return screen

    # Builds the medical history screen: one patient's documents, then
    # the buttons to add or open one.
    def build_history_screen(self):
        screen = ttk.Frame(self.middle)
        self.history_subtitle = tk.StringVar()
        row = self.add_changing_heading(
            screen, tk.StringVar(value="Medical history"), self.history_subtitle
        )
        self.document_table, row = self.add_table(screen, row, [
            ("id", "ID", 90, False),
            ("title", "Title", 330, True),
            ("file", "File", 220, True),
            ("added", "Added on", 110, False),
        ], height=8)
        self.document_table.bind("<Double-1>", self.double_click_document)

        self.no_documents_label = ttk.Label(
            screen, text="No medical history yet.", style="Muted.TLabel"
        )
        self.no_documents_label.grid(row=row, column=0, sticky="w", pady=(PADDING, 0))
        row = row + 1

        buttons = ttk.Frame(screen)
        buttons.grid(row=row, column=0, sticky="ew", pady=(PADDING * 2, 0))
        ttk.Button(
            buttons, text="Add document", style="Primary.TButton",
            command=self.show_add_document,
        ).pack(side="left")
        ttk.Button(
            buttons, text="Open", style="Secondary.TButton",
            command=self.open_selected_document,
        ).pack(side="left", padx=(PADDING, 0))
        ttk.Button(
            buttons, text="Back to patients", style="Link.TButton",
            command=self.back_to_patients, cursor="hand2",
        ).pack(side="right")
        return screen

    # Builds the form for adding a document: a button to choose the file,
    # the chosen file's name, and an optional title.
    def build_document_form_screen(self):
        screen = ttk.Frame(self.middle)
        self.document_form_subtitle = tk.StringVar()
        row = self.add_changing_heading(
            screen, tk.StringVar(value="Add medical history"), self.document_form_subtitle
        )
        ttk.Label(screen, text="File", style="Muted.TLabel").grid(
            row=row, column=0, sticky="w", pady=(PADDING, 2)
        )
        file_line = ttk.Frame(screen)
        file_line.grid(row=row + 1, column=0, sticky="ew")
        ttk.Button(
            file_line, text="Choose file", style="Secondary.TButton",
            command=self.choose_document_file,
        ).pack(side="left")
        self.chosen_file_text = tk.StringVar()
        ttk.Label(file_line, textvariable=self.chosen_file_text, style="Muted.TLabel").pack(
            side="left", padx=(PADDING, 0)
        )
        ttk.Label(screen, text="PDF or Word document, up to 20 MB", style="Hint.TLabel").grid(
            row=row + 2, column=0, sticky="w", pady=(2, 0)
        )
        row = row + 3
        row = self.add_field(screen, row, "document_title", "Title (optional)")
        row = self.add_main_button(screen, row, "Add document", self.save_document)
        self.add_switch_line(
            screen, row, "Changed your mind?", "Back to medical history", self.show_history
        )
        return screen

    # Builds the patient form. The same form adds a new patient and edits
    # an existing one; show_add_patient and show_edit_patient set the words.
    def build_patient_form_screen(self):
        screen = ttk.Frame(self.middle)
        self.form_title = tk.StringVar()
        self.form_subtitle = tk.StringVar()
        row = self.add_changing_heading(screen, self.form_title, self.form_subtitle)
        row = self.add_field(screen, row, "patient_name", "Full name")
        row = self.add_field(
            screen, row, "patient_birth", "Date of birth",
            hint="Year-month-day, like 1990-04-23",
        )
        row = self.add_field(screen, row, "patient_phone", "Phone (optional)")
        row = self.add_field(
            screen, row, "patient_allergies", "Allergies (optional)",
            hint="Separate them with commas, like Penicillin, Peanuts",
        )
        self.form_button = ttk.Button(screen, style="Primary.TButton", command=self.save_patient)
        self.form_button.grid(row=row, column=0, sticky="ew", pady=(PADDING * 2, 0))
        row = row + 1
        self.add_switch_line(
            screen, row, "Changed your mind?", "Back to patients", self.show_patients
        )
        return screen

    # Builds the appointments screen: a table of appointments, earliest
    # first, then the buttons. Like the patient table, each row uses the
    # appointment's ID as its name (iid).
    def build_appointments_screen(self):
        screen = ttk.Frame(self.middle)
        self.appointments_title = tk.StringVar(value="Your appointments")
        self.appointments_subtitle = tk.StringVar()
        row = self.add_changing_heading(
            screen, self.appointments_title, self.appointments_subtitle
        )

        table_area = ttk.Frame(screen)
        table_area.grid(row=row, column=0, sticky="ew")
        columns = ("id", "when", "patient", "status", "reason")
        self.appointment_table = ttk.Treeview(
            table_area, columns=columns, show="headings", height=10, selectmode="browse"
        )
        self.appointment_table.heading("id", text="ID", anchor="w")
        self.appointment_table.heading("when", text="When", anchor="w")
        self.appointment_table.heading("patient", text="Patient", anchor="w")
        self.appointment_table.heading("status", text="Status", anchor="w")
        self.appointment_table.heading("reason", text="Reason", anchor="w")
        self.appointment_table.column("id", width=90, stretch=False)
        self.appointment_table.column("when", width=190, stretch=False)
        self.appointment_table.column("patient", width=190)
        self.appointment_table.column("status", width=170, stretch=False)
        self.appointment_table.column("reason", width=180)
        self.appointment_table.tag_configure("closed", foreground=MUTED_COLOUR)
        scrollbar = ttk.Scrollbar(
            table_area, orient="vertical", command=self.appointment_table.yview
        )
        self.appointment_table.configure(yscrollcommand=scrollbar.set)
        self.appointment_table.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="left", fill="y")
        self.appointment_table.bind("<Double-1>", self.double_click_appointment)
        row = row + 1

        # Shown instead of the table when there are no appointments yet.
        self.no_appointments_label = ttk.Label(
            screen, text="No appointments yet. Book one to get started.",
            style="Muted.TLabel",
        )
        self.no_appointments_label.grid(row=row, column=0, sticky="w", pady=(PADDING, 0))
        row = row + 1

        buttons = ttk.Frame(screen)
        buttons.grid(row=row, column=0, sticky="ew", pady=(PADDING * 2, 0))
        ttk.Button(
            buttons, text="Book appointment", style="Primary.TButton",
            command=self.show_book_appointment,
        ).pack(side="left")
        ttk.Button(
            buttons, text="View details", style="Secondary.TButton",
            command=self.view_selected_appointment,
        ).pack(side="left", padx=(PADDING, 0))
        ttk.Button(
            buttons, text="Mark completed", style="Secondary.TButton",
            command=self.complete_selected_appointment,
        ).pack(side="left", padx=(PADDING, 0))
        ttk.Button(
            buttons, text="Cancel appointment", style="Secondary.TButton",
            command=self.cancel_selected_appointment,
        ).pack(side="left", padx=(PADDING, 0))
        ttk.Button(
            buttons, text="Back to home", style="Link.TButton",
            command=self.show_signed_in, cursor="hand2",
        ).pack(side="right")
        return screen

    # Builds the booking form: a drop-down list of patients, the date and
    # time, and an optional reason.
    def build_appointment_form_screen(self):
        screen = ttk.Frame(self.middle)
        row = self.add_heading(screen, "Book an appointment", "Choose a patient and a time.")
        ttk.Label(screen, text="Patient", style="Muted.TLabel").grid(
            row=row, column=0, sticky="w", pady=(PADDING, 2)
        )
        self.fields["appointment_patient"] = tk.StringVar()
        # state="readonly" means you can only pick from the list, not type.
        self.patient_picker = ttk.Combobox(
            screen, textvariable=self.fields["appointment_patient"],
            state="readonly", width=COLUMN_WIDTH - 2,
        )
        self.patient_picker.grid(row=row + 1, column=0, sticky="ew")
        row = row + 2
        row = self.add_field(
            screen, row, "appointment_date", "Date", hint="Year-month-day, like 2026-11-30"
        )
        row = self.add_field(
            screen, row, "appointment_time", "Time", hint="Hour:minute, like 14:30"
        )
        row = self.add_field(screen, row, "appointment_reason", "Reason (optional)")
        row = self.add_main_button(screen, row, "Book appointment", self.book_appointment)
        self.add_switch_line(
            screen, row, "Changed your mind?", "Back to appointments", self.show_appointments
        )
        return screen

    # ----- Pieces shared by the prescription and recommendation screens -----

    # Adds a table with a scrollbar on the given row. Each column is
    # (key, heading, width, stretch). Rows tagged "closed" show in grey.
    # Returns the table and the next free row.
    def add_table(self, screen, row, columns, height):
        table_area = ttk.Frame(screen)
        table_area.grid(row=row, column=0, sticky="ew")
        keys = []
        for column in columns:
            keys.append(column[0])
        table = ttk.Treeview(
            table_area, columns=keys, show="headings", height=height, selectmode="browse"
        )
        for key, heading, width, stretch in columns:
            table.heading(key, text=heading, anchor="w")
            table.column(key, width=width, stretch=stretch)
        table.tag_configure("closed", foreground=MUTED_COLOUR)
        scrollbar = ttk.Scrollbar(table_area, orient="vertical", command=table.yview)
        table.configure(yscrollcommand=scrollbar.set)
        table.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="left", fill="y")
        return table, row + 1

    # Adds a bold section title, like "Prescriptions". Returns the next free row.
    def add_section_label(self, screen, row, text):
        ttk.Label(screen, text=text, style="Section.TLabel").grid(
            row=row, column=0, sticky="w", pady=(PADDING * 2, PADDING)
        )
        return row + 1

    # Adds a read-only drop-down list with a label above it.
    # Returns the drop-down and the next free row.
    def add_picker(self, screen, row, key, label):
        ttk.Label(screen, text=label, style="Muted.TLabel").grid(
            row=row, column=0, sticky="w", pady=(PADDING, 2)
        )
        self.fields[key] = tk.StringVar()
        picker = ttk.Combobox(
            screen, textvariable=self.fields[key], state="readonly", width=COLUMN_WIDTH - 2
        )
        picker.grid(row=row + 1, column=0, sticky="ew")
        return picker, row + 2

    # Adds an empty area for "label: value" lines. fill_info_block fills it.
    def add_info_block(self, screen, row):
        block = ttk.Frame(screen)
        block.grid(row=row, column=0, sticky="w")
        return block, row + 1

    # Replaces the lines in an info block. pairs is a list of (label, value).
    def fill_info_block(self, block, pairs):
        for child in block.winfo_children():
            child.destroy()
        line = 0
        for label, value in pairs:
            ttk.Label(block, text=label, style="Muted.TLabel").grid(
                row=line, column=0, sticky="nw", padx=(0, PADDING * 2), pady=2
            )
            ttk.Label(block, text=value, wraplength=560, justify="left").grid(
                row=line, column=1, sticky="w", pady=2
            )
            line = line + 1

    # ----- Appointment details -----

    # Builds the appointment details screen: the appointment's facts, then
    # its prescriptions and recommendations, then the buttons to add more.
    def build_appointment_details_screen(self):
        screen = ttk.Frame(self.middle)
        self.appointment_details_title = tk.StringVar()
        self.appointment_details_subtitle = tk.StringVar()
        row = self.add_changing_heading(
            screen, self.appointment_details_title, self.appointment_details_subtitle
        )
        self.appointment_info, row = self.add_info_block(screen, row)

        row = self.add_section_label(screen, row, "Prescriptions")
        self.appointment_prescription_table, row = self.add_table(screen, row, [
            ("id", "ID", 80, False),
            ("medicine", "Medicine", 170, True),
            ("dose", "Dose", 100, False),
            ("frequency", "How often", 160, True),
            ("duration", "How long", 100, False),
            ("status", "Status", 90, False),
        ], height=4)
        self.appointment_prescription_table.bind(
            "<Double-1>", self.double_click_appointment_prescription
        )

        row = self.add_section_label(screen, row, "Recommendations")
        self.recommendation_table, row = self.add_table(screen, row, [
            ("id", "ID", 90, False),
            ("text", "Recommendation", 610, True),
        ], height=4)
        self.recommendation_table.bind("<Double-1>", self.double_click_recommendation)

        buttons = ttk.Frame(screen)
        buttons.grid(row=row, column=0, sticky="ew", pady=(PADDING * 2, 0))
        self.add_prescription_button = ttk.Button(
            buttons, text="Add prescription", style="Primary.TButton",
            command=self.add_prescription_to_viewed_appointment,
        )
        self.add_prescription_button.pack(side="left")
        self.add_recommendation_button = ttk.Button(
            buttons, text="Add recommendation", style="Secondary.TButton",
            command=self.add_recommendation_to_viewed_appointment,
        )
        self.add_recommendation_button.pack(side="left", padx=(PADDING, 0))
        ttk.Button(
            buttons, text="Back to appointments", style="Link.TButton",
            command=self.back_to_appointments, cursor="hand2",
        ).pack(side="right")
        row = row + 1

        # Shown when the appointment isn't completed, to explain the grey buttons.
        self.not_completed_hint = ttk.Label(
            screen,
            text="Prescriptions and recommendations can be added once this "
                 "appointment is marked completed.",
            style="Hint.TLabel",
        )
        self.not_completed_hint.grid(row=row, column=0, sticky="w", pady=(PADDING, 0))
        return screen

    # ----- Prescriptions list -----

    # Builds the prescriptions screen: a patient filter, a table of
    # prescriptions (active first), then the buttons.
    def build_prescriptions_screen(self):
        screen = ttk.Frame(self.middle)
        self.prescriptions_title = tk.StringVar(value="Prescriptions")
        self.prescriptions_subtitle = tk.StringVar()
        row = self.add_changing_heading(
            screen, self.prescriptions_title, self.prescriptions_subtitle
        )

        filter_line = ttk.Frame(screen)
        filter_line.grid(row=row, column=0, sticky="w", pady=(0, PADDING))
        ttk.Label(filter_line, text="Show", style="Muted.TLabel").pack(side="left")
        self.fields["prescription_filter"] = tk.StringVar(value=ALL_PATIENTS)
        self.prescription_filter = ttk.Combobox(
            filter_line, textvariable=self.fields["prescription_filter"],
            state="readonly", width=COLUMN_WIDTH - 2,
        )
        self.prescription_filter.pack(side="left", padx=(PADDING, 0))
        self.prescription_filter.bind("<<ComboboxSelected>>", self.change_prescription_filter)
        row = row + 1

        self.prescription_table, row = self.add_table(screen, row, [
            ("id", "ID", 80, False),
            ("patient", "Patient", 160, True),
            ("medicine", "Medicine", 150, True),
            ("dose", "Dose", 90, False),
            ("frequency", "How often", 130, True),
            ("duration", "How long", 90, False),
            ("status", "Status", 80, False),
        ], height=10)
        self.prescription_table.bind("<Double-1>", self.double_click_prescription)

        self.no_prescriptions_text = tk.StringVar()
        self.no_prescriptions_label = ttk.Label(
            screen, textvariable=self.no_prescriptions_text, style="Muted.TLabel"
        )
        self.no_prescriptions_label.grid(row=row, column=0, sticky="w", pady=(PADDING, 0))
        row = row + 1

        buttons = ttk.Frame(screen)
        buttons.grid(row=row, column=0, sticky="ew", pady=(PADDING * 2, 0))
        ttk.Button(
            buttons, text="View details", style="Primary.TButton",
            command=self.view_selected_prescription,
        ).pack(side="left")
        ttk.Button(
            buttons, text="Add prescription", style="Secondary.TButton",
            command=self.add_prescription_from_list,
        ).pack(side="left", padx=(PADDING, 0))
        ttk.Button(
            buttons, text="Stop prescription", style="Secondary.TButton",
            command=self.stop_selected_prescription,
        ).pack(side="left", padx=(PADDING, 0))
        ttk.Button(
            buttons, text="Back to home", style="Link.TButton",
            command=self.show_signed_in, cursor="hand2",
        ).pack(side="right")
        return screen

    # ----- Prescription details -----

    # Builds the prescription details screen: every fact about one
    # prescription and, while it is active, a box to stop it.
    def build_prescription_details_screen(self):
        screen = ttk.Frame(self.middle)
        self.prescription_details_title = tk.StringVar()
        self.prescription_details_subtitle = tk.StringVar()
        row = self.add_changing_heading(
            screen, self.prescription_details_title, self.prescription_details_subtitle
        )
        self.prescription_info, row = self.add_info_block(screen, row)

        # Only shown while the prescription is active.
        self.stop_area = ttk.Frame(screen)
        self.stop_area.grid(row=row, column=0, sticky="ew", pady=(PADDING, 0))
        stop_row = self.add_field(
            self.stop_area, 0, "stop_reason", "Reason for stopping (optional)",
            hint="Like \"Side effects\" or \"Course finished early\"",
        )
        ttk.Button(
            self.stop_area, text="Stop prescription", style="Primary.TButton",
            command=self.stop_viewed_prescription,
        ).grid(row=stop_row, column=0, sticky="w", pady=(PADDING, 0))
        row = row + 1

        buttons = ttk.Frame(screen)
        buttons.grid(row=row, column=0, sticky="ew", pady=(PADDING * 2, 0))
        ttk.Button(
            buttons, text="View appointment", style="Secondary.TButton",
            command=self.view_prescription_appointment,
        ).pack(side="left")
        self.prescription_back_button = ttk.Button(
            buttons, style="Link.TButton", command=self.leave_prescription_details,
            cursor="hand2",
        )
        self.prescription_back_button.pack(side="right")
        return screen

    # ----- Adding prescriptions and recommendations -----

    # Builds the prescription form: which completed appointment it is for,
    # the patient's allergies (as a reminder), then the medicine details.
    def build_prescription_form_screen(self):
        screen = ttk.Frame(self.middle)
        row = self.add_heading(
            screen, "Add a prescription", "Prescriptions belong to a completed appointment."
        )
        self.prescription_appointment_picker, row = self.add_picker(
            screen, row, "prescription_appointment", "Appointment"
        )
        self.prescription_appointment_picker.bind(
            "<<ComboboxSelected>>", self.show_prescription_allergies
        )
        self.prescription_allergies = tk.StringVar()
        ttk.Label(screen, textvariable=self.prescription_allergies, style="Hint.TLabel").grid(
            row=row, column=0, sticky="w", pady=(2, 0)
        )
        row = row + 1
        row = self.add_field(screen, row, "prescription_medicine", "Medicine")
        row = self.add_field(screen, row, "prescription_dose", "Dose, like 500 mg")
        row = self.add_field(
            screen, row, "prescription_frequency", "How often, like 3 times a day"
        )
        row = self.add_field(screen, row, "prescription_duration", "How long, like 7 days")
        row = self.add_field(screen, row, "prescription_notes", "Notes (optional)")
        row = self.add_main_button(screen, row, "Add prescription", self.save_prescription)
        self.add_switch_line(screen, row, "Changed your mind?", "Go back", self.leave_form)
        return screen

    # Builds the recommendation form: which completed appointment it is
    # for, and a box for the advice, which can be several lines long.
    def build_recommendation_form_screen(self):
        screen = ttk.Frame(self.middle)
        row = self.add_heading(
            screen, "Add a recommendation",
            "Advice for the patient, like \"Rest for 3 days and drink plenty of water.\"",
        )
        self.recommendation_appointment_picker, row = self.add_picker(
            screen, row, "recommendation_appointment", "Appointment"
        )
        ttk.Label(screen, text="Recommendation", style="Muted.TLabel").grid(
            row=row, column=0, sticky="w", pady=(PADDING, 2)
        )
        self.recommendation_box = tk.Text(
            screen, width=56, height=7, wrap="word", font=BODY_FONT,
            background=FIELD_COLOUR, foreground=TEXT_COLOUR, insertbackground=TEXT_COLOUR,
            selectbackground=FOCUS_COLOUR, relief="flat", padx=6, pady=6,
            highlightthickness=1, highlightbackground=BORDER_COLOUR,
            highlightcolor=FOCUS_COLOUR,
        )
        self.recommendation_box.grid(row=row + 1, column=0, sticky="ew")
        ttk.Label(screen, text="Up to 1000 characters.", style="Hint.TLabel").grid(
            row=row + 2, column=0, sticky="w", pady=(2, 0)
        )
        row = row + 3
        row = self.add_main_button(
            screen, row, "Add recommendation", self.save_recommendation
        )
        self.add_switch_line(screen, row, "Changed your mind?", "Go back", self.leave_form)
        return screen

    # ----- Switching screens -----

    # Hides every screen, then shows the one we want.
    def show_screen(self, screen, name):
        for other in self.all_screens:
            other.pack_forget()
        screen.pack()
        self.current_screen = name

    # Shows the sign-in screen.
    def show_sign_in(self):
        self.show_screen(self.sign_in_screen, "sign in")
        self.entries["sign_in_email"].focus_set()

    # Shows the sign-up screen.
    def show_sign_up(self):
        self.show_screen(self.sign_up_screen, "sign up")
        self.entries["sign_up_name"].focus_set()

    # Shows the home screen with the signed-in professional's name, ID and
    # summary lines.
    def show_signed_in(self):
        self.home_title.set(f"Welcome, {self.user.name}")
        self.signed_in_text.set(
            f"Signed in as {self.user.name} ({self.user.id}), {self.user.specialty}"
        )
        self.summary_lines[0].set(patient_count_text(self.tracker, self.user.id))
        self.summary_lines[1].set(next_appointment_text(self.tracker, self.user.id))
        self.summary_lines[2].set(active_prescription_text(self.tracker, self.user.id))
        # Opening Patients from home starts with an empty search.
        self.clear_fields(["patient_search"])
        self.show_screen(self.signed_in_screen, "signed in")

    # Shows the patients screen, with the table filled in again from the data.
    def show_patients(self):
        self.fill_patient_table()
        self.show_screen(self.patients_screen, "patients")
        self.entries["patient_search"].focus_set()

    # Runs on every change to the search box. Tkinter passes in three
    # values we don't need.
    def search_changed(self, *unused):
        if self.user is not None:
            self.fill_patient_table()

    # Runs when Esc is pressed in the search box: empties it, which shows
    # every patient again.
    def clear_patient_search(self, event):
        self.clear_fields(["patient_search"])

    # Empties the patient table, then adds one row per patient that matches
    # the search box (every patient when it is empty). If none show, a
    # message explains why.
    def fill_patient_table(self):
        for row_id in self.patient_table.get_children():
            self.patient_table.delete(row_id)
        search = self.fields["patient_search"].get().strip()
        patients = self.tracker.search_patients(self.user.id, search)
        for patient in patients:
            values = (
                patient.id, patient.name, patient.date_of_birth,
                describe_phone(patient.phone), describe_allergies(patient.allergies),
            )
            self.patient_table.insert("", "end", iid=patient.id, values=values)

        self.patients_subtitle.set(patient_count_text(self.tracker, self.user.id))

        if len(patients) > 0:
            self.no_patients_label.grid_remove()
            return
        if search == "":
            self.no_patients_text.set("No patients yet. Add your first patient to get started.")
        else:
            self.no_patients_text.set(f"No patients match \"{search}\".")
        self.no_patients_label.grid()

    # Chooses a patient's row in the table and scrolls to it. If the search
    # is hiding that patient, the search is cleared first.
    def select_patient_row(self, patient_id):
        if not self.patient_table.exists(patient_id):
            self.clear_fields(["patient_search"])
        self.patient_table.selection_set(patient_id)
        self.patient_table.see(patient_id)

    # Shows the patient form, empty, ready to add a new patient.
    def show_add_patient(self):
        self.editing_patient_id = None
        self.clear_fields(["patient_name", "patient_birth", "patient_phone", "patient_allergies"])
        self.form_title.set("Add a patient")
        self.form_subtitle.set("Phone and allergies can be left empty.")
        self.form_button.configure(text="Add patient")
        self.show_screen(self.patient_form_screen, "patient form")
        self.entries["patient_name"].focus_set()

    # Shows the patient form filled in with one patient's details, ready to edit.
    def show_edit_patient(self, patient_id):
        patient = self.tracker.get_patient(self.user.id, patient_id)
        self.editing_patient_id = patient.id
        self.fields["patient_name"].set(patient.name)
        self.fields["patient_birth"].set(patient.date_of_birth)
        self.fields["patient_phone"].set(patient.phone)
        self.fields["patient_allergies"].set(", ".join(patient.allergies))
        self.form_title.set("Edit patient")
        self.form_subtitle.set(f"Editing {patient.name} ({patient.id}).")
        self.form_button.configure(text="Save changes")
        self.show_screen(self.patient_form_screen, "patient form")
        self.entries["patient_name"].focus_set()

    # Runs when edit selected is pressed. Opens the chosen patient in the
    # form, or shows an error if no row is chosen.
    def edit_selected_patient(self):
        chosen = self.patient_table.selection()
        if len(chosen) == 0:
            self.show_error("Choose a patient in the list first.")
            return
        self.show_edit_patient(chosen[0])

    # Runs when a patient row is double-clicked. Opens the chosen patient in the
    def double_click_patient(self, event):
        self.edit_selected_patient()

    # Shows the appointments screen, with the table filled in again.
    def show_appointments(self):
        self.fill_appointment_table()
        self.show_screen(self.appointments_screen, "appointments")

    # Empties the appointment table, then adds one row per appointment,
    # earliest first.
    def fill_appointment_table(self):
        for row_id in self.appointment_table.get_children():
            self.appointment_table.delete(row_id)
        appointments = self.tracker.list_appointments(self.user.id)
        now = datetime.now()
        for appointment in appointments:
            patient = self.tracker.get_patient(self.user.id, appointment.patient_id)
            values = (
                appointment.id, describe_time(appointment.when),
                f"{patient.name} ({patient.id})",
                describe_status(appointment, now), appointment.reason,
            )
            if appointment.status == BOOKED:
                tags = ()
            else:
                tags = ("closed",)
            self.appointment_table.insert(
                "", "end", iid=appointment.id, values=values, tags=tags
            )
        self.appointments_subtitle.set(next_appointment_text(self.tracker, self.user.id))
        if len(appointments) == 0:
            self.no_appointments_label.grid()
        else:
            self.no_appointments_label.grid_remove()

    # Returns the ID of the appointment chosen in the table, or None (after
    # showing an error) if no row is chosen.
    def chosen_appointment_id(self):
        chosen = self.appointment_table.selection()
        if len(chosen) == 0:
            self.show_error("Choose an appointment in the list first.")
            return None
        return chosen[0]

    # Shows the booking form, empty. The patient list is filled in fresh,
    # with entries like "Ada Obi (PAT-0001)".
    def show_book_appointment(self):
        patients = self.tracker.list_patients(self.user.id)
        if len(patients) == 0:
            self.show_error("Add a patient first, then you can book an appointment.")
            return
        self.patient_choices = {}
        labels = []
        for patient in patients:
            label = f"{patient.name} ({patient.id})"
            self.patient_choices[label] = patient.id
            labels.append(label)
        self.patient_picker.configure(values=labels)
        self.clear_fields([
            "appointment_patient", "appointment_date", "appointment_time", "appointment_reason",
        ])
        self.show_screen(self.appointment_form_screen, "appointment form")
        self.patient_picker.focus_set()

    # Runs when View details is pressed on the appointments screen.
    def view_selected_appointment(self):
        appointment_id = self.chosen_appointment_id()
        if appointment_id is None:
            return
        self.show_appointment_details(appointment_id)

    # Runs when an appointment row is double-clicked.
    def double_click_appointment(self, event):
        if self.appointment_table.identify_row(event.y) == "":
            return
        self.view_selected_appointment()

    # Goes back to the appointments list, with the viewed appointment chosen.
    def back_to_appointments(self):
        self.show_appointments()
        if self.viewing_appointment_id is not None:
            self.appointment_table.selection_set(self.viewing_appointment_id)
            self.appointment_table.see(self.viewing_appointment_id)

    # Shows one appointment: its facts, prescriptions and recommendations.
    # The add buttons only work once the appointment is completed.
    def show_appointment_details(self, appointment_id):
        appointment = self.tracker.get_appointment(self.user.id, appointment_id)
        patient = self.tracker.get_patient(self.user.id, appointment.patient_id)
        self.viewing_appointment_id = appointment.id
        self.appointment_details_title.set(f"Appointment {appointment.id}")
        self.appointment_details_subtitle.set(
            f"{patient.name}, {describe_time(appointment.when)}"
        )
        reason = appointment.reason
        if reason == "":
            reason = "None given"
        self.fill_info_block(self.appointment_info, [
            ("Patient", f"{patient.name} ({patient.id})"),
            ("When", describe_time(appointment.when)),
            ("Status", describe_status(appointment, datetime.now())),
            ("Reason", reason),
            ("Allergies", describe_allergies(patient.allergies)),
        ])

        for row_id in self.appointment_prescription_table.get_children():
            self.appointment_prescription_table.delete(row_id)
        prescriptions = self.tracker.prescriptions_for_appointment(self.user.id, appointment.id)
        for prescription in prescriptions:
            values = (
                prescription.id, prescription.medicine, prescription.dose,
                prescription.frequency, prescription.duration, prescription.status,
            )
            self.appointment_prescription_table.insert(
                "", "end", iid=prescription.id, values=values,
                tags=self.prescription_tags(prescription),
            )
        if len(prescriptions) == 0:
            self.appointment_prescription_table.insert(
                "", "end", values=("", "None yet."), tags=("closed",)
            )

        for row_id in self.recommendation_table.get_children():
            self.recommendation_table.delete(row_id)
        recommendations = self.tracker.recommendations_for_appointment(
            self.user.id, appointment.id
        )
        for recommendation in recommendations:
            self.recommendation_table.insert(
                "", "end", iid=recommendation.id,
                values=(recommendation.id, recommendation.text),
            )
        if len(recommendations) == 0:
            self.recommendation_table.insert(
                "", "end", values=("", "None yet."), tags=("closed",)
            )

        if appointment.status == COMPLETED:
            self.add_prescription_button.state(["!disabled"])
            self.add_recommendation_button.state(["!disabled"])
            self.not_completed_hint.grid_remove()
        else:
            self.add_prescription_button.state(["disabled"])
            self.add_recommendation_button.state(["disabled"])
            self.not_completed_hint.grid()
        self.show_screen(self.appointment_details_screen, "appointment details")

    # Stopped prescriptions show in grey.
    def prescription_tags(self, prescription):
        if prescription.status == ACTIVE:
            return ()
        return ("closed",)

    # Runs when a prescription row on the appointment details screen is
    # double-clicked. Opens that prescription's details.
    def double_click_appointment_prescription(self, event):
        prescription_id = self.appointment_prescription_table.identify_row(event.y)
        if prescription_id == "" or prescription_id not in self.tracker.prescriptions:
            return
        self.show_prescription_details(prescription_id, "appointment")

    # Runs when a recommendation row is double-clicked. Shows the whole
    # text in a pop-up, because long ones don't fit in the table.
    def double_click_recommendation(self, event):
        recommendation_id = self.recommendation_table.identify_row(event.y)
        if recommendation_id == "" or recommendation_id not in self.tracker.recommendations:
            return
        recommendation = self.tracker.recommendations[recommendation_id]
        messagebox.showinfo(
            "MediTrack",
            f"{recommendation.id} ({recommendation.appointment_id})\n\n{recommendation.text}",
            parent=self,
        )

    # Shows the prescriptions screen, with the filter and table filled in again.
    def show_prescriptions(self):
        self.filter_choices = {ALL_PATIENTS: None}
        labels = [ALL_PATIENTS]
        for patient in self.tracker.list_patients(self.user.id):
            label = f"{patient.name} ({patient.id})"
            self.filter_choices[label] = patient.id
            labels.append(label)
        self.prescription_filter.configure(values=labels)
        if self.fields["prescription_filter"].get() not in self.filter_choices:
            self.fields["prescription_filter"].set(ALL_PATIENTS)
        self.fill_prescription_table()
        self.show_screen(self.prescriptions_screen, "prescriptions")

    # Runs when a patient is picked in the filter. Tkinter passes in an event.
    def change_prescription_filter(self, event):
        self.fill_prescription_table()

    # Empties the prescription table, then adds one row per prescription for
    # the patient in the filter (or everyone). Active ones come first.
    def fill_prescription_table(self):
        for row_id in self.prescription_table.get_children():
            self.prescription_table.delete(row_id)
        choice = self.fields["prescription_filter"].get()
        patient_id = self.filter_choices[choice]
        prescriptions = self.tracker.list_prescriptions(self.user.id, patient_id)
        for prescription in prescriptions:
            patient = self.tracker.get_patient(self.user.id, prescription.patient_id)
            values = (
                prescription.id, patient.name, prescription.medicine, prescription.dose,
                prescription.frequency, prescription.duration, prescription.status,
            )
            self.prescription_table.insert(
                "", "end", iid=prescription.id, values=values,
                tags=self.prescription_tags(prescription),
            )
        self.prescriptions_subtitle.set(active_prescription_text(self.tracker, self.user.id))
        if len(prescriptions) > 0:
            self.no_prescriptions_label.grid_remove()
            return
        if patient_id is None:
            self.no_prescriptions_text.set(
                "No prescriptions yet. Open a completed appointment to add one."
            )
        else:
            patient = self.tracker.get_patient(self.user.id, patient_id)
            self.no_prescriptions_text.set(f"{patient.name} has no prescriptions yet.")
        self.no_prescriptions_label.grid()

    # Returns the ID of the prescription chosen in the table, or None (after
    # showing an error) if no row is chosen.
    def chosen_prescription_id(self):
        chosen = self.prescription_table.selection()
        if len(chosen) == 0:
            self.show_error("Choose a prescription in the list first.")
            return None
        return chosen[0]

    # Runs when View details is pressed on the prescriptions screen.
    def view_selected_prescription(self):
        prescription_id = self.chosen_prescription_id()
        if prescription_id is None:
            return
        self.show_prescription_details(prescription_id, "prescriptions")

    # Runs when a prescription row is double-clicked.
    def double_click_prescription(self, event):
        if self.prescription_table.identify_row(event.y) == "":
            return
        self.view_selected_prescription()

    # Shows every fact about one prescription. back_to says where the back
    # link goes: "prescriptions" (the list) or "appointment" (its appointment).
    def show_prescription_details(self, prescription_id, back_to):
        prescription = self.tracker.get_prescription(self.user.id, prescription_id)
        patient = self.tracker.get_patient(self.user.id, prescription.patient_id)
        appointment = self.tracker.get_appointment(self.user.id, prescription.appointment_id)
        self.viewing_prescription_id = prescription.id
        self.prescription_back_to = back_to

        self.prescription_details_title.set(
            f"{prescription.medicine} {prescription.dose}"
        )
        notes = prescription.notes
        if notes == "":
            notes = "None"
        pairs = [
            ("ID", prescription.id),
            ("Patient", f"{patient.name} ({patient.id})"),
            ("Allergies", describe_allergies(patient.allergies)),
            ("Medicine", prescription.medicine),
            ("Dose", prescription.dose),
            ("How often", prescription.frequency),
            ("How long", prescription.duration),
            ("Notes", notes),
            ("Appointment", f"{appointment.id}, {describe_time(appointment.when)}"),
        ]
        if prescription.status == ACTIVE:
            self.prescription_details_subtitle.set(f"Active, for {patient.name}")
            self.clear_fields(["stop_reason"])
            self.stop_area.grid()
        else:
            self.prescription_details_subtitle.set(
                f"Stopped on {prescription.stopped_on}, for {patient.name}"
            )
            stop_reason = prescription.stop_reason
            if stop_reason == "":
                stop_reason = "None given"
            pairs.append(("Stopped on", prescription.stopped_on))
            pairs.append(("Why stopped", stop_reason))
            self.stop_area.grid_remove()
        self.fill_info_block(self.prescription_info, pairs)

        if back_to == "appointment":
            self.prescription_back_button.configure(text="Back to appointment")
        else:
            self.prescription_back_button.configure(text="Back to prescriptions")
        self.show_screen(self.prescription_details_screen, "prescription details")

    # Runs when the back link on the prescription details screen is pressed.
    def leave_prescription_details(self):
        if self.prescription_back_to == "appointment":
            prescription = self.tracker.get_prescription(
                self.user.id, self.viewing_prescription_id
            )
            self.show_appointment_details(prescription.appointment_id)
            return
        self.show_prescriptions()
        self.prescription_table.selection_set(self.viewing_prescription_id)
        self.prescription_table.see(self.viewing_prescription_id)

    # Runs when View appointment is pressed on the prescription details screen.
    def view_prescription_appointment(self):
        prescription = self.tracker.get_prescription(self.user.id, self.viewing_prescription_id)
        self.show_appointment_details(prescription.appointment_id)

    # Fills an appointment drop-down with the completed appointments, and
    # picks chosen_id if given. Returns False (after showing an error) if
    # there are none.
    def fill_completed_appointment_picker(self, picker, key, chosen_id):
        self.appointment_choices = {}
        labels = []
        chosen_label = ""
        for appointment in self.tracker.list_appointments(self.user.id):
            if appointment.status != COMPLETED:
                continue
            patient = self.tracker.get_patient(self.user.id, appointment.patient_id)
            label = f"{appointment.id} · {patient.name} · {describe_time(appointment.when)}"
            self.appointment_choices[label] = appointment.id
            labels.append(label)
            if appointment.id == chosen_id:
                chosen_label = label
        if len(labels) == 0:
            self.show_error(
                "You have no completed appointments yet. Prescriptions and recommendations "
                "are added after an appointment, so mark one as completed first."
            )
            return False
        picker.configure(values=labels)
        self.fields[key].set(chosen_label)
        return True

    # Shows the prescription form. appointment_id picks the appointment
    # (or None to let the user pick), and back_to says where to go after.
    def show_add_prescription(self, appointment_id, back_to):
        found = self.fill_completed_appointment_picker(
            self.prescription_appointment_picker, "prescription_appointment", appointment_id
        )
        if not found:
            return
        self.form_back_to = back_to
        self.clear_fields([
            "prescription_medicine", "prescription_dose", "prescription_frequency",
            "prescription_duration", "prescription_notes",
        ])
        self.show_prescription_allergies(None)
        self.show_screen(self.prescription_form_screen, "prescription form")
        if appointment_id is None:
            self.prescription_appointment_picker.focus_set()
        else:
            self.entries["prescription_medicine"].focus_set()

    # Shows the chosen appointment's patient's allergies under the picker,
    # so they are in view while prescribing. Tkinter passes in an event.
    def show_prescription_allergies(self, event):
        choice = self.fields["prescription_appointment"].get()
        if choice not in self.appointment_choices:
            self.prescription_allergies.set("Choose an appointment to see the patient's allergies.")
            return
        appointment = self.tracker.get_appointment(self.user.id, self.appointment_choices[choice])
        patient = self.tracker.get_patient(self.user.id, appointment.patient_id)
        self.prescription_allergies.set(
            f"{patient.name}'s allergies: {describe_allergies(patient.allergies)}"
        )

    # Shows the recommendation form, like show_add_prescription.
    def show_add_recommendation(self, appointment_id, back_to):
        found = self.fill_completed_appointment_picker(
            self.recommendation_appointment_picker, "recommendation_appointment",
            appointment_id,
        )
        if not found:
            return
        self.form_back_to = back_to
        self.recommendation_box.delete("1.0", "end")
        self.show_screen(self.recommendation_form_screen, "recommendation form")
        if appointment_id is None:
            self.recommendation_appointment_picker.focus_set()
        else:
            self.recommendation_box.focus_set()

    # The add buttons on the appointment details screen.
    def add_prescription_to_viewed_appointment(self):
        self.show_add_prescription(self.viewing_appointment_id, "appointment")

    def add_recommendation_to_viewed_appointment(self):
        self.show_add_recommendation(self.viewing_appointment_id, "appointment")

    # The Add prescription button on the prescriptions screen.
    def add_prescription_from_list(self):
        self.show_add_prescription(None, "prescriptions")

    # Runs when Go back is pressed on either form.
    def leave_form(self):
        if self.form_back_to == "appointment":
            self.show_appointment_details(self.viewing_appointment_id)
        else:
            self.show_prescriptions()

    # ----- Medical history -----

    # Runs when Medical history is pressed on the patients screen.
    def history_of_selected_patient(self):
        chosen = self.patient_table.selection()
        if len(chosen) == 0:
            self.show_error("Choose a patient in the list first.")
            return
        self.history_patient_id = chosen[0]
        self.show_history()

    # Shows the open patient's documents, oldest first.
    def show_history(self):
        patient = self.tracker.get_patient(self.user.id, self.history_patient_id)
        self.history_subtitle.set(f"{patient.name} ({patient.id})")
        for row_id in self.document_table.get_children():
            self.document_table.delete(row_id)
        documents = self.tracker.list_medical_documents(self.user.id, patient.id)
        for document in documents:
            values = (document.id, document.title, document.file_name, document.added_on)
            self.document_table.insert("", "end", iid=document.id, values=values)
        if len(documents) == 0:
            self.no_documents_label.grid()
        else:
            self.no_documents_label.grid_remove()
        self.show_screen(self.history_screen, "medical history")

    # Goes back to the patients list, with this patient chosen.
    def back_to_patients(self):
        self.show_patients()
        self.select_patient_row(self.history_patient_id)

    # Shows the add-document form, empty.
    def show_add_document(self):
        patient = self.tracker.get_patient(self.user.id, self.history_patient_id)
        self.document_form_subtitle.set(f"For {patient.name} ({patient.id})")
        self.chosen_document_path = ""
        self.chosen_file_text.set("No file chosen")
        self.clear_fields(["document_title"])
        self.show_screen(self.document_form_screen, "document form")

    # Runs when Choose file is pressed. Opens the computer's file picker.
    def choose_document_file(self):
        path = filedialog.askopenfilename(
            parent=self, title="Choose a medical history document",
            filetypes=[("PDF or Word documents", "*.pdf *.doc *.docx")],
        )
        if not path:  # The picker was closed without choosing.
            return
        self.chosen_document_path = path
        self.chosen_file_text.set(os.path.basename(path))

    # Runs when Add document is pressed. Copies the file in and saves.
    def save_document(self):
        try:
            document = self.tracker.add_medical_document(
                self.user.id, self.history_patient_id, self.chosen_document_path,
                self.fields["document_title"].get(), self.data_folder,
            )
            self.tracker.save(self.path)
        except MediTrackError as error:
            self.show_error(str(error))
            return
        self.status.set(f"Added {document.id}: {document.title}.")
        self.show_history()
        self.document_table.selection_set(document.id)
        self.document_table.see(document.id)

    # Runs when Open is pressed: opens the chosen document in the computer's
    # usual app for that kind of file (like Preview for a PDF on a Mac).
    def open_selected_document(self):
        chosen = self.document_table.selection()
        if len(chosen) == 0:
            self.show_error("Choose a document in the list first.")
            return
        try:
            path = self.tracker.medical_document_path(self.user.id, chosen[0], self.data_folder)
            open_file(path)
        except (MediTrackError, OSError) as error:
            self.show_error(str(error))
            return
        self.status.set(f"Opened {chosen[0]}.")

    # Runs when a document row is double-clicked.
    def double_click_document(self, event):
        if self.document_table.identify_row(event.y) == "":
            return
        self.open_selected_document()

    # Runs when Enter is pressed in any text box. It presses the main button
    # of the screen that is showing. Tkinter passes in an event we don't need.
    def press_enter(self, event):
        if self.current_screen == "sign in":
            self.sign_in()
        elif self.current_screen == "sign up":
            self.sign_up()
        elif self.current_screen == "patient form":
            self.save_patient()
        elif self.current_screen == "appointment form":
            self.book_appointment()
        elif self.current_screen == "prescription form":
            self.save_prescription()
        elif self.current_screen == "prescription details":
            self.stop_viewed_prescription()
        elif self.current_screen == "document form":
            self.save_document()

    # Empties the text boxes whose keys are given.
    def clear_fields(self, keys):
        for key in keys:
            self.fields[key].set("")

    # Shows an error in a pop-up box and on the status line.
    def show_error(self, message):
        self.status.set(f"Error: {message}")
        messagebox.showerror("MediTrack", message, parent=self)

    # ----- Actions -----

    # Checks the email and password.
    # If they match, shows the signed-in screen. 
    def sign_in(self):
        email = self.fields["sign_in_email"].get()
        password = self.fields["sign_in_password"].get()
        try:
            self.user = self.tracker.sign_in(email, password)
        except MediTrackError as error:
            self.clear_fields(["sign_in_password"])
            self.show_error(str(error))
            return
        self.clear_fields(["sign_in_email", "sign_in_password"])
        self.status.set(f"Welcome back, {self.user.name}.")
        self.show_signed_in()

    # Checks the details, creates the account and shows the signed-in screen.
    def sign_up(self):
        name = self.fields["sign_up_name"].get()
        specialty = self.fields["sign_up_specialty"].get()
        email = self.fields["sign_up_email"].get()
        password = self.fields["sign_up_password"].get()
        confirm = self.fields["sign_up_confirm"].get()
        try:
            self.tracker.check_email_available(email)
            check_password(password)
            if confirm != password:
                raise MediTrackError("Passwords do not match. Type the same password again.")
            professional = self.tracker.create_account(name, specialty, email, password)
            self.tracker.save(self.path)
        except MediTrackError as error:
            self.clear_fields(["sign_up_password", "sign_up_confirm"])
            self.show_error(str(error))
            return
        self.clear_fields([
            "sign_up_name", "sign_up_specialty", "sign_up_email",
            "sign_up_password", "sign_up_confirm",
        ])
        self.user = professional
        self.status.set(f"Created account for {professional.name} ({professional.id}).")
        self.show_signed_in()

    # Runs when Add patient or Save changes is pressed. Checks the details,
    def save_patient(self):
        name = self.fields["patient_name"].get()
        date_of_birth = self.fields["patient_birth"].get()
        phone = self.fields["patient_phone"].get()
        allergies_text = self.fields["patient_allergies"].get()
        try:
            allergies = parse_allergies(allergies_text)
            if self.editing_patient_id is None:
                patient = self.tracker.add_patient(
                    self.user.id, name, date_of_birth, phone, allergies
                )
                message = f"Added patient {patient.name} ({patient.id})."
            else:
                patient = self.tracker.get_patient(self.user.id, self.editing_patient_id)
                same_name = clean_text(name, "Name") == patient.name
                same_birthday = parse_date_of_birth(date_of_birth) == patient.date_of_birth
                same_phone = parse_phone(phone) == patient.phone
                same_allergies = allergies == patient.allergies
                if same_name and same_birthday and same_phone and same_allergies:
                    self.status.set("No changes made.")
                    self.show_patients()
                    self.select_patient_row(patient.id)
                    return
                self.tracker.edit_patient(
                    self.user.id, patient.id, name, date_of_birth, phone, allergies
                )
                message = f"Saved changes to {patient.name} ({patient.id})."
            self.tracker.save(self.path)
        except MediTrackError as error:
            self.show_error(str(error))
            return
        self.status.set(message)
        self.show_patients()
        self.select_patient_row(patient.id)

    # Runs when Book appointment is pressed. Checks the details
    def book_appointment(self):
        choice = self.fields["appointment_patient"].get()
        if choice not in self.patient_choices:
            self.show_error("Choose a patient from the list.")
            return
        patient_id = self.patient_choices[choice]
        reason = self.fields["appointment_reason"].get()
        try:
            when = join_date_and_time(
                self.fields["appointment_date"].get(), self.fields["appointment_time"].get()
            )
            appointment = self.tracker.book_appointment(self.user.id, patient_id, when, reason)
            self.tracker.save(self.path)
        except MediTrackError as error:
            self.show_error(str(error))
            return
        patient = self.tracker.get_patient(self.user.id, patient_id)
        self.status.set(
            f"Booked {appointment.id}: {patient.name}, {describe_time(appointment.when)}."
        )
        self.show_appointments()
        self.appointment_table.selection_set(appointment.id)
        self.appointment_table.see(appointment.id)

    # Runs when Cancel appointment is pressed. 
    def cancel_selected_appointment(self):
        appointment_id = self.chosen_appointment_id()
        if appointment_id is None:
            return
        appointment = self.tracker.get_appointment(self.user.id, appointment_id)
        patient = self.tracker.get_patient(self.user.id, appointment.patient_id)
        sure = messagebox.askyesno(
            "MediTrack",
            f"Cancel {appointment.id} with {patient.name}, {describe_time(appointment.when)}?",
            parent=self,
        )
        if not sure:
            self.status.set("Not cancelled.")
            return
        try:
            self.tracker.cancel_appointment(self.user.id, appointment.id)
            self.tracker.save(self.path)
        except MediTrackError as error:
            self.show_error(str(error))
            return
        self.status.set(f"Cancelled {appointment.id}.")
        self.show_appointments()
        self.appointment_table.selection_set(appointment.id)

    # Runs when Mark completed is pressed. meditrack_core refuses if the
    # appointment isn't booked or hasn't started yet, and we show why.
    def complete_selected_appointment(self):
        appointment_id = self.chosen_appointment_id()
        if appointment_id is None:
            return
        try:
            appointment = self.tracker.complete_appointment(self.user.id, appointment_id)
            self.tracker.save(self.path)
        except MediTrackError as error:
            self.show_error(str(error))
            return
        self.status.set(f"Marked {appointment.id} as completed.")
        self.show_appointments()
        self.appointment_table.selection_set(appointment.id)

    # Runs when Add prescription is pressed on the form. If the medicine
    # matches one of the patient's allergies, asks before adding it anyway.
    def save_prescription(self):
        choice = self.fields["prescription_appointment"].get()
        if choice not in self.appointment_choices:
            self.show_error("Choose an appointment from the list.")
            return
        appointment_id = self.appointment_choices[choice]
        details = (
            self.fields["prescription_medicine"].get(),
            self.fields["prescription_dose"].get(),
            self.fields["prescription_frequency"].get(),
            self.fields["prescription_duration"].get(),
            self.fields["prescription_notes"].get(),
        )
        try:
            appointment = self.tracker.get_completed_appointment(self.user.id, appointment_id)
            patient = self.tracker.get_patient(self.user.id, appointment.patient_id)
            try:
                prescription = self.tracker.add_prescription(
                    self.user.id, appointment.id, *details
                )
            except ConflictError:
                # Every other detail is fine; only the allergy check failed.
                matches = self.tracker.allergy_matches(patient, details[0])
                sure = messagebox.askyesno(
                    "MediTrack",
                    f"Warning: {patient.name} is allergic to {', '.join(matches)}.\n\n"
                    f"Prescribe {details[0].strip()} anyway?",
                    icon="warning", default="no", parent=self,
                )
                if not sure:
                    self.status.set("Prescription not added.")
                    return
                prescription = self.tracker.add_prescription(
                    self.user.id, appointment.id, *details, allow_allergy=True
                )
            self.tracker.save(self.path)
        except MediTrackError as error:
            self.show_error(str(error))
            return
        self.status.set(
            f"Added {prescription.id}: {prescription.medicine} {prescription.dose} "
            f"for {patient.name}."
        )
        self.after_adding(appointment.id, prescription.id)

    # Runs when Add recommendation is pressed on the form.
    def save_recommendation(self):
        choice = self.fields["recommendation_appointment"].get()
        if choice not in self.appointment_choices:
            self.show_error("Choose an appointment from the list.")
            return
        text = self.recommendation_box.get("1.0", "end")
        try:
            recommendation = self.tracker.add_recommendation(
                self.user.id, self.appointment_choices[choice], text
            )
            self.tracker.save(self.path)
        except MediTrackError as error:
            self.show_error(str(error))
            return
        patient = self.tracker.get_patient(self.user.id, recommendation.patient_id)
        self.status.set(f"Added {recommendation.id} for {patient.name}.")
        self.after_adding(recommendation.appointment_id, None)

    # After adding, goes back where the form was opened from: the
    # appointment (showing the new entry) or the prescriptions list.
    def after_adding(self, appointment_id, prescription_id):
        if self.form_back_to == "appointment" or prescription_id is None:
            self.show_appointment_details(appointment_id)
            return
        # Show everyone, so the new prescription is sure to be in the list.
        self.fields["prescription_filter"].set(ALL_PATIENTS)
        self.show_prescriptions()
        self.prescription_table.selection_set(prescription_id)
        self.prescription_table.see(prescription_id)

    # Runs when Stop prescription is pressed on the prescriptions screen.
    # Opens the prescription's details, where the reason can be typed.
    def stop_selected_prescription(self):
        prescription_id = self.chosen_prescription_id()
        if prescription_id is None:
            return
        prescription = self.tracker.get_prescription(self.user.id, prescription_id)
        if prescription.status != ACTIVE:
            self.show_error(f"{prescription.id} is already stopped.")
            return
        self.show_prescription_details(prescription.id, "prescriptions")
        self.entries["stop_reason"].focus_set()
        self.status.set("Type a reason if you like, then press Stop prescription.")

    # Runs when Stop prescription is pressed on the details screen. Asks
    # first, then stops it with the optional reason.
    def stop_viewed_prescription(self):
        prescription = self.tracker.get_prescription(self.user.id, self.viewing_prescription_id)
        if prescription.status != ACTIVE:
            return
        patient = self.tracker.get_patient(self.user.id, prescription.patient_id)
        sure = messagebox.askyesno(
            "MediTrack",
            f"Stop {prescription.id} ({prescription.medicine} {prescription.dose}) "
            f"for {patient.name}?",
            parent=self,
        )
        if not sure:
            self.status.set("Not stopped.")
            return
        try:
            self.tracker.stop_prescription(
                self.user.id, prescription.id, self.fields["stop_reason"].get()
            )
            self.tracker.save(self.path)
        except MediTrackError as error:
            self.show_error(str(error))
            return
        self.status.set(f"Stopped {prescription.id}.")
        self.show_prescription_details(prescription.id, self.prescription_back_to)

    # Signs out the professional, clears the fields and shows the sign-in screen.
    def sign_out(self):
        self.status.set(f"Signed out {self.user.name}.")
        self.user = None
        self.editing_patient_id = None
        self.viewing_appointment_id = None
        self.viewing_prescription_id = None
        self.history_patient_id = None
        self.chosen_document_path = ""
        self.clear_fields(["patient_name", "patient_birth", "patient_phone", "patient_allergies"])
        self.clear_fields(["patient_search"])
        self.clear_fields([
            "appointment_patient", "appointment_date", "appointment_time", "appointment_reason",
        ])
        self.clear_fields([
            "prescription_appointment", "prescription_medicine", "prescription_dose",
            "prescription_frequency", "prescription_duration", "prescription_notes",
            "recommendation_appointment", "stop_reason", "document_title",
        ])
        self.fields["prescription_filter"].set(ALL_PATIENTS)
        self.recommendation_box.delete("1.0", "end")
        self.show_sign_in()


## The main function, which runs when the file is started directly.
def main():
    root = tk.Tk()
    root.title("MediTrack")
    root.minsize(960, 700)
    try:
        tracker = MediTrack.load(DATA_FILE)
    except MediTrackError as error:
        root.withdraw()
        messagebox.showerror(
            "MediTrack", f"{error}\n\nFix or move the file, then try again. It has not been changed."
        )
        return 1
    MediTrackApp(root, tracker, DATA_FILE)
    root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
