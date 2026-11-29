'''Genera las dos presentaciones (.pptx) de la Primera Prueba con python-pptx.

Las figuras salen de Resultados/Figuras (generadas por workflow.py) y de
Presentaciones/figuras. Las notas del orador contienen el guion de la defensa.

Uso: python Prueba1_y_Anteproyecto/Presentaciones/construir_presentaciones.py
'''
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt, Emu

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
FIG = ROOT / 'Resultados' / 'Figuras'
E4 = ROOT / 'Resultados' / 'E4'
OWN = HERE / 'figuras'
LOGO = ROOT / 'Informes' / 'Anteproyecto' / 'logo_utem.png'

AZUL = RGBColor(0x00, 0x52, 0x93)
AZUL_CLARO = RGBColor(0xE8, 0xF0, 0xF8)
NARANJO = RGBColor(0xE6, 0x78, 0x14)
GRIS = RGBColor(0x44, 0x4B, 0x55)
BLANCO = RGBColor(0xFF, 0xFF, 0xFF)
W, H = Inches(13.333), Inches(7.5)


class Deck:
    def __init__(self, footer):
        self.prs = Presentation()
        self.prs.slide_width, self.prs.slide_height = W, H
        self.footer = footer
        self.n = 0

    def _blank(self):
        self.n += 1
        return self.prs.slides.add_slide(self.prs.slide_layouts[6])

    def _text(self, slide, left, top, width, height, text, size=18, bold=False,
              color=GRIS, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP):
        box = slide.shapes.add_textbox(left, top, width, height)
        tf = box.text_frame
        tf.word_wrap = True
        tf.vertical_anchor = anchor
        lines = text if isinstance(text, list) else [text]
        for i, line in enumerate(lines):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            run = p.add_run()
            run.text = line
            run.font.size = Pt(size)
            run.font.bold = bold
            run.font.color.rgb = color
            run.font.name = 'Calibri'
            p.alignment = align
        return box

    def _bullets(self, slide, left, top, width, height, items, size=18):
        box = slide.shapes.add_textbox(left, top, width, height)
        tf = box.text_frame
        tf.word_wrap = True
        for i, item in enumerate(items):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            sub = item.startswith('  ')
            text = item.strip()
            bold_part, _, rest = text.partition('|')
            p.space_after = Pt(8 if not sub else 4)
            p.level = 1 if sub else 0
            marker = p.add_run()
            marker.text = ('– ' if sub else '■  ')
            marker.font.size = Pt(size - 6 if not sub else size - 3)
            marker.font.color.rgb = NARANJO if not sub else GRIS
            if rest:
                r1 = p.add_run(); r1.text = bold_part; r1.font.bold = True
                r1.font.size = Pt(size - (3 if sub else 0)); r1.font.color.rgb = AZUL
                r2 = p.add_run(); r2.text = rest
                r2.font.size = Pt(size - (3 if sub else 0)); r2.font.color.rgb = GRIS
            else:
                r = p.add_run(); r.text = bold_part
                r.font.size = Pt(size - (3 if sub else 0)); r.font.color.rgb = GRIS
        return box

    def _chrome(self, slide, title, section=None):
        band = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, W, Inches(1.05))
        band.fill.solid(); band.fill.fore_color.rgb = AZUL; band.line.fill.background()
        self._text(slide, Inches(0.5), Inches(0.12), Inches(10.6), Inches(0.85), title,
                   size=30, bold=True, color=BLANCO, anchor=MSO_ANCHOR.MIDDLE)
        if section:
            self._text(slide, Inches(10.2), Inches(0.12), Inches(2.8), Inches(0.85), section,
                       size=14, color=RGBColor(0xC9, 0xDB, 0xEE), align=PP_ALIGN.RIGHT,
                       anchor=MSO_ANCHOR.MIDDLE)
        line = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, Inches(1.05), W, Inches(0.06))
        line.fill.solid(); line.fill.fore_color.rgb = NARANJO; line.line.fill.background()
        slide.shapes.add_picture(str(LOGO), Inches(0.45), Inches(6.85), height=Inches(0.5))
        self._text(slide, Inches(1.2), Inches(6.9), Inches(9), Inches(0.4), self.footer,
                   size=11, color=RGBColor(0x88, 0x8E, 0x96))
        self._text(slide, Inches(11.8), Inches(6.9), Inches(1.1), Inches(0.4), str(self.n),
                   size=11, color=RGBColor(0x88, 0x8E, 0x96), align=PP_ALIGN.RIGHT)

    def _notes(self, slide, notes):
        slide.notes_slide.notes_text_frame.text = notes

    def _picture(self, slide, path, left, top, width=None, height=None, caption=None):
        pic = slide.shapes.add_picture(str(path), left, top, width=width, height=height)
        if caption:
            self._text(slide, left, pic.top + pic.height + Inches(0.05), pic.width, Inches(0.4),
                       caption, size=11, color=RGBColor(0x6B, 0x72, 0x7A), align=PP_ALIGN.CENTER)
        return pic

    def _table(self, slide, left, top, width, rows, col_widths=None, size=14, highlight_row=None):
        n_rows, n_cols = len(rows), len(rows[0])
        height = Inches(0.42) * n_rows
        table = slide.shapes.add_table(n_rows, n_cols, left, top, width, height).table
        for j in range(n_cols):
            if col_widths:
                table.columns[j].width = col_widths[j]
        for i, row in enumerate(rows):
            for j, value in enumerate(row):
                cell = table.cell(i, j)
                cell.text = str(value)
                para = cell.text_frame.paragraphs[0]
                para.font.size = Pt(size)
                para.alignment = PP_ALIGN.CENTER if j else PP_ALIGN.LEFT
                cell.fill.solid()
                if i == 0:
                    cell.fill.fore_color.rgb = AZUL
                    para.font.bold = True
                    para.font.color.rgb = BLANCO
                elif i == highlight_row:
                    cell.fill.fore_color.rgb = RGBColor(0xFD, 0xEB, 0xD9)
                    para.font.bold = True
                    para.font.color.rgb = GRIS
                else:
                    cell.fill.fore_color.rgb = AZUL_CLARO if i % 2 else BLANCO
                    para.font.color.rgb = GRIS
        return table

    def callout(self, slide, left, top, width, height, text, size=16):
        box = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left, top, width, height)
        box.fill.solid(); box.fill.fore_color.rgb = RGBColor(0xFD, 0xEB, 0xD9)
        box.line.color.rgb = NARANJO
        tf = box.text_frame; tf.word_wrap = True
        tf.margin_left = tf.margin_right = Inches(0.2)
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        for i, line in enumerate(text.split('\n')):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            r = p.add_run(); r.text = line
            r.font.size = Pt(size); r.font.color.rgb = GRIS; r.font.bold = True
            p.alignment = PP_ALIGN.CENTER
        return box

    def cover(self, title, subtitle, authors, notes):
        s = self._blank()
        bg = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, W, H)
        bg.fill.solid(); bg.fill.fore_color.rgb = AZUL; bg.line.fill.background()
        stripe = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, Inches(5.2), W, Inches(0.08))
        stripe.fill.solid(); stripe.fill.fore_color.rgb = NARANJO; stripe.line.fill.background()
        card = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(11.3), Inches(0.4), Inches(1.6), Inches(1.6))
        card.fill.solid(); card.fill.fore_color.rgb = BLANCO; card.line.fill.background()
        s.shapes.add_picture(str(LOGO), Inches(11.45), Inches(0.5), height=Inches(1.4))
        self._text(s, Inches(0.8), Inches(1.4), Inches(10.2), Inches(2.6), title, size=44, bold=True, color=BLANCO,
                   anchor=MSO_ANCHOR.BOTTOM)
        self._text(s, Inches(0.8), Inches(4.1), Inches(10.5), Inches(0.9), subtitle, size=22,
                   color=RGBColor(0xC9, 0xDB, 0xEE))
        self._text(s, Inches(0.8), Inches(5.5), Inches(11.5), Inches(1.6), authors, size=17, color=BLANCO)
        self._notes(s, notes)

    def content(self, title, section, notes, builder):
        s = self._blank()
        self._chrome(s, title, section)
        builder(self, s)
        self._notes(s, notes)

    def references(self, refs, notes):
        def build(d, s):
            box = s.shapes.add_textbox(L, T, Inches(12.2), Inches(5.3))
            tf = box.text_frame; tf.word_wrap = True
            for i, ref in enumerate(refs):
                p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
                p.space_after = Pt(6)
                r = p.add_run(); r.text = f'[{i + 1}]  '; r.font.size = Pt(13); r.font.bold = True
                r.font.color.rgb = NARANJO
                r2 = p.add_run(); r2.text = ref; r2.font.size = Pt(13); r2.font.color.rgb = GRIS
        self.content('Referencias', 'Fuentes', notes, build)

    def save(self, path):
        self.prs.save(str(path))


L, T = Inches(0.6), Inches(1.45)


def parte2():
    d = Deck('Herramientas para Ciencia de Datos (INFB6052) · UTEM · Primera Prueba, Parte II')
    d.cover('Red neuronal desde cero, ETL e integración analítica',
            'Primera Prueba · Parte II: ejercicios E1 a E4',
            ['Gianfranco Giannoni Ureta  ·  Claudia Cancino Quiroz',
             'Prof. Dr. Ing. Michael Miranda Sandoval  ·  2 de diciembre de 2026',
             'github.com/GotohGoz/Herramientas-CCDD'],
            'CLAUDIA (20 s): Buenos días, profesor. Somos Gianfranco Giannoni y Claudia Cancino. '
            'Presentamos la Parte II de la primera prueba: una red neuronal programada desde cero, '
            'un ETL trazable, la comparación con scikit-learn y un prototipo analítico. Todo está en '
            'el repositorio que aparece en pantalla y se ejecuta en vivo.')

    d.content('Datos y objetivo', 'Contexto',
              'CLAUDIA (40 s): Usamos Banknote Authentication de UCI, con licencia CC BY 4.0: 1.372 '
              'registros y cuatro características calculadas con wavelets sobre imágenes de billetes. '
              'La clase es binaria. Un detalle importante: la ficha no dice si 1 significa genuino o '
              'falsificado, así que no lo interpretamos. Lo que buscamos es comparar una red propia con '
              'una biblioteca bajo exactamente el mismo protocolo.',
              lambda d, s: (
                  d._bullets(s, L, T, Inches(6.4), Inches(5), [
                      'Fuente: |Banknote Authentication, UCI 267 (Lohweg, 2012), CC BY 4.0',
                      'Volumen: |1.372 registros, 4 características y clase 0/1',
                      '  Varianza, asimetría, curtosis y entropía (wavelets)',
                      'Semántica: |la ficha no dice qué significa 0 o 1, así que no se interpreta',
                      'Objetivo: |red propia vs scikit-learn con el mismo protocolo, más un prototipo',
                  ], size=19),
                  d._picture(s, FIG / 'e2_distribucion_clases.png', Inches(7.3), Inches(1.5), height=Inches(4.6),
                             caption='Distribución de clases (E2)')))

    d.content('E2 · ETL trazable y sin fuga', 'Ejercicio 2',
              'CLAUDIA (60 s): El ETL lee el archivo original sin modificarlo y registra fecha, licencia y '
              'sha256. Validamos tipos, ausentes, no finitos y duplicados: hay 24 duplicados y no los '
              'borramos, porque pueden ser mediciones legítimas, pero los dejamos siempre en la misma '
              'partición para que no haya fuga. Partimos 60/20/20 estratificado y recién después '
              'ajustamos el escalado, solo con train. Si el profe pregunta por qué: si calculo la media '
              'con todo, el test se filtra al entrenamiento. Elegimos ETL y no ELT porque el volumen es '
              'chico y conviene validar antes de cargar.',
              lambda d, s: (
                  d._bullets(s, L, T, Inches(6.2), Inches(5.2), [
                      'Extracción: |original intacto, con fecha, licencia y sha256',
                      'Calidad: |0 ausentes, 0 no finitos, 24 duplicados conservados',
                      'Partición: |60/20/20 estratificada (823 / 275 / 274)',
                      '  Duplicados idénticos siempre en la misma partición',
                      'Escalado: |z-score ajustado SOLO con train',
                      'Carga: |CSV más manifest.json (calidad, partición y escalador)',
                      '¿Por qué ETL? |volumen chico y destino local; se valida antes de cargar',
                  ], size=18),
                  d._picture(s, FIG / 'e2_distribuciones_caracteristicas.png', Inches(7.0), Inches(1.45),
                             width=Inches(5.9), caption='Distribuciones por clase (E2)')))

    d.content('E1 · MLP 4–8–1 en Python puro', 'Ejercicio 1',
              'GIANFRANCO (60 s): La red solo importa math y random. Cuatro entradas, ocho neuronas '
              'ocultas con tanh y una salida sigmoide. La pérdida es entropía cruzada calculada desde '
              'el logit para no tener log de cero. En backpropagation el error de salida es p menos y; '
              'se propaga a la capa oculta multiplicando por el peso y por la derivada de tanh, 1 menos '
              'h al cuadrado. Calculamos todos los gradientes con los pesos anteriores y recién ahí '
              'actualizamos todo a la vez. Tasa 0,03, 180 épocas, descenso de gradiente full-batch.',
              lambda d, s: (
                  d._bullets(s, L, T, Inches(6.6), Inches(5.2), [
                      'Solo |math y random: sin NumPy ni scikit-learn en la red',
                      'Forward: |h = tanh(W¹x + b¹),  p = σ(w²·h + b²)',
                      'Pérdida: |BCE estable desde el logit: max(z,0) − yz + ln(1+e^−|z|)',
                      'Backprop: |δ² = p − y ;  δ¹ = δ²·w²·(1 − h²)',
                      'Actualización: |simultánea, full-batch, η = 0,03, 180 épocas',
                      'Inicialización: |Glorot uniforme con semilla fija',
                  ], size=19),
                  d.callout(s, Inches(7.6), Inches(1.9), Inches(5.1), Inches(1.6),
                            'Arquitectura 4 → 8 (tanh) → 1 (sigmoide)\n49 parámetros entrenables', size=20),
                  d.callout(s, Inches(7.6), Inches(3.9), Inches(5.1), Inches(1.6),
                            'predict_proba entrega p;\npredict aplica el umbral τ = 0,5', size=18)))

    d.content('E1 · Verificación y entrenamiento', 'Ejercicio 1',
              'GIANFRANCO (50 s): Antes de confiar en los resultados verificamos los gradientes por '
              'diferencias finitas: el error máximo fue 8 por 10 a la menos 11, muy bajo la tolerancia '
              'de 10 a la menos 5. Elegimos épsilon 10 a la menos 6 porque equilibra el error de '
              'truncamiento, del orden de épsilon al cuadrado, con el de redondeo. La curva muestra que '
              'train y validación bajan juntas, así que no hay sobreajuste, pero siguen bajando en la '
              'época 180: el modelo quedó subajustado. Eso lo retomamos en dos diapositivas más.',
              lambda d, s: (
                  d._bullets(s, L, T, Inches(5.6), Inches(5.2), [
                      'Gradientes: |error máximo 8,3·10⁻¹¹ (tolerancia 10⁻⁵) ✓',
                      '  ε = 10⁻⁶ equilibra truncamiento (≈ε²) y redondeo (≈u/ε)',
                      'Prueba sintética: |salidas finitas en [0,1]; XOR: la pérdida baja',
                      '  No demuestra generalización: solo funcionamiento',
                      'Pérdida: |0,66 → 0,26 (train) y 0,25 (validación)',
                      '  Sin sobreajuste, pero sigue bajando ⇒ subajuste',
                  ], size=18),
                  d._picture(s, FIG / 'e1_perdida_seed_42.png', Inches(6.4), Inches(1.45), width=Inches(6.5),
                             caption='Pérdida BCE por época, semilla 42')))

    d.content('E1 · Resultados en prueba', 'Ejercicio 1',
              'GIANFRANCO (50 s): Evaluamos el test una sola vez por semilla, con la configuración ya '
              'fijada. Con la semilla 42 el F1 es 0,962: siete falsos negativos y dos falsos positivos. '
              'En cinco semillas el F1 medio es 0,949, pero varía de 0,865 a 1. La semilla 57 ya tenía '
              'la peor exactitud en validación, así que la validación avisaba sin mirar el test. La '
              'línea base que siempre predice la clase mayoritaria llega solo a 0,555 de exactitud y '
              'recall cero.',
              lambda d, s: (
                  d._table(s, L, T, Inches(7.0), [
                      ['Semilla', 'Exact. valid.', 'Exact. test', 'Recall', 'F1'],
                      ['11', '0,975', '1,000', '1,000', '1,000'],
                      ['23', '0,949', '0,964', '0,926', '0,958'],
                      ['42', '0,953', '0,967', '0,943', '0,962'],
                      ['57', '0,898', '0,880', '0,869', '0,865'],
                      ['89', '0,949', '0,964', '0,934', '0,958'],
                      ['Media', '0,945', '0,955', '0,934', '0,949 ± 0,05'],
                      ['Línea base', '—', '0,555', '0,000', '0,000'],
                  ], size=15, highlight_row=6),
                  d._picture(s, FIG / 'e1_matriz_confusion_seed_42.png', Inches(8.0), Inches(1.45),
                             height=Inches(4.7), caption='Matriz de confusión, semilla 42')))

    d.content('E1 · Diagnóstico solo con validación', 'Ejercicio 1',
              'GIANFRANCO (50 s): Como la pérdida seguía bajando, comprobamos el subajuste sin tocar el '
              'test: entrenamos el mismo MLP con otras tasas y más épocas y medimos solo validación. '
              'La configuración que usamos es la peor de la tabla; con tasa 0,3 la red propia llega a '
              '0,99 y casi deja de depender de la semilla. La rúbrica pide diagnosticar sin alterar '
              'resultados, por eso los resultados oficiales no se cambiaron. Esto demuestra que la '
              'diferencia con scikit-learn es de optimización y no un error del código.',
              lambda d, s: (
                  d._table(s, L, T, Inches(7.6), [
                      ['Tasa η', 'Épocas', 'Pérdida valid.', 'Exactitud valid.', 'Peor semilla'],
                      ['0,03 (usada)', '180', '0,268', '0,945', '0,898'],
                      ['0,03', '600', '0,090', '0,979', '0,978'],
                      ['0,10', '180', '0,090', '0,979', '0,978'],
                      ['0,10', '600', '0,039', '0,988', '0,985'],
                      ['0,30', '180', '0,041', '0,988', '0,985'],
                      ['0,30', '600', '0,023', '0,989', '0,985'],
                  ], size=15, highlight_row=1),
                  d.callout(s, Inches(8.6), Inches(1.7), Inches(4.2), Inches(2.0),
                            'La red es correcta:\nle faltaron pasos de optimización', size=19),
                  d._text(s, Inches(8.6), Inches(4.0), Inches(4.2), Inches(2.4),
                          ['Script: sensibilidad_e1.py', 'El test no se lee.',
                           'Resultados oficiales sin alterar, como pide la rúbrica.'], size=15)))

    d.content('E3 · scikit-learn con el mismo protocolo', 'Ejercicio 3',
              'GIANFRANCO (50 s): En E3 usamos MLPClassifier con la misma arquitectura, las mismas '
              'particiones, el mismo escalado, la misma clase positiva y el mismo umbral, y las mismas '
              'cinco semillas, en un protocolo pareado. Acierta las 274 observaciones de prueba en las '
              'cinco semillas, sin advertencias de convergencia, y entrena unas cuatro veces más rápido. '
              'No son el mismo algoritmo: E1 es descenso de gradiente simple con 180 épocas y E3 es '
              'Adam con más de 400 iteraciones, mini-lotes y regularización.',
              lambda d, s: (
                  d._picture(s, FIG / 'e3_comparacion_f1.png', L, T, width=Inches(6.4),
                             caption='F1 por semilla: E1 vs E3'),
                  d._table(s, Inches(7.3), T, Inches(5.6), [
                      ['', 'E1 propio', 'E3 sklearn'],
                      ['F1 medio', '0,949', '1,000'],
                      ['Desv. F1', '0,050', '0,000'],
                      ['Optimizador', 'GD simple', 'Adam'],
                      ['Iteraciones', '180', '417–483'],
                      ['Entren. [s]', '1,95', '0,50'],
                      ['Inferencia [ms]', '1,19', '0,26'],
                  ], size=15),
                  d._text(s, Inches(7.3), Inches(4.8), Inches(5.6), Inches(1.6),
                          'Mismo dataset, partición, escalado, umbral y arquitectura: la diferencia se '
                          'atribuye a la optimización. Un tiempo local no prueba superioridad general.',
                          size=14)))

    d.content('E4 · Prototipo analítico libre', 'Ejercicio 4',
              'CLAUDIA (60 s): El prototipo recibe un CSV de predicciones, valida columnas, IDs únicos, '
              'valores finitos y rangos, aplica el umbral y guarda cada ejecución en SQLite con un '
              'identificador propio, así no se sobrescribe nada. Además genera un reporte, una matriz '
              'de confusión y un log. Para demostrar que es un flujo real, cambiamos un solo score en '
              'una copia y lo repetimos: el F1 pasa de 1,000 a 0,996 y ambas corridas quedan en la '
              'base. [DEMO EN VIVO: ejecutar el comando de la diapositiva con --threshold 0.3]',
              lambda d, s: (
                  d._bullets(s, L, T, Inches(6.4), Inches(5.2), [
                      'Entrada: |CSV de predicciones (ID, y, p)',
                      'Validación: |columnas, IDs únicos, valores finitos, y ∈ {0,1}, p ∈ [0,1]',
                      'Persistencia: |SQLite (e4_runs y e4_predictions) con run_id',
                      'Salidas: |reporte CSV, matriz PNG y log (sin rutas locales)',
                      'Demo: |1 score cambiado ⇒ F1 1,000 → 0,996',
                      '  python Scripts/prototipo_analitico.py --predictions … --threshold 0.3',
                  ], size=18),
                  d._picture(s, E4 / 'matriz_confusion_predicciones_demo_modificada_umbral_0_50.png',
                             Inches(7.6), Inches(1.45), height=Inches(4.7),
                             caption='Corrida con la copia modificada')))

    d.content('Libre vs comercial', 'Ejercicio 4',
              'CLAUDIA (45 s): La alternativa comercial se asigna por responsabilidades, no como '
              'equivalencia exacta: Blob Storage para archivos, Data Factory para orquestar, Azure ML '
              'para entrenar, Azure SQL para persistir y Power BI para visualizar. Para 1.372 filas, un '
              'usuario y sin datos sensibles, recomendamos lo libre: costo cero y se reproduce clonando '
              'el repo. Azure se justificaría con más volumen, varios usuarios con permisos, cargas '
              'programadas o monitoreo continuo. No inventamos precios.',
              lambda d, s: (
                  d._table(s, L, T, Inches(8.0), [
                      ['Responsabilidad', 'Libre (usado)', 'Azure (diseño)'],
                      ['Archivos', 'CSV en el repo', 'Blob Storage'],
                      ['Orquestación', 'Scripts Python', 'Data Factory'],
                      ['Entrenamiento', 'MLP propio + sklearn', 'Azure Machine Learning'],
                      ['Persistencia', 'SQLite', 'Azure SQL Database'],
                      ['Visualización', 'Matplotlib', 'Power BI'],
                  ], size=16),
                  d.callout(s, Inches(9.0), Inches(1.6), Inches(3.9), Inches(2.3),
                            'Recomendación: libre\n1.372 filas · 1 usuario\ncosto cero', size=18),
                  d._text(s, Inches(9.0), Inches(4.2), Inches(3.9), Inches(2.2),
                          'Azure se justifica con volumen, varios usuarios con permisos, cargas '
                          'programadas o monitoreo.', size=14)))

    d.content('Reproducibilidad y conclusiones', 'Cierre',
              'CLAUDIA (45 s): Reprodujimos todo en un segundo equipo con macOS: las siete pruebas '
              'pasan y las métricas son idénticas. Eso nos permitió encontrar y corregir dos problemas: '
              'un paquete que solo existe en Windows y el sha256 del archivo original, que cambiaba según '
              'el sistema operativo. En resumen: la red propia es correcta y le faltó optimización, el '
              'ETL no tiene fuga, y el prototipo integra y persiste resultados. Muchas gracias; quedamos '
              'atentos a sus preguntas.',
              lambda d, s: (
                  d._bullets(s, L, T, Inches(7.2), Inches(5.2), [
                      'Reproducido |en Windows y macOS: 7 pruebas OK, métricas idénticas',
                      'Corregido: |pywinpty solo en Windows; sha256 estable (.gitattributes)',
                      'E1: |implementación correcta; subajuste diagnosticado en validación',
                      'E2: |ETL trazable, sin fuga',
                      'E3: |comparación pareada y atribuible',
                      'E4: |flujo libre, persistente y actualizable',
                  ], size=19),
                  d.callout(s, Inches(8.3), Inches(2.0), Inches(4.5), Inches(2.6),
                            'Siguiente paso:\nη = 0,3 elegido en validación\n+ umbral según costo de error',
                            size=19)))
    d.references([
        'Lohweg, V. (2012). Banknote Authentication. UCI Machine Learning Repository. https://doi.org/10.24432/C55P57 (CC BY 4.0)',
        'Rumelhart, D. E., Hinton, G. E. y Williams, R. J. (1986). Learning representations by back-propagating errors. Nature, 323, 533–536.',
        'Glorot, X. y Bengio, Y. (2010). Understanding the difficulty of training deep feedforward neural networks. AISTATS.',
        'Kingma, D. P. y Ba, J. (2015). Adam: A Method for Stochastic Optimization. ICLR. arXiv:1412.6980',
        'Kaufman, S., Rosset, S., Perlich, C. y Stitelman, O. (2012). Leakage in data mining. ACM TKDD, 6(4).',
        'scikit-learn developers. MLPClassifier. scikit-learn.org/stable/modules/generated/sklearn.neural_network.MLPClassifier.html',
        'Microsoft Learn: Azure Blob Storage, Data Factory, Machine Learning, Azure SQL Database y Power BI (documentación oficial).',
        'Repositorio del trabajo: github.com/GotohGoz/Herramientas-CCDD',
    ], 'CLAUDIA (10 s, solo si hay tiempo): Estas son las fuentes: el dataset, los artículos '
       'clásicos de backpropagation, inicialización y Adam, el trabajo sobre fuga de datos y la '
       'documentación oficial de las herramientas. Todo está también en el informe y en el repositorio.')
    return d


def anteproyecto():
    d = Deck('Herramientas para Ciencia de Datos (INFB6052) · UTEM · Primera Prueba, Anteproyecto')
    d.cover('Priorización de inspecciones de mantenimiento con un clasificador de fallas',
            'Primera Prueba · Parte III: Anteproyecto',
            ['Claudia Cancino Quiroz  ·  Gianfranco Giannoni Ureta',
             'Prof. Dr. Ing. Michael Miranda Sandoval  ·  2 de diciembre de 2026',
             'Datos: AI4I 2020 Predictive Maintenance (UCI 601, CC BY 4.0)'],
            'CLAUDIA (15 s): Ahora el anteproyecto: llevamos lo de la Parte II a un problema con '
            'consecuencias operativas, que es decidir qué máquinas inspeccionar primero.')

    d.content('El problema', 'Problema',
              'CLAUDIA (50 s): Una falla no planificada detiene la línea y cuesta más que una '
              'inspección, pero no se puede inspeccionar todo siempre. El usuario es el supervisor de '
              'mantenimiento y la decisión es inspeccionar o no cada máquina en el próximo turno. El '
              'modelo entrega una probabilidad y un umbral ajustable; la decisión final es humana. '
              'La pregunta es verificable: si un MLP detecta más fallas que una regresión logística '
              'sin bajar la precisión, con el umbral fijado en validación.',
              lambda d, s: (
                  d._bullets(s, L, T, Inches(6.6), Inches(5.2), [
                      'Necesidad: |una falla no planificada cuesta más que una inspección',
                      'Usuario: |supervisor de mantenimiento',
                      'Decisión: |¿qué máquinas inspecciono en el próximo turno?',
                      'Salida: |probabilidad de falla y umbral ajustable; decide la persona',
                      'Alcance: |no predice el momento exacto ni usa sensores reales',
                  ], size=19),
                  d.callout(s, Inches(7.6), Inches(1.8), Inches(5.2), Inches(3.4),
                            'Pregunta verificable\n\nEn AI4I 2020, ¿un MLP detecta más fallas (recall) '
                            'que una regresión logística, sin bajar la precisión, con el umbral fijado '
                            'en validación?', size=17)))

    d.content('Antecedentes y estado del arte', 'Contexto',
              'CLAUDIA (45 s): Nos apoyamos en cuatro resultados conocidos. Con clases muy '
              'desbalanceadas la exactitud engaña y conviene ponderar las clases, según He y Garcia. '
              'Con desbalance, la curva precisión-recall informa más que la ROC, según Saito y '
              'Rehmsmeier. Si los errores cuestan distinto, el umbral se ajusta por costo, según Elkan. '
              'Y las variables derivadas de la etiqueta producen fuga, según Kaufman. AI4I se publicó '
              'justamente porque los datos reales de fallas casi nunca se pueden compartir.',
              lambda d, s: (
                  d._bullets(s, L, T, Inches(12.2), Inches(5.2), [
                      'Datos: |AI4I 2020 se publicó porque los datos reales de fallas rara vez se comparten (Matzka, 2020)',
                      'Desbalance: |la exactitud deja de informar; ponderar clases y medir la clase minoritaria (He y Garcia, 2009)',
                      'Métrica: |con desbalance, la curva precisión-recall es más informativa que la ROC (Saito y Rehmsmeier, 2015)',
                      'Decisión: |si los errores cuestan distinto, el umbral se ajusta por costo, no a 0,5 (Elkan, 2001)',
                      'Fuga: |las variables derivadas de la etiqueta inflan el desempeño (Kaufman et al., 2012)',
                  ], size=21),
                  d.callout(s, Inches(1.2), Inches(5.0), Inches(10.9), Inches(1.2),
                            'Por eso el diseño usa: pérdida ponderada · AUC-PR y recall · umbral por costo · '
                            'exclusión de los modos de falla', size=18)))

    d.content('De la Parte II al anteproyecto', 'Vínculo',
              'GIANFRANCO (40 s): Todo el anteproyecto reutiliza lo que ya construimos. La misma red '
              'propia, ahora con un peso por clase en la pérdida; el mismo ETL, con codificación de la '
              'variable de tipo y exclusión de columnas que filtran la etiqueta; la misma comparación, '
              'más una regresión logística como línea base fuerte; y el prototipo de SQLite, ahora con '
              'Streamlit para el supervisor. Lo nuevo es el desbalance de clases y una etiqueta con '
              'inconsistencias reales.',
              lambda d, s: (
                  d._table(s, L, T, Inches(12.1), [
                      ['', 'Parte II (Banknote)', 'Anteproyecto (AI4I 2020)'],
                      ['E1', 'MLP propio en Python puro', 'Mismo MLP + peso por clase en la pérdida'],
                      ['E2', 'ETL, IDs, 60/20/20, escalado en train', '+ one-hot de Type y exclusión de columnas con fuga'],
                      ['E3', 'MLPClassifier, 5 semillas', '+ regresión logística como línea base fuerte'],
                      ['E4', 'SQLite + diseño Azure', 'SQLite + Streamlit para el supervisor'],
                  ], col_widths=[Inches(1.1), Inches(4.8), Inches(6.2)], size=16),
                  d.callout(s, Inches(2.5), Inches(4.4), Inches(8.3), Inches(1.0),
                            'Lo nuevo: desbalance de clases y una etiqueta con inconsistencias reales', size=18)))

    d.content('Objetivos', 'Objetivos',
              'CLAUDIA (40 s): El objetivo general es construir y evaluar un flujo reproducible que '
              'convierta la probabilidad de falla en una lista priorizada. Los específicos son tres y '
              'medibles: un ETL que documente la calidad y excluya la fuga; una comparación con el mismo '
              'protocolo y métricas centradas en la clase positiva; y la selección del umbral por costo, '
              'entregada en Streamlit. No prometemos una exactitud ni causalidad: son datos sintéticos.',
              lambda d, s: (
                  d.callout(s, L, T, Inches(12.1), Inches(1.1),
                            'General: flujo reproducible que estime la probabilidad de falla y la convierta '
                            'en una lista priorizada de inspección', size=17),
                  d._bullets(s, L, Inches(2.9), Inches(12), Inches(3.6), [
                      '1. |ETL trazable que documente la calidad de la etiqueta y excluya variables con fuga',
                      '2. |Comparar línea base, regresión logística, MLP propio y MLPClassifier con el mismo '
                      'protocolo (recall, precisión, F1, AUC-PR)',
                      '3. |Elegir el umbral por costo en validación y entregarlo en una app Streamlit',
                      'Sin |promesas de exactitud ni causalidad: datos sintéticos, asociaciones',
                  ], size=19)))

    d.content('Datos: AI4I 2020', 'Datos',
              'CLAUDIA (50 s): El dataset es AI4I 2020 de UCI, con DOI y licencia CC BY 4.0. Es sintético: '
              'imita datos industriales porque los reales casi nunca se pueden publicar, y eso lo '
              'declaramos como límite. Tiene 10.000 registros, seis variables de proceso y la etiqueta '
              'de falla. Lo ejecutamos ya: solo un 3,39 % son fallas, y la tasa es mayor en productos de '
              'baja calidad, 3,92 %, que en los de alta, 2,09 %.',
              lambda d, s: (
                  d._bullets(s, L, T, Inches(6.0), Inches(5.2), [
                      'Fuente: |UCI 601 · DOI 10.24432/C5HS5C · CC BY 4.0',
                      'Sintético: |imita datos industriales reales (Matzka, 2020)',
                      'Volumen: |10.000 registros, sin faltantes',
                      'Entradas: |tipo (L/M/H), temperaturas [K], rpm, torque [Nm], desgaste [min]',
                      'Etiqueta: |Machine failure, con 339 fallas (3,39 %)',
                  ], size=18),
                  d._picture(s, OWN / 'ai4i_tasa_falla_por_tipo.png', Inches(6.8), Inches(1.45), width=Inches(6.1),
                             caption='Exploración preliminar ejecutada el 29-11-2026')))

    d.content('Riesgos de calidad ya detectados', 'Datos',
              'GIANFRANCO (50 s): La exploración ya mostró cuatro riesgos. Uno: las cinco columnas de '
              'modo de falla salen del mismo evento que la etiqueta; si las usamos como entrada, el '
              'modelo ve la respuesta, así que las excluimos. Dos: hay 9 fallas sin modo y 18 modos sin '
              'falla; no las borramos, las reportamos. Tres: con 3,39 % de fallas, un modelo que dice '
              'siempre que no falla acierta el 96,6 % y no detecta ninguna. Cuatro: el CSV trae una marca '
              'BOM en el encabezado, que hay que leer con utf-8-sig.',
              lambda d, s: (
                  d._bullets(s, L, T, Inches(7.4), Inches(5.2), [
                      'Fuga: |TWF, HDF, PWF, OSF y RNF salen del mismo evento ⇒ fuera de las entradas',
                      'Etiqueta inconsistente: |9 fallas sin modo y 18 modos sin falla ⇒ se reportan',
                      'Desbalance: |3,39 % de fallas',
                      'Codificación: |encabezado con BOM ⇒ leer con utf-8-sig',
                  ], size=19),
                  d.callout(s, Inches(8.4), Inches(1.9), Inches(4.4), Inches(2.8),
                            '"Nunca falla"\nacierta el 96,6 %\ny detecta 0 fallas', size=22)))

    def diseno(d, s):
        labels = ['Adquisición\nCSV UCI', 'ETL\nvalidación + IDs', 'Calidad + EDA\nmanifiesto',
                  'Partición\n60/20/20 estrat.', 'Modelos\nbase · LR · MLP', 'Umbral por costo\n(validación)',
                  'Prueba única\nmétricas', 'SQLite +\nStreamlit']
        for i, lab in enumerate(labels):
            row, col = divmod(i, 4)
            if row == 1:
                col = 3 - col
            left = Inches(0.6 + col * 3.1)
            top = Inches(1.5 + row * 1.55)
            box = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left, top, Inches(2.6), Inches(1.05))
            box.fill.solid(); box.fill.fore_color.rgb = AZUL_CLARO if i != 5 else RGBColor(0xFD, 0xEB, 0xD9)
            box.line.color.rgb = AZUL
            tf = box.text_frame; tf.word_wrap = True; tf.vertical_anchor = MSO_ANCHOR.MIDDLE
            for k, line in enumerate(lab.split('\n')):
                p = tf.paragraphs[0] if k == 0 else tf.add_paragraph()
                r = p.add_run(); r.text = line
                r.font.size = Pt(15 if k == 0 else 12); r.font.color.rgb = AZUL; r.font.bold = k == 0
                p.alignment = PP_ALIGN.CENTER
            if i in (0, 1, 2):
                d._text(s, left + Inches(2.6), top + Inches(0.25), Inches(0.5), Inches(0.5), '→', size=24, bold=True,
                        color=NARANJO, align=PP_ALIGN.CENTER)
            if i in (4, 5, 6):
                d._text(s, left - Inches(0.5), top + Inches(0.25), Inches(0.5), Inches(0.5), '←', size=24, bold=True,
                        color=NARANJO, align=PP_ALIGN.CENTER)
            if i == 3:
                d._text(s, left + Inches(1.05), top + Inches(1.0), Inches(0.5), Inches(0.5), '↓', size=24, bold=True,
                        color=NARANJO, align=PP_ALIGN.CENTER)
        d._bullets(s, L, Inches(4.75), Inches(12.2), Inches(2.0), [
            'ETL y no ELT: |10.000 filas y destino local; se valida antes de cargar',
            'Umbral: |minimiza C(τ) = c_FN·FN + c_FP·FP, con supuesto declarado c_FN = 10·c_FP (sensibilidad con 5 y 20)',
            'MLP propio: |BCE ponderada para que las pocas fallas pesen más en el gradiente',
        ], size=16)

    d.content('Diseño técnico', 'Método',
              'GIANFRANCO (60 s): El flujo va de la adquisición a la aplicación. Usamos ETL porque son '
              '10.000 filas en un destino local. Lo central es el umbral: no usamos 0,5, sino el que '
              'minimiza el costo esperado en validación. Como no tenemos costos reales, declaramos un '
              'supuesto: una falla no detectada cuesta diez inspecciones, y probamos también 5 y 20. '
              'En la red propia ponderamos la pérdida para que las fallas pesen más. El test se usa '
              'una sola vez, al final.',
              diseno)

    d.content('Validación y criterio de éxito', 'Validación',
              'CLAUDIA (50 s): Mismas particiones, escalado y métricas para todos los modelos. Umbral e '
              'hiperparámetros se eligen en validación y el test se consulta una vez. Repetimos con cinco '
              'semillas y revisamos el recall por tipo de producto y las fallas aleatorias por separado. '
              'Es éxito si el modelo supera a la regresión logística en recall sin bajar la precisión, o '
              'si logra menor costo. Si no, también es un resultado: un modelo lineal basta. Son '
              'criterios, no resultados: todavía no entrenamos nada sobre AI4I.',
              lambda d, s: (
                  d._bullets(s, L, T, Inches(6.4), Inches(5.2), [
                      'Métricas: |recall, precisión, F1, AUC-PR y matriz completa',
                      'Protocolo: |umbral e hiperparámetros en validación; test UNA vez',
                      'Variabilidad: |5 semillas, media y desviación',
                      'Sesgos: |recall por tipo L/M/H; fallas aleatorias (RNF) aparte',
                  ], size=18),
                  d.callout(s, Inches(7.4), Inches(1.6), Inches(5.4), Inches(2.6),
                            'Éxito si supera a la regresión logística en recall sin bajar la precisión, '
                            'o si logra menor costo esperado.\nSi no: un modelo lineal basta.', size=17),
                  d._text(s, Inches(7.4), Inches(4.5), Inches(5.4), Inches(1.2),
                          'Criterios, no resultados: aún no se entrena nada sobre AI4I.', size=15,
                          bold=True, color=NARANJO)))

    d.content('Factibilidad, riesgos y ética', 'Plan',
              'CLAUDIA (60 s): El plan son cuatro semanas desde la aprobación: ETL, modelos, umbral y '
              'prueba única, e integración con Streamlit. Si algo se atrasa, la prioridad es ETL, '
              'regresión logística y Streamlit. Recomendamos la opción libre, '
              'igual que en E4. El riesgo principal es que el MLP prediga siempre que no falla; lo '
              'mitigamos con la pérdida ponderada. Con unas 68 fallas en prueba las métricas son '
              'inestables, por eso usamos cinco semillas. En ética: la app muestra siempre el umbral y '
              'las fallas no detectadas, y decide el supervisor. '
              'Gracias.',
              lambda d, s: (
                  d._table(s, L, T, Inches(5.6), [
                      ['Semana', 'Etapa'],
                      ['1', 'ETL y EDA'],
                      ['2', 'Modelos y línea base'],
                      ['3', 'Umbral por costo y prueba única'],
                      ['4', 'SQLite + Streamlit y cierre'],
                  ], size=15),
                  d._bullets(s, Inches(6.6), T, Inches(6.3), Inches(5.2), [
                      'MLP predice siempre 0 ⇒ |pérdida ponderada y recall por época',
                      '≈68 fallas en prueba ⇒ |5 semillas, sin afirmar superioridad',
                      'Datos sintéticos ⇒ |no trasladar a una planta real',
                      'Ética: |la app muestra el umbral y las fallas no detectadas; decide la persona',
                      'Libre vs comercial: |se recomienda libre, como en E4',
                  ], size=16)))
    d.references([
        'AI4I 2020 Predictive Maintenance Dataset (2020). UCI Machine Learning Repository. https://doi.org/10.24432/C5HS5C (CC BY 4.0)',
        'Matzka, S. (2020). Explainable Artificial Intelligence for Predictive Maintenance Applications. AI4I 2020. doi:10.1109/AI4I49448.2020.00023',
        'He, H. y Garcia, E. A. (2009). Learning from Imbalanced Data. IEEE TKDE, 21(9), 1263–1284.',
        'Saito, T. y Rehmsmeier, M. (2015). The Precision-Recall Plot Is More Informative than the ROC Plot… PLOS ONE, 10(3).',
        'Elkan, C. (2001). The Foundations of Cost-Sensitive Learning. IJCAI, 973–978.',
        'Kaufman, S., Rosset, S., Perlich, C. y Stitelman, O. (2012). Leakage in data mining. ACM TKDD, 6(4).',
        'Lohweg, V. (2012). Banknote Authentication. UCI Machine Learning Repository. https://doi.org/10.24432/C55P57',
        'Streamlit (docs.streamlit.io) y Microsoft Learn (Azure Machine Learning, Power BI), documentación oficial.',
    ], 'CLAUDIA (10 s, solo si hay tiempo): Las referencias del anteproyecto: el dataset y su artículo, '
       'los trabajos sobre desbalance, curvas precisión-recall, umbral por costo y fuga de datos.')
    return d


if __name__ == '__main__':
    parte2().save(HERE / 'Primera_Prueba_Parte_II.pptx')
    anteproyecto().save(HERE / 'Anteproyecto.pptx')
    print('ok')
