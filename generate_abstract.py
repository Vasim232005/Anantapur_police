from fpdf import FPDF

class PDF(FPDF):
    def header(self):
        # Arial bold 15
        self.set_font('Arial', 'B', 15)
        # Title
        self.cell(0, 10, 'Multilingual AI-Powered Police Complaint', 0, 1, 'C')
        self.cell(0, 10, 'and Auto-FIR Portal', 0, 1, 'C')
        # Line break
        self.ln(10)

    def footer(self):
        # Position at 1.5 cm from bottom
        self.set_y(-15)
        # Arial italic 8
        self.set_font('Arial', 'I', 8)
        # Page number
        self.cell(0, 10, 'Page ' + str(self.page_no()) + '/{nb}', 0, 0, 'C')

def generate_pdf():
    pdf = PDF()
    pdf.alias_nb_pages()
    pdf.add_page()
    pdf.set_font('Arial', '', 12)

    abstract_text = """This prototype is an intelligent, interactive Police Complaint Portal designed to streamline the reporting of incidents and emergencies. At its core, it leverages advanced natural language processing (Google Gemini Pro) to provide a conversational AI assistant capable of interacting with victims or witnesses dynamically. To maximize accessibility, particularly in rural or diverse demographic areas, the system supports multilingual text and voice-based input (English, Hindi, and Telugu) via modern Speech Recognition and Speech Synthesis APIs.

The system guides the user through the reporting process, intelligently querying for missing details (such as landmarks or vehicle details) and continuously evaluating the conversational context for high-priority emergencies (which triggers "Panic" mode escalation). Once sufficient information is extracted, the AI automatically drafts an official First Information Report (FIR). For accountability and security, reports are recorded into a relational database along with the complainant's geographic coordinates, a system audit trail, and a deterministic cryptographic signature to ensure the digital integrity of the filed FIR.

Ultimately, this prototype demonstrates a modern approach to public safety infrastructure by reducing friction in police reporting, eliminating language barriers, ensuring critical data is accurately captured, and expediting the preliminary report-generation process."""

    # Multi-cell helps line-wrap the text
    pdf.multi_cell(0, 8, abstract_text)

    # Output the PDF
    pdf.output("Prototype_Abstract.pdf")

if __name__ == "__main__":
    generate_pdf()
