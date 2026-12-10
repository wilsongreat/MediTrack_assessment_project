# MediTrack

MediTrack helps a medical professional keep track of their patients, appointments, prescriptions and recommendations. Each professional signs in to their own account and only sees their own records.

It comes in two versions that share the same core code and the same data file:

- **Text version** (`main.py`): runs in the terminal with numbered menus.
- **Window version** (`gui.py`): a desktop app built with Tkinter.

## Features

**Accounts**
- Sign up with your name, specialty, email and a password of 10 to 128 characters.
- Sign in with your email and password. Passwords are stored as salted hashes, never as plain text.
- In the window version, password boxes have a **Show / Hide** button.

**Patients**
- Add and edit patients with their name, date of birth, phone number (optional) and up to 20 allergies.
- The same patient can't be added twice: the check uses name and date of birth.
- In the window version, search patients by name, phone or ID.

**Appointments**
- Book an appointment for a patient at a future date and time, with an optional reason.
- You can't book two appointments at the same time.
- List, view, cancel or mark appointments as completed.

**Prescriptions and recommendations**
- After an appointment is completed, add prescriptions (medicine, dose, how often, how long, notes) and written recommendations to it.
- Typing a plain number for "how often" or "how long" adds the unit for you, so `3` becomes "3 times daily" and `7` becomes "7 days".
- If the medicine looks like one of the patient's allergies, MediTrack warns you and only adds it if you confirm.
- List a patient's prescriptions and stop a prescription, with an optional reason.

**Medical history** (window version only)
- Attach PDF or Word documents (up to 20 MB) to a patient and open them later.
- Files are checked by their contents, not just their name, so a renamed file is rejected.

**Saving**
- Everything is saved automatically to `data/meditrack_data.json` after each change and loaded at startup.
- Files are saved safely: MediTrack writes a temporary file first and then swaps it in, so a crash can't leave a half-written data file.
- Data files from older versions of MediTrack load without problems.

## Project structure

```
assesment_project/
├── main.py                  Text version (start here for the terminal app)
├── gui.py                   Window version (start here for the desktop app)
├── core/                    Shared code used by both versions
│   ├── __init__.py          Makes core a package so you can write "from core import ..."
│   ├── records.py           Settings, errors, input checks and record types
│   ├── tracker.py           The MediTrack class: all the rules for accounts, patients,
│   │                        appointments, prescriptions and documents
│   └── storage.py           Saving and loading the data file, copying documents
├── data/                    Created and filled by the app (not stored in git)
│   ├── meditrack_data.json  All saved records
│   └── medical_history/     Copies of attached documents
└── tests/
    └── test_meditrack.py    Automated tests
```

## How to run it

### 1. What you need

- **Python 3.9 or later.** Check with `python3 --version`.
- **No extra packages.** MediTrack only uses Python's standard library, so there's nothing to `pip install`.
- **Tkinter**, for the window version only. Check it with `python3 -m tkinter`: a small window should open.

### 2. Get into the project folder

```bash
cd assesment_project
```

### 3. Start the app

Text version:

```bash
python3 main.py
```

Window version:

```bash
python3 gui.py
```

On Windows, use `python` or `py` instead of `python3`.

### 4. First use

1. Choose **Sign up** and create an account.
2. Add a patient.
3. Book an appointment for them.
4. Once the appointment is completed, mark it as completed. Then you can add prescriptions and recommendations to it.

In the text version, type `cancel` at any question to go back to the menu, and `0` to sign out or exit.

### 5. Run the tests

From the project folder, run the test file:

```bash
python3 tests/test_meditrack.py
```

Each test prints `Passed:`, `Failed:` or `Skipped:` followed by its name. At the end you'll see how many tests ran, how long they took, and how many passed, failed or were skipped:

```
Passed: AccountTests.test_sign_in
...
Ran 39 tests in 1.53 seconds.
39 passed, 0 failed, 0 skipped.
```

If a test fails, the reason is printed after the list. If Tkinter isn't installed, the window tests are skipped rather than failed.

## Tkinter problems on macOS

- **Homebrew Python** doesn't include Tkinter, so `gui.py` fails with `No module named '_tkinter'`. `brew install python-tk@3.14` adds it (match the number to your Python version), but on older macOS versions Homebrew may try to build Python from source, and that can fail.
- **The system Python** at `/usr/bin/python3` can crash when it opens a window, with a `macOS 13 ... required` message.
- **What works:** a Python that comes with its own Tkinter, such as the installer from [python.org](https://www.python.org/downloads/) or a [python-build-standalone](https://github.com/astral-sh/python-build-standalone) release.

## Good to know

- **Use one version at a time.** Both versions use the same data file, and each one keeps its own copy in memory. If both are open, the one that saves last overwrites the other's changes.
- **Starting fresh:** to start with no data, close the app and delete the `data/` folder. It is created again on the next run.
- **If the data file is damaged,** MediTrack shows an error and stops without changing the file. Fix or move the file, then start the app again.

## Limitations

- **Not for real patient data.** The data file is plain, unencrypted JSON. Use made-up records only.
- **Nothing can be deleted.** Patients can be edited but not removed. Appointments can only be cancelled and prescriptions can only be stopped.
- **Limited medicine checks.** The allergy check matches names only. MediTrack doesn't check doses or drug interactions.
- **Some features are only in the window version:** patient search and medical history documents.

## GenAI acknowledgment

Generative AI tools were used to assist with reviewing and  debugging this work and also in giving testcase ideas.
