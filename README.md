# Cold Email Sender — Wizard

A Python Tkinter-based GUI application to send personalized cold emails in bulk using Gmail app passwords.

---

## Features

- User-friendly wizard interface to select email accounts and send emails.
- Supports loading recipient data from Excel (.xlsx) files.
- Allows selection of email, subject, and mark-done columns from the Excel file.
- Supports fixed or column-based dynamic email subjects.
- Editable HTML email body with placeholders for personalization (e.g., `{{name}}`).
- Round-robin email account sending to distribute load.
- Progress log with detailed send status and automatic updates.
- Configurable sending range (rows) and sleep interval between emails.
- Safely updates the original Excel file with 'done' marks after successful sends.
- Prevents accidental closure during sending with user confirmation.
- Multi-threaded sending to keep GUI responsive.

---

## Requirements

- Python 3.7 or above
- Packages: `pandas`, `openpyxl`, `tkinter` (usually bundled with Python)

Install necessary packages via pip:


---

## Usage

1. Start the application by running the script:


2. Step 1: Add Gmail email accounts with app passwords (one or more) and select which to use.

3. Step 2: In the email sender window:

- Select an Excel `.xlsx` file containing recipient data.
- Choose the columns for recipient emails, subject (or enter fixed subject), and optional mark-done column.
- Configure row ranges and sleep intervals between sending emails.
- Customize the email body using HTML and placeholders corresponding to Excel column names.
- Click **Start Sending** to begin the email campaign.

4. Monitor sending progress and logs in real-time.

5. The Excel file is updated with "done" status in the mark-done column for successfully sent emails.

---

## Notes

- Uses Gmail SMTP with app passwords for authentication.
- Email body supports HTML and dynamic placeholders for personalized messages.
- Sleeping between sends helps reduce chances of being flagged as spam.
- The app respects user interruptions by confirming before stopping the sending process.
- Designed for professional use with multiple accounts and large recipient lists.

---

## Security & Privacy

- Email account passwords are stored locally in `accounts.json` file encrypted by the user environment.
- App passwords are recommended instead of regular Gmail passwords.
- Do not share your account credentials.

---

## License

This application is open-source and free to use without warranty.

---

## Disclaimer

This tool is provided as-is for educational and professional outreach purposes. Users should comply with email sending regulations and respect recipient privacy.
