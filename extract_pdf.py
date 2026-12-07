import pdfplumber

pdf_path = "data/raw/AccidentProneAreas.pdf"

with pdfplumber.open(pdf_path) as pdf:

    for page_number, page in enumerate(pdf.pages, start=1):

        print("\n==============================")
        print("PAGE:", page_number)
        print("==============================")

        text = page.extract_text()

        if text:
            print(text)