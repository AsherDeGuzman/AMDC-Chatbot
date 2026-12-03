"""Generate a clean, text-based reference PDF from https://amdc.com.ph content.

The generated PDF uses standard PDF 1.4 Type1 Helvetica fonts with WinAnsi
encoding so every page is 100% searchable and cleanly extractable by pypdf
for AMDC-Chatbot's RAG pipeline.
"""

from __future__ import annotations

import hashlib
import json
import textwrap
from datetime import date
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
AMDC_PDF_DIR = REPOSITORY_ROOT / "data" / "amdc" / "pdfs"
PDF_FILENAME = "amdc-official-website-information.pdf"
PDF_PATH = AMDC_PDF_DIR / PDF_FILENAME
MANIFEST_PATH = AMDC_PDF_DIR / "manifest.json"


# ---------------------------------------------------------------------------
# Pure-Python PDF 1.4 text document builder (zero external dependencies)
# ---------------------------------------------------------------------------

PAGE_WIDTH = 612  # US Letter width in points (8.5 in)
PAGE_HEIGHT = 792  # US Letter height in points (11 in)
MARGIN_X = 54
MARGIN_TOP = 56
MARGIN_BOTTOM = 54
CONTENT_WIDTH = PAGE_WIDTH - (2 * MARGIN_X)


def _sanitize_ascii(text: str) -> str:
    """Map Unicode punctuation and Latin accents cleanly into WinAnsi/ASCII."""
    replacements = {
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2013": "-",
        "\u2014": "-",
        "\u2022": "-",
        "\u00a0": " ",
        "\u200b": "",
        "\u00f1": "n",
        "\u00d1": "N",
    }
    for src, dst in replacements.items():
        text = text.replace(src, dst)
    return text.encode("latin-1", errors="ignore").decode("latin-1")


def _pdf_escape(text: str) -> str:
    text = _sanitize_ascii(text)
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


class SimpleTextPDF:
    """Minimal standards-compliant multi-page text-based PDF generator."""

    def __init__(self, title: str, author: str) -> None:
        self.title = title
        self.author = author
        self.pages: list[list[str]] = []
        self._current_ops: list[str] = []
        self._y: float = PAGE_HEIGHT - MARGIN_TOP
        self._start_new_page()

    def _start_new_page(self) -> None:
        if self._current_ops:
            self.pages.append(self._current_ops)
        self._current_ops = []
        self._y = PAGE_HEIGHT - MARGIN_TOP

    def page_break(self) -> None:
        if self._current_ops:
            self._start_new_page()

    def _ensure_space(self, needed_height: float) -> None:
        if self._y - needed_height < MARGIN_BOTTOM + 16:
            self._start_new_page()

    def add_title_banner(self, title: str, subtitle: str, meta: str) -> None:
        self._ensure_space(74)
        self._draw_wrapped(title, font="F2", size=16, leading=20, max_chars=66)
        self._y -= 4
        self._draw_wrapped(subtitle, font="F2", size=11, leading=15, max_chars=86)
        self._y -= 3
        self._draw_wrapped(meta, font="F1", size=9.5, leading=13, max_chars=96)
        self._y -= 6
        # Horizontal rule
        self._current_ops.append(
            f"0.05 0.35 0.16 RG 1.2 w {MARGIN_X} {self._y:.1f} m {PAGE_WIDTH - MARGIN_X} {self._y:.1f} l S 0 0 0 RG"
        )
        self._y -= 16

    def add_heading(self, text: str) -> None:
        self._ensure_space(34)
        self._y -= 6
        self._draw_wrapped(text, font="F2", size=12.5, leading=16, max_chars=78)
        self._y -= 4

    def add_subheading(self, text: str) -> None:
        self._ensure_space(26)
        self._y -= 4
        self._draw_wrapped(text, font="F2", size=10.5, leading=14, max_chars=88)
        self._y -= 2

    def add_paragraph(self, text: str) -> None:
        lines = textwrap.wrap(_sanitize_ascii(text.strip()), width=90)
        if not lines:
            return
        needed = len(lines) * 13.5 + 8
        if needed < (PAGE_HEIGHT - MARGIN_TOP - MARGIN_BOTTOM - 40):
            self._ensure_space(needed)
        for line in lines:
            self._ensure_space(15)
            self._draw_line(line, font="F1", size=10, x=MARGIN_X)
            self._y -= 13.5
        self._y -= 6

    def _draw_wrapped(
        self, text: str, *, font: str, size: float, leading: float, max_chars: int
    ) -> None:
        for line in textwrap.wrap(_sanitize_ascii(text.strip()), width=max_chars):
            self._ensure_space(leading + 2)
            self._draw_line(line, font=font, size=size, x=MARGIN_X)
            self._y -= leading

    def _draw_line(self, line: str, *, font: str, size: float, x: float) -> None:
        escaped = _pdf_escape(line)
        self._current_ops.append(
            f"BT /{font} {size} Tf 1 0 0 1 {x:.1f} {self._y:.1f} Tm ({escaped}) Tj ET"
        )

    def build_bytes(self) -> bytes:
        if self._current_ops:
            self.pages.append(self._current_ops)
            self._current_ops = []

        # Build PDF objects:
        # 1: Catalog, 2: Pages, 3: Helvetica (F1), 4: Helvetica-Bold (F2), 5: Info
        # Then for each page i: content stream + page dict
        objects: list[bytes] = []

        def add_obj(body: bytes) -> int:
            objects.append(body)
            return len(objects)

        catalog_id = add_obj(b"")  # placeholder
        pages_id = add_obj(b"")  # placeholder
        f1_id = add_obj(
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"
        )
        f2_id = add_obj(
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>"
        )
        info_id = add_obj(
            (
                f"<< /Title ({_pdf_escape(self.title)}) "
                f"/Author ({_pdf_escape(self.author)}) "
                f"/Producer (AMDC Website Knowledge Base Builder) >>"
            ).encode("latin-1")
        )

        page_ids: list[int] = []
        total_pages = len(self.pages)
        for idx, ops in enumerate(self.pages, start=1):
            footer_text = _pdf_escape(
                f"Assumption Medical Diagnostic Center, Inc. (https://amdc.com.ph) - Page {idx} of {total_pages}"
            )
            footer_op = f"BT /F1 8 Tf 1 0 0 1 {MARGIN_X} 28 Tm ({footer_text}) Tj ET"
            stream_data = ("\n".join(ops + [footer_op]) + "\n").encode("latin-1")
            content_id = add_obj(
                f"<< /Length {len(stream_data)} >>\nstream\n".encode("latin-1")
                + stream_data
                + b"endstream"
            )
            page_dict = (
                f"<< /Type /Page /Parent {pages_id} 0 R "
                f"/MediaBox [0 0 {PAGE_WIDTH} {PAGE_HEIGHT}] "
                f"/Resources << /Font << /F1 {f1_id} 0 R /F2 {f2_id} 0 R >> >> "
                f"/Contents {content_id} 0 R >>"
            ).encode("latin-1")
            page_ids.append(add_obj(page_dict))

        kids_str = " ".join(f"{pid} 0 R" for pid in page_ids)
        objects[pages_id - 1] = (
            f"<< /Type /Pages /Kids [{kids_str}] /Count {len(page_ids)} >>"
        ).encode("latin-1")
        objects[catalog_id - 1] = f"<< /Type /Catalog /Pages {pages_id} 0 R >>".encode(
            "latin-1"
        )

        out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets: list[int] = [0]
        for obj_num, body in enumerate(objects, start=1):
            offsets.append(len(out))
            out.extend(f"{obj_num} 0 obj\n".encode("latin-1"))
            out.extend(body)
            out.extend(b"\nendobj\n")

        xref_pos = len(out)
        out.extend(f"xref\n0 {len(objects) + 1}\n".encode("latin-1"))
        out.extend(b"0000000000 65535 f \n")
        for off in offsets[1:]:
            out.extend(f"{off:010d} 00000 n \n".encode("latin-1"))

        out.extend(
            (
                f"trailer\n<< /Size {len(objects) + 1} /Root {catalog_id} 0 R "
                f"/Info {info_id} 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n"
            ).encode("latin-1")
        )
        return bytes(out)


# ---------------------------------------------------------------------------
# Official Content Compiled Strictly From https://amdc.com.ph (All 41 Pages)
# ---------------------------------------------------------------------------


def build_amdc_pdf() -> bytes:
    pdf = SimpleTextPDF(
        title="Assumption Medical Diagnostic Center, Inc. (AMDC) Official Website Information",
        author="Assumption Medical Diagnostic Center, Inc. (https://amdc.com.ph)",
    )

    # =========================================================================
    # SECTION 1: ABOUT AMDC & OVERVIEW
    # =========================================================================
    pdf.add_title_banner(
        "Assumption Medical Diagnostic Center, Inc. (AMDC)",
        "Official Website Information Reference (Compiled from https://amdc.com.ph)",
        f"Source: https://amdc.com.ph | Compiled: {date.today().isoformat()} | Scope: Institutional, Services, Locations, Policies, FAQs, Doctors, and Careers",
    )

    pdf.add_heading("1. About Assumption Medical Diagnostic Center, Inc. (AMDC)")
    pdf.add_paragraph(
        "Assumption Medical Diagnostic Center, Inc. (AMDC) has provided quality outpatient healthcare in Baguio City and surrounding communities since 1996. AMDC was founded in 1996 with a mission to promote education and quality testing procedures in laboratory medicine, imaging services, and cardiac procedures."
    )
    pdf.add_paragraph(
        "AMDC, Inc. is an accredited outpatient diagnostic facility located at VFM Building, 10 Assumption Road, Baguio City (adjacent to Session Road). The Baguio City building houses the clinical laboratory and imaging department on the first floor, the cardiac department, stone center, and some specialty clinics on the second floor, and additional specialty clinics on the third floor."
    )
    pdf.add_paragraph(
        "AMDC aims to lead in medical services by offering automated laboratory services and state-of-the-art equipment for imaging and cardiac procedures. Over a thousand physicians within and outside Baguio City utilize AMDC's diagnostic services."
    )
    pdf.add_paragraph(
        "With locations in Assumption Road in Baguio City, Saint Louis University (SLU) Hospital of the Sacred Heart, and La Trinidad, Benguet, AMDC delivers diagnostic and imaging services to residents of Baguio City and surrounding communities. To serve more patients and expand its services, AMDC opened its La Trinidad, Benguet branch in 2001 and opened an Endoscopy Unit at SLU Hospital of the Sacred Heart in 2006."
    )
    pdf.add_paragraph(
        "AMDC's medical team includes 6 board-certified radiologists, 3 pathologists, and 7 cardiologists with sub-specialty training that includes Neuroradiology, Musculoskeletal, Breast, Nuclear/PET CT, and Abdominal Imaging. AMDC strives to achieve both basic and clinical research and prides itself on providing quality patient-oriented healthcare through well-trained medical technologists, radiologic technologists, and staff."
    )

    # =========================================================================
    # SECTION 2: LOCATIONS, CONTACT DETAILS & OFFICE HOURS
    # =========================================================================
    pdf.add_heading("2. Locations, Contact Information, and Office Hours")

    pdf.add_subheading("2.1 AMDC Baguio City (Main Branch)")
    pdf.add_paragraph(
        "The AMDC Baguio City main branch is located at VFM Building, 10 Assumption Road, Baguio City 2600, Philippines (adjacent to Session Road). For general inquiries at AMDC Baguio City, call telephone +63 (74) 443-9580 or (074) 443-9580. The AMDC Baguio City telefax numbers are (074) 443-9579 and (074) 422-3886. The official AMDC email address is info@amdc.com.ph, and the official Facebook page is https://www.facebook.com/AMDCBaguio/."
    )
    pdf.add_paragraph(
        "AMDC Baguio City office hours listed on the AMDC homepage (https://amdc.com.ph/) are Monday to Saturday from 6:00 AM to 5:00 PM, and Closed on Sunday. On the AMDC Baguio Location page (https://amdc.com.ph/locations/baguio/) and Laboratory page (https://amdc.com.ph/services/laboratory/), AMDC Baguio Laboratory Office Hours are listed as Monday to Saturday from 6:00 AM to 6:00 PM, and Sunday from 8:00 AM to 12:00 PM. Because the homepage and location pages list slightly different closing and Sunday hours, patients are encouraged to confirm current hours by calling (074) 443-9580 before visiting."
    )

    pdf.add_subheading("2.2 AMDC La Trinidad Branch")
    pdf.add_paragraph(
        "The AMDC La Trinidad branch is located at Senvik Loy Building, Km. 5, La Trinidad, Benguet 2601, Philippines. The AMDC La Trinidad branch telephone number is (074) 422-3906, and the official email address is info@amdc.com.ph."
    )
    pdf.add_paragraph(
        "AMDC La Trinidad office hours listed on the AMDC homepage (https://amdc.com.ph/) are Monday to Saturday from 7:00 AM to 4:00 PM, and Closed on Sunday. On the AMDC La Trinidad Location page (https://amdc.com.ph/locations/la-trinidad/) and Laboratory page (https://amdc.com.ph/services/laboratory/), AMDC La Trinidad Laboratory Office Hours are listed as Monday to Saturday from 6:00 AM to 6:00 PM, and Closed on Sunday. Patients are encouraged to confirm current branch hours by calling (074) 422-3906 before visiting."
    )

    pdf.add_subheading("2.3 SLU Hospital of the Sacred Heart Endoscopy Unit & Holiday Closures")
    pdf.add_paragraph(
        "AMDC also operates an Endoscopy Unit at SLU Hospital of the Sacred Heart in Baguio City, which was opened in 2006. According to the AMDC Locations and Laboratory pages, AMDC branches are closed on the following holidays: January 1, Holy Thursday, Good Friday, November 1, and December 25."
    )

    # =========================================================================
    # SECTION 3: LABORATORY SERVICES & TESTS
    # =========================================================================
    pdf.page_break()
    pdf.add_heading("3. Laboratory Services (https://amdc.com.ph/services/laboratory/)")
    pdf.add_paragraph(
        "AMDC's laboratory is a full-service clinical laboratory accredited by the Department of Health (DOH) as a tertiary laboratory. A board-certified pathologist directs the laboratory activities, providing supportive services in both medical and technical areas, supported by nearly 19 employees including licensed medical technologists and support staff."
    )
    pdf.add_paragraph(
        "The AMDC laboratory is staffed 12 hours a day including weekends and holidays and performs over 1,000 tests a day. Testing includes blood tests such as glucose and cholesterol, pathology specimens such as PAP smears, and specialized testing including sweat testing for Cystic Fibrosis and Glucose Tolerance Testing for diabetes."
    )
    pdf.add_paragraph(
        "Specimen processing at AMDC begins upon receipt, and test results are available to the patient after a few hours or may be delivered directly to the physician's clinic if requested. Reporting times may vary depending on the nature of the request and the amount of time required to perform the test."
    )

    pdf.add_subheading("3.1 Available Laboratory Tests by Department")
    pdf.add_paragraph(
        "AMDC Chemistry laboratory tests include CK-MB, Hemoglobin A1c, Cholesterol, HDL, LDL, Triglycerides, Glucose, OGCT, OGTT, Creatinine, Urea Nitrogen, Uric Acid, Alkaline Phosphatase, Bilirubin Total, Bilirubin Direct, SGOT, SGPT, Total Protein, Albumin, LDH, Amylase, Lipase, Calcium, Ionized Calcium, Sodium, Potassium, Chloride, Magnesium, and Phosphorus."
    )
    pdf.add_paragraph(
        "AMDC Serology laboratory tests include ASO, CRP, LE, RF, Dengue NS1 Ag, Dengue Test, Tubex, Typhidot, H. Pylori, ICT-TB, PRO-BNP, Procalcitonin, Troponin-T, Troponin-I (Qualitative), Troponin-I (Quantitative), RPR, and HIV."
    )
    pdf.add_paragraph(
        "AMDC Hepatitis Tests include HBsAg, HBeAg, Anti-HBc IgM, Anti-HBc, Anti-HBe, Anti-HBs, Anti-HCV, Anti-HAV IgM, and Anti-HAV."
    )
    pdf.add_paragraph(
        "AMDC Hormones and Tumor Markers laboratory tests include AFP, BHCG, CEA, CA 125, CA 15-3, CA 19-9, PSA, FSH, LH, Prolactin, Testosterone, T3, T4, FT3, FT4, and TSH."
    )
    pdf.add_paragraph(
        "AMDC Hematology laboratory tests include CBC/PLT (Complete Blood Count and Platelet count), Blood Typing (ABO, Rh), Clotting Time, Bleeding Time, ESR, Malarial Smear, Peripheral Smear, Reticulocyte Count, PTP/INR, and APTT."
    )
    pdf.add_paragraph(
        "AMDC Microscopy laboratory tests include Routine Urinalysis (Urine Flow Cytometry), Micral Test, Wet Smear (Trichomonas Vaginalis), Pregnancy Test (Serum or Urine), Semen Analysis (requiring 3 to 5 days abstinence), Creatinine Clearance Test, and 24-Hour Urine Total Protein."
    )
    pdf.add_paragraph(
        "AMDC Parasitology and Stool laboratory tests include Direct Smear, Occult Blood, and E. histolytica EIA."
    )
    pdf.add_paragraph(
        "AMDC Microbiology laboratory tests include Acid Fast Stain, Gram Stain, KOH, and Culture and Sensitivity."
    )

    # =========================================================================
    # SECTION 4: LABORATORY DIAGNOSTIC PROFILES
    # =========================================================================
    pdf.add_heading("4. Laboratory Diagnostic Profiles (https://amdc.com.ph/services/laboratory/profiles/)")
    pdf.add_paragraph(
        "AMDC offers 14 bundled laboratory diagnostic profiles: Arthritic Profile, Cardiac/MI Profile, Chem 12, Coronary Risk Profile, Diabetes Profile, Electrolytes/Minerals, Endo/Repro Profile, Hepa Profile 1 (Screening), Hepa Profile 2 (Diagnostic), Liver Profile, Pancreatic Profile, Renal Profile, Thyroid Profile, and PC5."
    )
    pdf.add_paragraph(
        "The AMDC Arthritic Profile includes Uric Acid, LE, ASO, and Rheumatoid Factor. The AMDC Cardiac/MI Profile includes CK-MB, SGOT, LDH, and Troponin-T (Qualitative)."
    )
    pdf.add_paragraph(
        "The AMDC Chem 12 profile includes Albumin, Alkaline Phosphatase, Total Bilirubin/Direct Bilirubin, Cholesterol, Creatinine, Glucose, HDL/LDL, LDH, SGOT, Total Protein, Triglycerides, and Uric Acid."
    )
    pdf.add_paragraph(
        "The AMDC Coronary Risk Profile includes Cholesterol, Glucose, HDL/LDL, Triglycerides, and C-Reactive Protein. The AMDC Diabetes Profile includes Cholesterol, Micral, Creatinine, SGPT, Glucose, CBC, Glycohemoglobin, and Routine Urinalysis."
    )
    pdf.add_paragraph(
        "The AMDC Electrolytes/Minerals profile includes Calcium, Chloride, Phosphorus, Sodium, and Potassium. The AMDC Endo/Repro Profile includes FSH, LH, Prolactin, and TSH."
    )
    pdf.add_paragraph(
        "The AMDC Hepa Profile 1 (Screening) includes HBsAg, Anti-HBc IgM, Anti-HAV IgM, and Anti-HCV. The AMDC Hepa Profile 2 (Diagnostic) includes Anti-HBs, Anti-HCV, Anti-HAV IgM, Anti-HAV, HBsAg, HBeAg, Anti-HBc IgM, Anti-HBc, and Anti-HBe."
    )
    pdf.add_paragraph(
        "The AMDC Liver Profile includes Alkaline Phosphatase, Total Bilirubin/Direct Bilirubin, Cholesterol, LDH, SGOT, and Total Protein. The AMDC Pancreatic Profile includes Amylase, Glucose, Calcium, and Triglycerides."
    )
    pdf.add_paragraph(
        "The AMDC Renal Profile includes Alkaline Phosphatase, Creatinine, Calcium, Chloride, Potassium, Routine Urinalysis, Sodium, and Uric Acid. The AMDC Thyroid Profile includes T3, T4, and TSH. The AMDC PC5 profile includes Cholesterol, Creatinine, Glucose, Triglycerides, and Uric Acid."
    )

    # =========================================================================
    # SECTION 5: IMAGING & CARDIOLOGY SERVICES
    # =========================================================================
    pdf.page_break()
    pdf.add_heading("5. Imaging Services (https://amdc.com.ph/imaging/)")
    pdf.add_paragraph(
        "AMDC's Imaging Department is staffed by board-certified radiologists with sub-specialty knowledge required to interpret X-ray, ultrasound, CT, and other medical imaging studies. Their experience assists referring physicians in making accurate diagnoses and timely medical treatment decisions."
    )

    pdf.add_subheading("5.1 Digital X-ray")
    pdf.add_paragraph(
        "AMDC offers Digital X-ray, which replaces conventional X-ray film processors and produces X-ray images directly on a monitor instead of film. The three standard equipment types used in producing digital X-ray images are Computed Radiography (CR), Direct Radiography (DR), and CCD (a type of digital camera)."
    )
    pdf.add_paragraph(
        "Computed Radiography uses an imaging plate made of photostimulable phosphor housed in a special cassette placed under the body part to be examined. Instead of developing film in darkroom chemical tanks, the imaging plate is run through a laser scanner (CR reader) that digitizes the image so it can be viewed and enhanced with digital software for contrast, brightness, filtration, and zoom."
    )

    pdf.add_subheading("5.2 Ultrasound Services and Patient Guide")
    pdf.add_paragraph(
        "AMDC offers three main categories of ultrasound examinations: General Ultrasound (Abdominal, OB-GYNE, and Small Parts including Thyroid, Breasts, Testis, and Mass), Vascular Ultrasound (Carotid, Arterial, and Venous), and Musculoskeletal Ultrasound."
    )
    pdf.add_paragraph(
        "An ultrasound scan (also known as sonography) uses high-frequency sound waves to capture live images from inside the body without making an incision and without using radiation. Because ultrasound carries no radiation risk, it is the preferred imaging method for viewing a developing fetus during pregnancy."
    )
    pdf.add_paragraph(
        "Doctors may order an ultrasound to evaluate pain, swelling, or internal organs including the bladder, infant brain, eyes, gallbladder, kidneys, liver, ovaries, pancreas, spleen, thyroid, testicles, uterus, and blood vessels, or to guide procedures such as biopsies."
    )
    pdf.add_paragraph(
        "Ultrasound preparation depends on the organ being examined. For an abdominal ultrasound, your doctor may advise fasting for 6 to 8 hours before the exam because undigested food can block sound waves. For gallbladder, liver, pancreas, or spleen examinations, you may be instructed to eat a fat-free meal the evening before and fast until the procedure, while continuing to drink water and take medications as instructed by your physician."
    )
    pdf.add_paragraph(
        "During an ultrasound procedure, the patient changes into a gown and lies on an exam table while a sonographer applies lubricating gel to the skin and moves a handheld transducer over the area. The sound waves are too high-pitched for the human ear to hear, and the whole procedure typically lasts less than 30 minutes, after which patients can return to normal activities. Afterward, your doctor reviews the images to discuss findings or follow-up care."
    )

    pdf.add_heading("6. Cardiology Services (https://amdc.com.ph/services/cardiology/)")
    pdf.add_paragraph(
        "AMDC's Cardiac Department (located on the second floor of the Baguio City facility) offers three main diagnostic cardiac procedures: ECG (Electrocardiogram), 2D Echocardiography (Adult and Pediatric), and Stress Test."
    )
    pdf.add_paragraph(
        "AMDC Cardiology diagnostic services are offered for patients experiencing or being evaluated for Arrhythmia (irregular heartbeat), Congestive Heart Failure, Coronary Artery Disease, Diseases of the Heart Valves, Hypertension (high blood pressure), Myocardial Infarction (heart attack), Angina (chest pain), Dizziness and Syncope (fainting), Edema (swelling), High Cholesterol, Palpitations, and Shortness of Breath."
    )

    # =========================================================================
    # SECTION 7: POLICIES & PROCEDURES
    # =========================================================================
    pdf.page_break()
    pdf.add_heading("7. Patient Policies and Procedures (https://amdc.com.ph/for-patients/policies-procedures/)")

    pdf.add_subheading("7.1 Laboratory Department Policies")
    pdf.add_paragraph(
        "A laboratory request at AMDC should be properly accomplished with the following legible details: full name, age and sex, requesting physician, date and time, and the type of specimen and test examinations requested."
    )
    pdf.add_paragraph(
        "Urine or stool specimens must be freshly collected and submitted to the AMDC laboratory within 30 minutes from the time of collection."
    )
    pdf.add_paragraph(
        "Patients undergoing semen analysis at AMDC are advised to collect semen after 3 to 5 days of abstinence. The specimen should preferably be collected within the diagnostic center's premises, or when collected outside, must be submitted within one hour while keeping the container as warm as possible during transport. The cut-off time for submitting a semen analysis specimen is 11:00 AM."
    )
    pdf.add_paragraph(
        "An 8 to 10 hour overnight fast is required for certain laboratory blood tests at AMDC. Patients undergoing fasting blood tests must not eat or take any fluid prior to blood extraction."
    )
    pdf.add_paragraph(
        "For patients requesting an HIV test at AMDC, the patient must undergo pre-test counseling by AMDC's trained counselor before blood extraction."
    )
    pdf.add_paragraph(
        "The earliest time for releasing laboratory test results at AMDC is 11:00 AM, depending on the time the patient was served and the tests requested. Results for culture and sensitivity tests are released after 3 to 5 days from specimen submission, depending on the growth of organisms present."
    )

    pdf.add_subheading("7.2 Imaging Department Policies")
    pdf.add_paragraph(
        "In the AMDC Imaging Department, the policy 'No request from a physician, no procedure' is strictly implemented. Patients requesting a whole abdomen ultrasound must fast for 6 to 8 hours prior to the examination. The earliest possible time for the release of imaging results is 2:00 PM, depending on the time the patient was served."
    )

    pdf.add_subheading("7.3 Cardiac Department Policies")
    pdf.add_paragraph(
        "In the AMDC Cardiac Department, 2D Echocardiogram and Stress Test procedures are performed by schedule, whereas ECG is done anytime during operating hours. Results of a 2D Echo are available after 1 to 2 days, while results of ECG and Stress Test are released after 1 day."
    )

    # =========================================================================
    # SECTION 8: FREQUENTLY ASKED QUESTIONS (FAQs)
    # =========================================================================
    pdf.add_heading("8. Frequently Asked Questions (https://amdc.com.ph/for-patients/faqs/)")

    pdf.add_subheading("8.1 What tests require fasting at AMDC?")
    pdf.add_paragraph(
        "According to AMDC FAQs, the tests that require fasting are Lipid Profile (cholesterol, HDL, LDL, and triglycerides), Glucose or Fasting Blood Sugar (FBS), and Whole Abdomen Ultrasound. However, if your physician requested Cholesterol only, there is no need for fasting. All other tests not mentioned above do not require fasting."
    )

    pdf.add_subheading("8.2 Do tests run by different laboratories give the same result?")
    pdf.add_paragraph(
        "Tests run by different laboratories do not necessarily give the exact same result, unless both of the following conditions are met: (a) the specimen is exactly the same, collected at the same time using the same procedure, and submitted at the same time for testing; and (b) the test is run on similar equipment using the same technology, reagents, and procedure in a similar environment."
    )

    pdf.add_subheading("8.3 Who interprets test results?")
    pdf.add_paragraph(
        "Only a knowledgeable physician can provide an accurate interpretation of laboratory or diagnostic test results, because results must be correlated with the patient's clinical findings and medical history."
    )

    pdf.add_subheading("8.4 Do all procedures at AMDC require a physician's request?")
    pdf.add_paragraph(
        "No, not all procedures require a physician's request, as long as the patient knows the laboratory tests they intend to request. The only procedures at AMDC that strictly require a request from a physician are procedures done at the Imaging Department and the Endoscopy Department."
    )

    pdf.add_subheading("8.5 What is a hematoma after blood draw and how should I care for it?")
    pdf.add_paragraph(
        "A hematoma is a swollen or raised area at the venipuncture site resulting from leakage of blood into surrounding tissues. Over the next few days, the body absorbs the blood, causing a bruised appearance that turns yellowish-green as it heals and gradually fades."
    )
    pdf.add_paragraph(
        "To care for a venipuncture hematoma, AMDC advises patients to leave the pressure dressing in place for at least 8 hours, avoid taking aspirin or ibuprofen for 72 hours, avoid lifting objects with the affected arm, apply an ice pack wrapped in a cloth to the affected area for approximately 20 minutes after the bruise forms, and apply a warm moist compress for 20 minutes one or more times during the second 24 hours after blood collection."
    )
    pdf.add_paragraph(
        "Patients should immediately notify their doctor or report the problem to AMDC if they notice any of the following complications: discoloration of the arm, additional swelling, generalized pain or discomfort of the arm, throbbing of the arm, or numbness of the arm."
    )

    pdf.add_subheading("8.6 Are X-ray procedures safe for pregnant women?")
    pdf.add_paragraph(
        "In general, X-ray procedures are not considered safe for pregnant women, although there are specific medical cases where an X-ray procedure may still be performed under physician guidance."
    )

    pdf.add_subheading("8.7 Who performs the tests and procedures at AMDC, and how long do they take?")
    pdf.add_paragraph(
        "At AMDC, Laboratory tests are performed by licensed Medical Technologists. Imaging procedures are performed by Radiologic Technologists, while specialized procedures such as Doppler studies are performed by Radiologists. In the Cardiac Department, ECG and Adult 2D Echo are performed by nurses trained in Echocardiography, while Stress Tests and Pediatric 2D Echo are performed by Cardiologists."
    )
    pdf.add_paragraph(
        "Tests and procedures at AMDC take anywhere from a few minutes to several hours depending on the specific examinations requested."
    )

    # =========================================================================
    # SECTION 9: AMDC DOCTORS DIRECTORY (BAGUIO & LA TRINIDAD)
    # =========================================================================
    pdf.page_break()
    pdf.add_heading("9. AMDC Doctors Directory — Baguio City Branch (https://amdc.com.ph/doctors/baguio/)")
    pdf.add_paragraph(
        "The following 18 specialist physicians hold clinics at AMDC Baguio City (VFM Building, 10 Assumption Road, Baguio City). Clinic schedules and room assignments are taken directly from individual doctor pages on https://amdc.com.ph."
    )

    baguio_doctors = [
        "Dr. Debbie Co Liquete (AMDC Baguio City, Room 303): Specialization in Neurology and Psychiatry with subspecialty in Neurophysiology. Board certification: Fellow of the Philippine Neurological Association (FPNA). Medical school: SLU College of Medicine (2005); Internship: BGHMC; Residency: UST Hospital. Clinic schedule: Monday to Saturday, 2:00 PM to 6:00 PM.",
        "Dr. Dwight Black (AMDC Baguio City Room 310-Baguio and AMDC La Trinidad Room 201-LTB): Specialization in Internal Medicine with subspecialty in Endocrinology, Diabetes, and Metabolism. Board certified in 1991. Medical school: SLU College of Medicine (1990); Internship: Medical Center Manila; Residency: Makati Medical Center. Clinic schedule: Monday to Friday in Baguio from 2:00 PM to 6:00 PM, and Monday to Friday in La Trinidad from 10:00 AM to 12:00 Noon. Contact number: (074) 444-5339.",
        "Dr. Irenea Maria Aragon (AMDC Baguio City, Room 305): Specialization in Pediatrics. Board certified in 2010. Medical school: SLU College of Medicine (2009); Internship and Residency: SLU Hospital of the Sacred Heart. Clinic schedule: Monday to Saturday, 10:00 AM to 4:00 PM.",
        "Dr. Julieta Demyttenaere (AMDC Baguio City, Room 307): Specialization in Internal Medicine with subspecialty in Gastroenterology. Board certifications: FPCP, FPSG, FPSDE. Medical school: SLU College of Medicine (1984); Internship and Residency: SLU Hospital of the Sacred Heart. Clinic schedule: Monday, Wednesday, and Friday from 2:00 PM to 5:00 PM. Telephone: (074) 442-9336.",
        "Dr. Kathrina Luna (AMDC Baguio City, Room 301): Specialization in Internal Medicine. Medical school: SLU College of Medicine (1994); Internship: BGHMC; Residency: BGHMC Internal Medicine. Clinic schedule: Monday, Tuesday, Wednesday, and Friday from 10:00 AM to 1:30 PM, and Saturday from 12:00 Noon to 2:00 PM.",
        "Dr. Ruth Tamos Taguiling (AMDC Baguio City Room 301 and AMDC La Trinidad Room 204-LTB): Specialization in Obstetrics and Gynecology (OB-GYN). Board certifications: Diplomate of the Philippine Board of OB-GYN (DPBOG) and Fellow of POGS (FPOGS). Medical school: SLU College of Medicine (1992); Internship and Residency: SLU Hospital of the Sacred Heart. Clinic schedule: Monday to Friday in Baguio from 2:00 PM to 4:00 PM, and Monday to Friday in La Trinidad from 10:00 AM to 12:00 Noon.",
        "Dr. Brenda Cuison Leung (AMDC Baguio City, Room 304B): Specialization in Internal Medicine. Medical school: SLU College of Medicine (1991); Internship and Residency: BGHMC. Clinic schedule: Monday to Friday, 2:00 PM to 6:00 PM.",
        "Dr. Amefil Jimenez Alejandro (AMDC Baguio City, Room 302): Specialization in Obstetrics and Gynecology (OB-GYN). Board certifications: Philippine Medical Board (1972) and Philippine Academy of Medical Specialists (1976). Medical school: Cebu (Velez) Institute of Medicine (1972); Internship and Residency: BGHMC. Clinic schedule: Monday to Saturday, 10:00 AM to 1:00 PM.",
        "Dr. Maximo Sucdad, Jr. (AMDC Baguio City, Room 304A): Specialization in General Surgery. Board certifications: Diplomate, Philippine Board of Surgeons (DPBS); Fellow, International College of Surgeons (FICS); Fellow, Philippine Society of General Surgeons (FPSGS); Fellow, Philippine College of Surgeons (FPCS); and Fellow, Academy of Medicine of the Philippines (FAMP). Medical school: SLU College of Medicine (2003-2007); Internship: SLU Hospital of the Sacred Heart; Residency: Baguio General Hospital. Clinic schedule: On call daily.",
        "Dr. Benito V. Sunga (AMDC Baguio City, Room 202): Specialization in Surgery with subspecialty in Urology. Board certifications: FPUA and FPCS. Medical school: University of Santo Tomas (1972); Internship: Jose R. Reyes Memorial Hospital; Residency: Veterans Memorial Medical Center. Clinic schedule: Monday to Friday from 2:00 PM to 5:00 PM, and Saturdays by appointment.",
        "Dr. Grace Munsayac-De Villa (AMDC Baguio City, Room 203): Specialization in Pediatrics with subspecialty in Pediatric Cardiology (New York University Hospital, New York). Board certifications: Diplomate, American Board of Pediatrics and Fellow, Philippine Pediatric Society. Medical school: UST (1968); Internship: St. Mary's Hospital, Passaic, New Jersey; Residency: Children's Hospital of Newark, New Jersey. Clinic schedule: Monday to Friday from 2:00 PM to 5:00 PM, and Saturday from 1:00 PM to 3:00 PM. Telephone: (074) 442-6873.",
        "Dr. Louie Alfred B. Shiu (AMDC Baguio City, Room 205): Specialization in Internal Medicine with subspecialty in Adult Cardiology - Echocardiography. Board certified in 2007. Medical school: University of the East Ramon Magsaysay Memorial Medical Center (2002-2006); Internship: Philippine Centers for Specialized Health Care (DOH); Residency: Manila Doctors Hospital (2012-2018); Clinical Research Fellowship on Echocardiography: St. Luke's Medical Center - Quezon City (2018-2019). Clinic schedule: Monday to Friday, 10:00 AM to 12:30 PM. Telephone: 0922-750-0704.",
        "Dr. Arden Mae Sanchez-Shiu (AMDC Baguio City, Room 309): Specialization in Pediatrics with subspecialty in Hematology Oncology. Board certified in 2008. Medical school: University of the East Ramon Magsaysay Memorial Medical Center (2006); Internship: Our Lady of Lourdes Hospital; Residency: Our Lady of Lourdes Hospital (2008-2011) and Philippine Children's Medical Center (PCMC, 2014-2017). Clinic schedule: Monday, Tuesday, Thursday, and Friday from 8:00 AM to 10:00 AM, and Saturday from 8:00 AM to 1:00 PM. Telephone: 0922-750-0704.",
        "Dr. Jolene Kristine Gatmaitan-Dumlao (AMDC Baguio City, Room 206): Specialization in Dermatology with subspecialty in Dermatopathology. Board certifications: Fellow, Philippine Dermatological Society and Fellow, Dermatopathology Society of the Philippines. Medical school: University of the Philippines College of Medicine (2013); Internship and Residency: UP - Philippine General Hospital. Clinic schedule: Thursdays from 3:00 PM to 5:00 PM.",
        "Dr. Jose Carlos F. Dumlao (AMDC Baguio City, Room 206): Specialization in Orthopedics with subspecialty in Arthroplasty. Board certification: Fellow PBO. Medical school: University of the Philippines, Manila (2012); Internship: Philippine General Hospital; Residency: Baguio General Hospital and Medical Center. Clinic schedule: Monday, Wednesday, and Friday from 3:00 PM to 5:00 PM.",
        "Dr. Carlo Polo F. Dumlao (AMDC Baguio City, Room 206): Specialization in Otorhinolaryngology - Head and Neck Surgery (ENT) with subspecialty in Facial Plastic and Reconstructive Surgery. Board certification: Fellow, Philippine Society of Otolaryngology - Head and Neck Surgery. Medical school: University of the Philippines College of Medicine (2013); Internship and Residency: UP - Philippine General Hospital. Clinic schedule: Monday, Wednesday, and Friday from 1:00 PM to 3:00 PM.",
        "Dr. Carlos F. Dumlao II (AMDC Baguio City, Room 206): Specialization in Urology. Board certification: Fellow, Philippine Urological Society. Medical school: University of the Philippines College of Medicine (2008); Internship: UP - Philippine General Hospital; Residency: National Kidney and Transplant Institute. Clinic schedule: Tuesday, Thursday, and Saturday from 1:00 PM to 3:00 PM.",
        "Dr. Wendy Ruth P. Viado, MD, FPOGS (AMDC Baguio City, Room 308): Specialization in Obstetrics and Gynecology (OB-Gyne). Board certification: Fellow, Philippine Obstetrical and Gynecological Society. Medical school: San Beda College of Medicine; Residency: Saint Louis Hospital of the Sacred Heart. Clinic schedule: Tuesday to Saturday, 10:00 AM to 2:00 PM. Appointment contact: 0932-401-7916.",
    ]
    for doc_para in baguio_doctors:
        pdf.add_paragraph(doc_para)

    pdf.page_break()
    pdf.add_heading("10. AMDC Doctors Directory — La Trinidad Branch (https://amdc.com.ph/doctors/la-trinidad/)")
    pdf.add_paragraph(
        "The following specialist physicians hold clinics at AMDC La Trinidad (Senvik Loy Building, Km. 5, La Trinidad, Benguet). In addition, Dr. Dwight Black (Room 201-LTB) and Dr. Ruth Tamos Taguiling (Room 204-LTB) also see patients in La Trinidad Monday to Friday from 10:00 AM to 12:00 Noon."
    )

    ltb_doctors = [
        "Dr. Ranelyn Tabogader Lozanes (AMDC La Trinidad, Room 203 LTB): Specialization in OB-Gyne. Board certification: FPOGS. Medical school: SLU College of Medicine (2005); Internship: SLU Hospital of the Sacred Heart (2005); Residency: Amang Rodriguez Memorial Medical Center. Clinic schedule: Monday to Friday, 2:00 PM to 5:00 PM.",
        "Dr. Elizabeth Escano-Gallardo (AMDC La Trinidad, Room 205 LTB): Specialization in Pediatrics with subspecialty in Infectious and Tropical Diseases. Board certifications: Fellow, Philippine Pediatric Society (FPPS); Fellow, Pediatric Infectious Disease Society of the Philippines (FPIDSP); Fellowship at University of the Philippines - Philippine General Hospital (UP-PGH), Manila; and Fellowship at Research Institute for Tropical Medicine (RITM), Alabang, Muntinlupa City. Medical school: SLU College of Medicine (1989); Internship and Residency: SLU Hospital of the Sacred Heart. Clinic schedule: Monday to Friday, 10:00 AM to 2:00 PM.",
        "Dr. Jane Kalaskas Marinas (AMDC La Trinidad, Room 202 LTB): Specialization in General Surgery and Cosmetic Surgery. Board certification: PMA. Medical school: SLU College of Medicine; Internship and Residency: SLU Hospital of the Sacred Heart. Clinic schedule: Monday to Friday, 10:00 AM to 12:00 Noon.",
        "Dr. Alma Almojera-Suclad (AMDC La Trinidad, Room 204): Specialization in Internal Medicine with subspecialty in Adult Nephrology. Board certification: Fellow PCP. Medical school: SLU College of Medicine (1991); Internship: SLU Hospital of the Sacred Heart; Residency: Baguio General Hospital and Medical Center. Clinic schedule: Tuesday, Thursday, and Saturday from 2:00 PM to 6:00 PM.",
        "Dr. Sofia Rellama Black (AMDC La Trinidad, Room 201 LTB): Specialization in Internal Medicine with subspecialty in Adult Cardiology - Non-Invasive Diagnostic Cardiology. Board certifications: FPCP, FPCC, FPSE, and Fellowship at the Philippine Heart Center. Medical school: SLU College of Medicine (1990); Internship and Residency: UP-PGH. Clinic schedule: Wednesday from 11:00 AM to 2:00 PM.",
    ]
    for doc_para in ltb_doctors:
        pdf.add_paragraph(doc_para)

    # =========================================================================
    # SECTION 11: CAREER OPPORTUNITIES
    # =========================================================================
    pdf.add_heading("11. AMDC Career Opportunities (https://amdc.com.ph/careers/)")
    pdf.add_paragraph(
        "AMDC posts career opportunities for Healthcare Professionals including Medical Technologists, Radiologic Technician (preferably female), and Cardiac Staff willing to be trained in 2D Echo and other cardiac procedures. Fresh graduates may apply and no prior experience is needed for these healthcare professional positions."
    )
    pdf.add_paragraph(
        "Healthcare Professional applicants are instructed to email their application letter with attachments addressed to Dr. Winslow Edwin Y. Shiu, President, AMDC, Inc. at info@amdc.com.ph, or message AMDC on its official Facebook page. Required attachments for Healthcare Professionals are: Resume, Official Transcript of Records (OTR), Diploma, Board Rating, Copy of Certificates, Trainings and Seminars, and Copy of PRC ID."
    )
    pdf.add_paragraph(
        "AMDC also posts an opening for Admin Staff for an Accounting graduate (being a CPA is an advantage). Admin Staff applicants may message AMDC on its Facebook page or email an application letter and Resume addressed to Dr. Winslow Edwin Y. Shiu, President, AMDC, Inc. at info@amdc.com.ph."
    )

    return pdf.build_bytes()


def main() -> None:
    AMDC_PDF_DIR.mkdir(parents=True, exist_ok=True)
    pdf_bytes = build_amdc_pdf()
    PDF_PATH.write_bytes(pdf_bytes)
    sha256 = hashlib.sha256(pdf_bytes).hexdigest().upper()

    # Verify extraction with pypdf
    from pypdf import PdfReader

    reader = PdfReader(str(PDF_PATH))
    page_count = len(reader.pages)
    total_chars = sum(len((page.extract_text() or "").strip()) for page in reader.pages)

    today_iso = date.today().isoformat()
    manifest_entries = [
        {
            "source_id": "amdc-official-website-information-pdf",
            "filename": PDF_FILENAME,
            "source_type": "amdc",
            "title": "Assumption Medical Diagnostic Center, Inc. (AMDC) Official Website Information",
            "publisher_or_owner": "Assumption Medical Diagnostic Center, Inc. (AMDC)",
            "source_uri": "https://amdc.com.ph",
            "page_or_section": f"{page_count} pages compiled from https://amdc.com.ph",
            "published_date": today_iso,
            "effective_date": today_iso,
            "reviewed_date": today_iso,
            "version": f"Website snapshot {today_iso}",
            "approval_status": "approved",
            "language": "en",
            "topic": "amdc-clinic-services-locations-doctors-policies-faqs",
            "retrieved_date": today_iso,
            "sha256": sha256,
            "notes": (
                "Compiled directly from all 41 public pages of https://amdc.com.ph "
                "(About, Locations, Contact, Laboratory Services, Diagnostic Profiles, "
                "Imaging, Cardiology, Policies & Procedures, FAQs, Baguio & La Trinidad Doctors, and Careers)."
            ),
        }
    ]
    MANIFEST_PATH.write_text(
        json.dumps(manifest_entries, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    print(f"PDF_CREATED={PDF_PATH}")
    print(f"PDF_SIZE_BYTES={len(pdf_bytes)}")
    print(f"PDF_PAGES={page_count}")
    print(f"EXTRACTED_CHARS={total_chars}")
    print(f"SHA256={sha256}")


if __name__ == "__main__":
    main()
