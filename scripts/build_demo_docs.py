"""Write the demo document set for Neem Street Clinic, a business invented for this project.

Produces the mix of formats a real client sends: two PDFs, a Word file, a saved
web page, a Markdown file and an Excel sheet of questions and answers. Run: python scripts/build_demo_docs.py
"""

from html import escape
from pathlib import Path

from docx import Document
from openpyxl import Workbook
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

OUT = Path(__file__).resolve().parent.parent / "documents"

# title, updated, [(heading, [paragraphs])]
FEES = (
    "Fees and payments",
    "2 November 2026",
    [
        ("General physician consultation", [
            "A first consultation with a general physician costs Rs 600. A follow-up visit within 7 days for the same problem is free. After 7 days, a follow-up visit costs Rs 400.",
        ]),
        ("Paediatric consultation", [
            "A consultation with the paediatrician costs Rs 700. Vaccination visits have a separate Rs 150 administration charge, plus the price of the vaccine.",
        ]),
        ("Dental fees", [
            "A dental check-up costs Rs 500 and includes a written treatment plan. Scaling and polishing (teeth cleaning) costs Rs 1,500. A tooth-coloured filling costs Rs 1,200 per tooth.",
            "Root canal treatment starts at Rs 4,500 for a front tooth and Rs 6,500 for a molar. The crown is charged separately. The dentist gives a written estimate before any treatment starts.",
        ]),
        ("Physiotherapy fees", [
            "A physiotherapy assessment costs Rs 800. Each session after that costs Rs 600 and lasts 40 minutes. A package of 10 sessions costs Rs 5,000 and is valid for 3 months.",
        ]),
        ("Video consultation fees", [
            "A video consultation costs Rs 450 and lasts up to 15 minutes. If the doctor asks you to come in on the same day, the Rs 450 is deducted from the clinic consultation fee.",
        ]),
        ("Ways to pay", [
            "We accept cash, UPI, debit cards and credit cards. We do not accept cheques. Payment is due at the front desk after your visit. Video consultations are paid for in advance through the booking link.",
        ]),
        ("Paying in instalments", [
            "Dental treatment above Rs 10,000 can be paid in 3 equal monthly instalments with no interest. Instalments are not available for other services.",
        ]),
        ("Receipts and duplicate bills", [
            "Every payment gets a printed receipt, and we can email a copy on request. A duplicate bill costs Rs 50 and takes one working day.",
        ]),
        ("Discounts", [
            "Patients aged 65 and over get 15% off consultation fees on showing an ID with date of birth. The discount does not apply to medicines, lab tests or dental treatment.",
        ]),
    ],
)

POLICIES = (
    "Patient policies",
    "18 October 2026",
    [
        ("Cancelling or moving an appointment", [
            "You can cancel or move an appointment free of charge up to 4 hours before the start time. Later cancellations and missed appointments are charged Rs 200, added to your next bill.",
        ]),
        ("Arriving late", [
            "If you arrive more than 15 minutes late, we will try to see you after the next patient, but we may have to rebook you for another time.",
        ]),
        ("Refunds", [
            "If you paid in advance and cancel in time, the full amount is refunded to the original payment method within 5 to 7 working days. Unused sessions in a physiotherapy package are refunded at the package rate if you ask before the package expires.",
        ]),
        ("Medical records", [
            "You can ask for a copy of your medical records by filling in the request form at the front desk with a photo ID. Records are ready in 3 working days. The first copy each year is free, and further copies cost Rs 100.",
            "We keep adult records for 7 years after the last visit. We share records with a family member only if you have given written consent.",
        ]),
        ("Children and consent", [
            "Patients under 18 must come with a parent or legal guardian. If another adult brings the child, please send a signed consent letter and a copy of the parent's ID.",
        ]),
        ("Repeat prescriptions", [
            "A repeat prescription can be requested by phone if a doctor here has seen you in the last 3 months. It is ready for collection within 1 working day. We do not issue repeat prescriptions for sleeping tablets or strong painkillers without a visit.",
        ]),
        ("Medical certificates", [
            "A fitness or sick leave certificate costs Rs 200 and is issued only after the doctor has examined you on the same day. We do not issue back-dated certificates.",
        ]),
        ("Behaviour and recording", [
            "Please do not photograph or record inside the clinic. We ask anyone who is abusive to staff or other patients to leave.",
        ]),
        ("Complaints", [
            "Please speak to the clinic manager first. You can also write to care@neemstreet.example. We reply to written complaints within 5 working days.",
        ]),
    ],
)

BOOKING = (
    "Booking and visiting guide",
    "9 November 2026",
    [
        ("How to book an appointment", [
            "You can book in three ways: call the front desk on 020 5550 0142, use the booking link on our website, or walk in. We confirm every booking by SMS.",
        ]),
        ("Walk-in patients", [
            "Walk-ins are welcome for the general physician between 9 am and 12 noon, Monday to Saturday. The usual wait is 30 to 45 minutes. Dental, paediatric and physiotherapy visits need an appointment.",
        ]),
        ("How far ahead you can book", [
            "Appointments open 30 days in advance. Same-day slots are released at 8.30 am every morning.",
        ]),
        ("What to bring", [
            "For your first visit, bring a photo ID, any earlier prescriptions and reports, and a list of medicines you take. Please arrive 10 minutes early to fill in the registration form.",
        ]),
        ("Booking a video consultation", [
            "Video consultations are available with the general physician and the paediatrician from 5 pm to 7 pm, Monday to Friday. Book through the website and we will send a link by SMS. Video consultations are not available for dental or physiotherapy visits.",
        ]),
        ("Booking for a family member", [
            "One phone number can hold up to 5 family members. Give the patient's full name and date of birth when you book.",
        ]),
        ("Lab tests and sample collection", [
            "Blood and urine samples are collected from 7.30 am to 11 am, Monday to Saturday. Most reports are ready the same day by 6 pm. Thyroid and vitamin tests take 2 working days.",
            "Home sample collection is available within 5 km of the clinic for a charge of Rs 150. Book it one day in advance.",
        ]),
        ("Fasting before a test", [
            "For a fasting blood sugar or lipid profile test, do not eat for 10 to 12 hours before the sample. You can drink plain water.",
        ]),
        ("Vaccinations", [
            "Childhood vaccines are given on Tuesdays and Thursdays from 10 am to 1 pm by appointment. Bring the child's vaccination card. Flu vaccines for adults are available from September to December.",
        ]),
    ],
)

ABOUT = (
    "About the clinic",
    "25 November 2026",
    [
        ("Opening hours", [
            "The clinic is open Monday to Saturday from 8.30 am to 8 pm. We are closed on Sundays and on national public holidays.",
        ]),
        ("Where we are", [
            "Neem Street Clinic, 14 Neem Street, Kothrud, Pune 411038. We are opposite the Kothrud post office, a 6 minute walk from Vanaz metro station.",
        ]),
        ("Parking", [
            "There is free parking for two-wheelers in front of the clinic and 8 car spaces in the basement. Car parking is free for the first 2 hours and costs Rs 30 per hour after that.",
        ]),
        ("Services we offer", [
            "We offer general physician consultations, paediatrics, dental care, physiotherapy, lab sample collection and vaccinations. We do not have an emergency department, overnight beds, X-ray or a maternity service.",
        ]),
        ("Our doctors", [
            "Dr Asha Kulkarni is the general physician and sees patients Monday to Saturday. Dr Imran Shaikh is the paediatrician and is here on Tuesdays, Thursdays and Saturdays. Dr Leela Nair is the dentist and is here Monday to Friday. Rohan Deshpande is the physiotherapist and is here Monday to Saturday.",
        ]),
        ("Languages", [
            "Our doctors and front desk staff speak English, Hindi and Marathi. Dr Nair also speaks Malayalam.",
        ]),
        ("Accessibility", [
            "The entrance has a ramp, and there is a lift to the first floor dental and physiotherapy rooms. A wheelchair is kept at the front desk. There is an accessible toilet on the ground floor.",
        ]),
        ("Pharmacy", [
            "The pharmacy on the ground floor is open from 9 am to 9 pm, Monday to Saturday. It delivers medicines within 3 km at no charge for orders above Rs 500. Unopened medicines can be returned within 7 days with the bill, except for refrigerated items.",
        ]),
        ("In an emergency", [
            "We are not an emergency centre. If someone is seriously ill or injured, call 108 for an ambulance or go to the nearest hospital emergency department.",
        ]),
        ("Contact", [
            "Front desk phone: 020 5550 0142, Monday to Saturday, 8.30 am to 8 pm. Email: care@neemstreet.example. We answer emails within 1 working day.",
        ]),
    ],
)

INSURANCE = (
    "Insurance and corporate plans",
    "30 September 2026",
    [
        ("Cashless insurance", [
            "We do not offer cashless treatment. You pay the clinic first and then claim the money back from your insurer, if your policy covers outpatient visits.",
        ]),
        ("Papers for an insurance claim", [
            "We give you an itemised bill, the prescription and any test reports for your claim. Tell the front desk on the day of your visit and the papers are free. We stamp and sign insurer claim forms within 2 working days.",
        ]),
        ("Corporate health checks", [
            "Companies can book annual health checks for 10 or more employees. The basic check costs Rs 1,200 per person and includes a physician consultation, blood sugar, a complete blood count and a blood pressure check. Corporate bookings need 2 weeks' notice.",
        ]),
        ("Corporate billing", [
            "Companies with a signed agreement are billed monthly and have 30 days to pay. To set up an agreement, email care@neemstreet.example.",
        ]),
        ("Government health schemes", [
            "We are not registered with any government health scheme, so scheme cards cannot be used here.",
        ]),
    ],
)


FRONT_DESK = [
    ("Can I leave a bag at the front desk?", "Yes, the front desk can look after a small bag during your visit. Please collect it before 8 pm."),
    ("I left something at the clinic. What should I do?", "Call the front desk and describe the item. We keep lost property for 30 days."),
    ("How do I change the phone number on my file?", "Tell the front desk in person and show a photo ID. We cannot change a phone number over a call."),
    ("Is there drinking water in the waiting area?", "Yes, there is a free water dispenser next to the front desk."),
    ("Can a friend wait with me?", "Yes, one person can wait with you. During flu season we may ask visitors to wear a mask."),
]


def write_sheet(rows, name):
    book = Workbook()
    sheet = book.active
    sheet.append(["Question", "Answer"])
    for row in rows:
        sheet.append(row)
    sheet.column_dimensions["A"].width = 48
    sheet.column_dimensions["B"].width = 90
    book.save(OUT / name)


def write_pdf(doc, name):
    title, updated, sections = doc
    base = getSampleStyleSheet()
    h1 = ParagraphStyle("t", parent=base["Title"], alignment=0, fontSize=20, spaceAfter=4)
    h2 = ParagraphStyle("h", parent=base["Heading2"], fontSize=13, spaceBefore=12, spaceAfter=3)
    body = ParagraphStyle("b", parent=base["BodyText"], fontSize=10.5, leading=15)
    flow = [Paragraph(title, h1), Paragraph(f"Last updated: {updated}", body), Spacer(1, 4)]
    for heading, paragraphs in sections:
        flow.append(Paragraph(heading, h2))
        flow += [Paragraph(p, body) for p in paragraphs]
    SimpleDocTemplate(
        str(OUT / name), pagesize=A4, title=title, author="Neem Street Clinic (fictional)",
        leftMargin=24 * mm, rightMargin=24 * mm, topMargin=20 * mm, bottomMargin=20 * mm,
        invariant=1,
    ).build(flow)


def write_docx(doc, name):
    title, updated, sections = doc
    d = Document()
    d.add_heading(title, level=0)
    d.add_paragraph(f"Last updated: {updated}")
    for heading, paragraphs in sections:
        d.add_heading(heading, level=1)
        for p in paragraphs:
            d.add_paragraph(p)
    d.save(OUT / name)


def write_html(doc, name):
    title, updated, sections = doc
    parts = [f"<h1>{escape(title)}</h1>", f"<p>Last updated: {updated}</p>"]
    for heading, paragraphs in sections:
        parts.append(f"<h2>{escape(heading)}</h2>")
        parts += [f"<p>{escape(p)}</p>" for p in paragraphs]
    page = (
        '<!doctype html>\n<html lang="en">\n<head><meta charset="utf-8">'
        f"<title>{escape(title)}</title></head>\n<body>\n"
        "<nav><a href='#'>Home</a> <a href='#'>Book</a></nav>\n<main>\n"
        + "\n".join(parts) + "\n</main>\n</body>\n</html>\n"
    )
    (OUT / name).write_text(page, encoding="utf-8")


def write_md(doc, name):
    title, updated, sections = doc
    lines = [f"# {title}", "", f"Last updated: {updated}", ""]
    for heading, paragraphs in sections:
        lines += [f"## {heading}", ""]
        for p in paragraphs:
            lines += [p, ""]
    (OUT / name).write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    write_pdf(FEES, "fees-and-payments.pdf")
    write_pdf(POLICIES, "patient-policies.pdf")
    write_docx(BOOKING, "booking-and-visiting.docx")
    write_html(ABOUT, "about-the-clinic.html")
    write_md(INSURANCE, "insurance-and-corporate.md")
    write_sheet(FRONT_DESK, "front-desk-questions.xlsx")
    print("Wrote 6 documents to", OUT)
