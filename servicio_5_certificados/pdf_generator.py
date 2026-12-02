import hashlib
from datetime import datetime
from pathlib import Path
from fpdf import FPDF

BASE_DIR = Path(__file__).resolve().parent
DIPLOMAS_DIR = BASE_DIR / "diplomas_generados"
DIPLOMAS_DIR.mkdir(exist_ok=True)


def generar_diploma_pdf(
    folio: str,
    estudiante_nombre: str,
    curso_titulo: str,
    instructor: str,
    fecha_emision: datetime,
) -> tuple[str, str]:
    """Genera un archivo PDF horizontal para el diploma y devuelve (ruta_relativa, hash_sha256)."""
    nombre_archivo = f"{folio}.pdf"
    ruta_completa = DIPLOMAS_DIR / nombre_archivo

    # Firma digital simulada (SHA-256)
    cadena_firma = f"{folio}|{estudiante_nombre}|{curso_titulo}|{fecha_emision.isoformat()}"
    hash_validacion = hashlib.sha256(cadena_firma.encode("utf-8")).hexdigest()[:24].upper()

    pdf = FPDF(orientation="L", unit="mm", format="A4")
    pdf.add_page()

    # Marco decorativo
    pdf.set_draw_color(25, 55, 109)
    pdf.set_line_width(2)
    pdf.rect(10, 10, 277, 190)
    pdf.set_line_width(0.5)
    pdf.rect(14, 14, 269, 182)

    # Encabezado
    pdf.set_font("Helvetica", "B", 26)
    pdf.set_text_color(25, 55, 109)
    pdf.ln(22)
    pdf.cell(0, 15, "CERTIFICADO DE FINALIZACION", align="C", new_x="LMARGIN", new_y="NEXT")

    pdf.set_font("Helvetica", "", 13)
    pdf.set_text_color(80, 80, 80)
    pdf.ln(6)
    pdf.cell(0, 10, "Se otorga el presente reconocimiento a:", align="C", new_x="LMARGIN", new_y="NEXT")

    # Nombre del estudiante
    pdf.set_font("Helvetica", "B", 24)
    pdf.set_text_color(0, 0, 0)
    pdf.ln(4)
    pdf.cell(0, 14, estudiante_nombre.upper(), align="C", new_x="LMARGIN", new_y="NEXT")

    # Curso
    pdf.set_font("Helvetica", "", 13)
    pdf.set_text_color(80, 80, 80)
    pdf.ln(6)
    pdf.cell(0, 10, "Por haber completado satisfactoriamente el curso:", align="C", new_x="LMARGIN", new_y="NEXT")

    pdf.set_font("Helvetica", "B", 18)
    pdf.set_text_color(25, 55, 109)
    pdf.ln(2)
    pdf.cell(0, 12, f'"{curso_titulo}"', align="C", new_x="LMARGIN", new_y="NEXT")

    # Pie de firma y metadatos
    pdf.ln(22)
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_text_color(40, 40, 40)
    pdf.cell(0, 8, f"Instructor: {instructor}", align="C", new_x="LMARGIN", new_y="NEXT")

    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(100, 100, 100)
    pdf.ln(6)
    pdf.cell(
        0,
        6,
        f"Folio: {folio}   |   Fecha de emision: {fecha_emision.strftime('%Y-%m-%d %H:%M UTC')}   |   Sello Digital: {hash_validacion}",
        align="C",
        new_x="LMARGIN",
        new_y="NEXT",
    )

    pdf.output(str(ruta_completa))
    return str(ruta_completa), hash_validacion