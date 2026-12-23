"""Generates the FICTIONAL sample policy documents in backend/sample_policies/.
Run:  python -m scripts.generate_sample_policies   (needs `pip install reportlab`, see requirements-dev.txt)
The generated files are committed, so you only need to re-run this if you edit the text below."""
from pathlib import Path

from docx import Document
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import ListFlowable, ListItem, PageBreak, Paragraph, SimpleDocTemplate, Spacer

OUT = Path(__file__).resolve().parent.parent / "sample_policies"
COMPANY = "Northwind Dynamics (fictional company)"
BANNER = "FICTIONAL DEMONSTRATION CONTENT - not an actual company policy."

POLICIES = [
    {
        "file": "leave_and_attendance_policy.pdf", "title": "Leave and Attendance Policy", "version": "LAP-2026-01",
        "break_every": 3,
        "sections": [
            ("1. Policy Overview", [
                "This policy explains how Northwind Dynamics employees earn, request and record leave, and what is expected of them regarding attendance. It aims to balance employee wellbeing with business continuity."]),
            ("2. Scope", [
                "This policy applies to all full-time and part-time employees. Contractors and interns are covered only by the attendance rules in section 8. Part-time employees receive leave on a pro-rata basis."]),
            ("3. Annual Leave", [
                "Full-time employees receive 18 days of paid annual leave per calendar year, accrued at 1.5 days per month of service.",
                "- Eligibility: annual leave can be taken only after the employee has completed 3 months of service.",
                "- Carry forward: a maximum of 5 unused annual leave days may be carried into the next year. Days above 5 lapse on 31 March.",
                "- Notice: leave of up to 3 days needs 2 working days notice; leave of 4 or more days needs 10 working days notice.",
                "- Encashment: unused annual leave cannot be encashed while employed. Eligible untaken days are paid out on resignation, up to a maximum of 10 days."]),
            ("4. Sick Leave", [
                "Employees receive 10 days of paid sick leave per calendar year. Sick leave does not carry forward.",
                "- Employees must inform their manager before the start of working hours on the first day of absence.",
                "- A medical certificate from a registered doctor is required when sick leave exceeds 2 consecutive working days.",
                "- Sick leave taken immediately before or after a public holiday may require a medical certificate regardless of duration.",
                "Example: an employee who is unwell on Monday, Tuesday and Wednesday must submit a medical certificate on return, because the absence exceeds 2 consecutive working days."]),
            ("5. Casual Leave", [
                "Employees receive 6 days of casual leave per year for short personal needs. Casual leave cannot be combined with annual leave, and no more than 2 days may be taken consecutively. It does not carry forward."]),
            ("6. Parental Leave", [
                "- Maternity leave: 20 weeks of paid leave for eligible employees who have completed 12 months of service, which may start up to 4 weeks before the expected delivery date.",
                "- Paternity leave: 10 working days of paid leave, to be taken within 3 months of the birth or adoption of a child.",
                "- Adoption leave: 8 weeks of paid leave for the primary adopting parent."]),
            ("7. How to Apply for Leave", [
                "Leave requests are submitted through the HR portal under 'My Leave'. The employee's line manager approves or rejects the request within 2 working days. Unapproved leave is treated as unauthorised absence. For sick leave, the request is raised retrospectively on the day of return and the medical certificate (if required) is attached.",
                "Public holidays follow the annual holiday calendar published by HR each December."]),
            ("8. Attendance and Working Hours", [
                "Standard working hours are 9:30 to 18:00 Monday to Friday, including a 30-minute break. Core collaboration hours are 10:30 to 16:00, during which employees are expected to be available.",
                "- Late arrival: employees may arrive up to 15 minutes late on up to 3 occasions per month without a deduction.",
                "- Repeated lateness: more than 3 late arrivals in a month is recorded and discussed with the line manager. Continued lateness may lead to half-day leave deduction.",
                "- Unauthorised absence: 3 or more consecutive days of absence without information is treated as absconding and may result in disciplinary action.",
                "Note: this policy does not cover sabbaticals or unpaid career breaks. Employees should speak to HR about such requests."]),
        ],
    },
    {
        "file": "work_from_home_policy.docx", "title": "Work From Home Policy", "version": "WFH-2026-02",
        "break_every": 3,
        "sections": [
            ("1. Policy Overview", [
                "Northwind Dynamics supports flexible working. This policy sets out who may work from home, how often, and what standards apply when doing so."]),
            ("2. Scope", [
                "The policy applies to permanent employees in roles that can be performed remotely. Roles that require physical presence, such as facilities, lab and reception staff, are not eligible for regular work from home."]),
            ("3. Eligibility", [
                "- Employees must have completed their 6-month probation period before they can work from home regularly.",
                "- Employees on a performance improvement plan are not eligible until the plan is closed.",
                "- Employees need a suitable workspace and a stable internet connection of at least 25 Mbps."]),
            ("4. Work From Home Entitlement", [
                "Eligible employees may work from home up to 2 days per week, agreed in advance with the line manager. Team-wide office days (Tuesday and Thursday) are mandatory for in-person collaboration unless the manager approves an exception.",
                "Additional work-from-home days, for example during severe weather, transport strikes or personal emergencies, may be approved by the manager on a one-off basis, up to 10 additional days per year.",
                "Example: an employee who wants to work from home on a Tuesday needs written manager approval for that exception, because Tuesday is a mandatory office day."]),
            ("5. Working Hours and Availability", [
                "Remote employees follow standard working hours and must be reachable on chat and video during core hours (10:30 to 16:00). Calendars must be kept up to date. Employees must attend team meetings with their camera on unless bandwidth is a problem."]),
            ("6. Equipment and Allowances", [
                "- The company provides a laptop. Employees may borrow a monitor and keyboard from the IT desk for up to 6 months.",
                "- A one-time home-office setup allowance of INR 10,000 is available after 12 months of service, claimed against receipts.",
                "- A monthly internet allowance of INR 1,000 is paid to employees who work from home at least 6 days per month."]),
            ("7. Security Requirements", [
                "Work-from-home employees must connect through the company VPN, keep the screen locked when away, avoid public Wi-Fi without VPN, and never let family members use company devices. Confidential calls should be taken in a private space. Details are in the IT and Information Security Policy."]),
            ("8. How to Request Work From Home", [
                "Raise a request in the HR portal under 'Remote Work' at least one working day ahead. The manager approves within one working day. Managers may withdraw work-from-home arrangements with 5 working days notice for business reasons."]),
        ],
    },
    {
        "file": "employee_code_of_conduct.docx", "title": "Employee Code of Conduct", "version": "COC-2026-01",
        "break_every": 3,
        "sections": [
            ("1. Policy Overview", [
                "This Code of Conduct describes the behaviour Northwind Dynamics expects from all employees. It supports a respectful, honest and safe workplace."]),
            ("2. Scope", [
                "The Code applies to all employees, contractors and interns, in the office, working remotely, at company events, on business travel and in any online communication related to work."]),
            ("3. Respect and Anti-Harassment", [
                "- Treat colleagues, customers and partners with courtesy and respect.",
                "- Harassment, bullying, discrimination, and offensive jokes or messages based on gender, religion, caste, race, age, disability or sexual orientation are prohibited.",
                "- Employees who experience or witness harassment should report it to HR or to the Internal Committee. Retaliation against anyone who reports in good faith is itself a serious violation.",
                "Example: sharing an offensive meme in a team chat is a breach of this section even if it was meant as a joke."]),
            ("4. Conflicts of Interest and Gifts", [
                "Employees must disclose to HR any outside business interest, second job, or family relationship with a supplier or competitor that could influence their judgment.",
                "- Gifts: employees may accept gifts worth up to INR 2,500 from vendors. Anything above that value must be declined or handed to HR.",
                "- Cash or cash equivalents, such as gift vouchers, may never be accepted.",
                "- Hospitality such as business meals is acceptable when reasonable and infrequent."]),
            ("5. Confidentiality", [
                "Employees must protect confidential company, customer and employee information both during and after employment. Do not discuss confidential matters in public places or on social media. Documents must be shared only with people who need them to do their jobs."]),
            ("6. Use of Company Resources and Social Media", [
                "Company assets are for business use; limited reasonable personal use is allowed if it does not interfere with work. Employees must not speak on behalf of the company on social media unless authorised by Corporate Communications."]),
            ("7. Absence and Honesty Rules", [
                "Employees must record attendance and leave truthfully. Submitting false documents, including medical certificates, is a serious breach. For reference, a medical certificate is required for sick leave longer than 3 consecutive days."]),
            ("8. Reporting Concerns and Disciplinary Action", [
                "Concerns can be raised with a manager, HR, or anonymously through the Ethics Hotline at ethics.northwind.example (fictional). Reports are investigated within 30 days where possible.",
                "Breaches of this Code may lead to disciplinary action ranging from a verbal warning and written warning to suspension or termination, depending on severity. Employees are given an opportunity to respond before any decision is made."]),
        ],
    },
    {
        "file": "travel_and_reimbursement_policy.pdf", "title": "Travel and Reimbursement Policy", "version": "TRP-2026-03",
        "break_every": 3,
        "sections": [
            ("1. Policy Overview", [
                "This policy defines how employees book business travel and claim reimbursement for approved business expenses at Northwind Dynamics."]),
            ("2. Scope", [
                "It applies to all employees travelling on company business. Commuting between home and the regular office is not reimbursable."]),
            ("3. Travel Approval and Booking", [
                "- All business trips need prior written approval from the line manager. Trips over 5 working days or costing above INR 50,000 also need Department Head approval.",
                "- Book through the company travel desk at least 7 days in advance whenever possible.",
                "- Flights: economy class for flights under 6 hours. Business class is allowed only for flights over 6 hours and with VP approval.",
                "- Train travel: AC 2-tier or equivalent is eligible."]),
            ("4. Accommodation and Meals", [
                "- Hotel limit: up to INR 6,000 per night in metro cities (Mumbai, Delhi, Bengaluru, Hyderabad, Chennai, Kolkata) and INR 4,000 per night elsewhere, including taxes.",
                "- Meal allowance: INR 1,500 per day for domestic travel and USD 60 per day for international travel. Alcohol is not reimbursable.",
                "- Travelling employees may claim local transport such as taxis and ride-hailing for business purposes.",
                "Example: an employee on a two-night trip to Pune may claim up to INR 8,000 for the hotel (2 x INR 4,000), since Pune is not a metro city under this policy."]),
            ("5. Personal Vehicle and Other Expenses", [
                "Use of a personal car for business is reimbursed at INR 12 per kilometre and INR 5 per kilometre for a two-wheeler, with a logbook. Parking and tolls are reimbursed against receipts. Phone and internet charges are reimbursable only when travelling internationally."]),
            ("6. How to Claim Reimbursement", [
                "1. Submit the claim in the Expense Portal within 30 days of returning from the trip or incurring the expense. Late claims need Finance Controller approval.",
                "2. Attach original receipts or invoices for every expense above INR 500.",
                "3. The line manager approves the claim within 5 working days.",
                "4. Finance verifies the claim and pays the approved amount into the employee's salary account within 10 working days of approval."]),
            ("7. Advances and Non-Reimbursable Items", [
                "Employees may request a travel advance of up to 80 percent of the estimated trip cost. Unused advance must be returned within 15 days of the trip. Not reimbursable: fines and penalties, personal entertainment, minibar items, travel insurance upgrades and expenses for family members."]),
        ],
    },
    {
        "file": "it_and_information_security_policy.pdf", "title": "IT and Information Security Policy", "version": "ITS-2026-02",
        "break_every": 3,
        "sections": [
            ("1. Policy Overview", [
                "This policy protects Northwind Dynamics data, systems and customers from loss, theft and misuse. Every employee is responsible for information security."]),
            ("2. Scope", [
                "It covers all employees, contractors and any device, network, account or application used to access company information, whether company-owned or personal."]),
            ("3. Passwords and Authentication", [
                "- Passwords must be at least 14 characters long and must not be reused across systems.",
                "- Multi-factor authentication (MFA) is mandatory for email, VPN and all cloud applications.",
                "- Passwords must be changed every 180 days or immediately if compromise is suspected.",
                "- Never share passwords. IT will never ask you for your password."]),
            ("4. Devices and Remote Access", [
                "- Company laptops use full-disk encryption and must lock automatically after 5 minutes of inactivity.",
                "- Employees must connect to the company VPN when working outside the office.",
                "- Personal devices may access email only through the approved mobile application management (MAM) app. Storing company files on personal devices is prohibited.",
                "- Removable media such as USB drives are blocked by default. Exceptions need written approval from the IT Security team."]),
            ("5. Data Classification and Handling", [
                "Information is classified as Public, Internal, Confidential or Restricted. Confidential and Restricted data (customer data, financials, source code, employee records) must be encrypted when sent outside the company and shared only through approved tools. Do not upload company data to unapproved AI tools or public file-sharing services.",
                "Example: sending a spreadsheet of customer details to a personal email account is a policy violation."]),
            ("6. Email, Phishing and Software", [
                "Do not click links or open attachments from unknown senders. Report suspicious emails with the 'Report Phishing' button. Only software approved by IT may be installed; employees must not disable antivirus or security updates."]),
            ("7. Reporting Security Incidents", [
                "Lost or stolen devices, suspected phishing clicks, and any suspected data breach must be reported to the IT Service Desk (itdesk.northwind.example, fictional) within 2 hours of discovery. Do not attempt to investigate on your own. Prompt reporting is never penalised; concealment may lead to disciplinary action.",
                "On leaving the company, employees must return all devices and their access is disabled on the last working day."]),
        ],
    },
]


def make_pdf(p: dict) -> None:
    ss = getSampleStyleSheet()
    banner = ParagraphStyle("b", parent=ss["Normal"], textColor="#b00020", fontSize=9)
    doc = SimpleDocTemplate(str(OUT / p["file"]), pagesize=A4, leftMargin=2.2 * cm, rightMargin=2.2 * cm,
                            topMargin=2 * cm, bottomMargin=2 * cm, title=p["title"], author=COMPANY)
    story = [Paragraph(p["title"], ss["Title"]), Paragraph(f"{COMPANY} | Document {p['version']}", ss["Normal"]),
             Paragraph(BANNER, banner), Spacer(1, 10)]
    for i, (head, paras) in enumerate(p["sections"]):
        if i and i % p["break_every"] == 0:
            story.append(PageBreak())
        story.append(Paragraph(head, ss["Heading2"]))
        bullets = []
        for t in paras:
            if t.startswith("- "):
                bullets.append(ListItem(Paragraph(t[2:], ss["BodyText"])))
                continue
            if bullets:
                story.append(ListFlowable(bullets, bulletType="bullet", start="•")); bullets = []
            story.append(Paragraph(t, ss["BodyText"]))
        if bullets:
            story.append(ListFlowable(bullets, bulletType="bullet", start="•"))
        story.append(Spacer(1, 6))
    doc.build(story)


def make_docx(p: dict) -> None:
    d = Document()
    d.core_properties.title = p["title"]
    d.add_heading(p["title"], 0)
    d.add_paragraph(f"{COMPANY} | Document {p['version']}")
    d.add_paragraph(BANNER)
    for i, (head, paras) in enumerate(p["sections"]):
        if i and i % p["break_every"] == 0:
            d.add_page_break()
        d.add_heading(head, 1)
        for t in paras:
            d.add_paragraph(t[2:], style="List Bullet") if t.startswith("- ") else d.add_paragraph(t)
    d.save(OUT / p["file"])


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for pol in POLICIES:
        (make_pdf if pol["file"].endswith(".pdf") else make_docx)(pol)
        print("created", pol["file"])
