from pypdf import PdfReader
from pptx import Presentation
import re


def clean_text(text):
    """Extra spaces aur blank lines hata deta hai"""
    text = re.sub(r' +', ' ', text)        # multiple spaces ko ek space banao
    text = re.sub(r'\n\s*\n', '\n', text)  # extra blank lines hatao
    return text.strip()


def extract_text_from_pdf(file_path):
    """PDF file se saara text nikalta hai"""
    reader = PdfReader(file_path)
    full_text = ""
    
    for page in reader.pages:
        full_text += page.extract_text() + "\n"
    
    return clean_text(full_text)


def extract_text_from_pptx(file_path):
    """PowerPoint file se saara text nikalta hai"""
    presentation = Presentation(file_path)
    full_text = ""
    
    for slide in presentation.slides:
        for shape in slide.shapes:
            if shape.has_text_frame:
                for paragraph in shape.text_frame.paragraphs:
                    for run in paragraph.runs:
                        full_text += run.text + " "
        full_text += "\n"
    
    return clean_text(full_text)


def extract_pitch_text(file_path):
    """
    File ka type dekh kar sahi function call karta hai.
    PDF ho ya PPT, dono handle karta hai.
    """
    if file_path.endswith(".pdf"):
        return extract_text_from_pdf(file_path)
    elif file_path.endswith(".pptx"):
        return extract_text_from_pptx(file_path)
    else:
        raise ValueError("Sirf .pdf ya .pptx files supported hain abhi")


# # Test karte hain
# if __name__ == "__main__":
#     # Tumhare paas koi test PDF ya PPTX file honi chahiye
#     file_path = "test_pitch.pdf"  # apni file ka naam/path daal
    
#     text = extract_pitch_text(file_path)
#     print("Extracted text:")
#     print(text)