from pathlib import Path
from fpdf import FPDF
from io import BytesIO

FONT_DIR = Path("C:/Windows/Fonts")
FONT_NORMAL = FONT_DIR / "arial.ttf"
FONT_BOLD = FONT_DIR / "arialbd.ttf"

def criar_pdf_playlists(playlists):
    pdf = FPDF(
        orientation='P',
        unit='mm',
        format='A4'
    )

    if not FONT_NORMAL.exists() or not FONT_BOLD.exists():
        raise FileNotFoundError("Não foi possível encontrar as fontes do sistema.")

    pdf.add_font(family="Arial", style='', fname=str(FONT_NORMAL))
    pdf.add_font(family="Arial", style='B', fname=str(FONT_BOLD))

    pdf.add_page()

    # Título do Relatório
    pdf.set_font("Arial", style='B', size=18)
    pdf.cell(
        w=0, h=15,
        text="Relatorio de Playlists da Plataforma",
        align='C',
        new_x="LMARGIN", new_y="NEXT"
    )

    pdf.ln(5)

    # Subtítulo com contagem
    pdf.set_font("Arial", size=12)
    pdf.cell(
        w=0, h=10,
        text=f"Total de playlists registadas: {len(playlists)}",
        new_x="LMARGIN", new_y="NEXT"
    )

    pdf.ln(5)

    # Cabeçalho da Tabela
    pdf.set_font("Arial", style="B", size=10)
    pdf.set_fill_color(220, 230, 241)

    pdf.cell(w=15, h=10, text="ID", border=1, align='C', fill=True)
    pdf.cell(w=75, h=10, text="Nome da Playlist", border=1, align='C', fill=True)
    pdf.cell(w=65, h=10, text="Criador", border=1, align='C', fill=True)
    pdf.cell(w=35, h=10, text="Músicas", border=1, align='C', fill=True, new_x="LMARGIN", new_y="NEXT")

    # Linhas de Dados
    pdf.set_font("Arial", size=9)
    for pl in playlists:
        nome_pl = str(pl['nome_playlist']).encode('latin-1', 'replace').decode('latin-1')
        criador = str(pl['criador']).encode('latin-1', 'replace').decode('latin-1')

        pdf.cell(w=15, h=8, text=str(pl['id_playlist']), border=1, align='C')
        pdf.cell(w=75, h=8, text=nome_pl[:35], border=1, align='L')
        pdf.cell(w=65, h=8, text=criador[:30], border=1, align='L')
        pdf.cell(w=35, h=8, text=str(pl['total_musicas']), border=1, align='C', new_x="LMARGIN", new_y="NEXT")

    pdf_bytes = pdf.output()
    return BytesIO(pdf_bytes)