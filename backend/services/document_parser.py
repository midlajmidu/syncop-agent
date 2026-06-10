from pypdf import PdfReader
from docx import Document


def extract_text(
    file_path: str,
    file_type: str
):

    if file_type == "pdf":

        reader = PdfReader(
            file_path
        )

        text = ""

        for page in reader.pages:

            page_text = (
                page.extract_text()
            )

            if page_text:

                text += (
                    page_text + "\n"
                )

        return text

    elif file_type == "txt":

        with open(
            file_path,
            "r",
            encoding="utf-8"
        ) as f:

            return f.read()

    elif file_type == "docx":

        doc = Document(
            file_path
        )

        return "\n".join(
            [
                p.text
                for p in doc.paragraphs
            ]
        )

    elif file_type == "csv":
        import csv
        rows = []
        try:
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                reader = csv.reader(f)
                for row in reader:
                    if any(row):
                        rows.append(", ".join(row))
            return "\n".join(rows)
        except Exception as e:
            print(f"CSV Parse Error: {e}")
            return ""

    return ""