#  Creato da.....: Marco Valaguzza
#  Piattaforma...: Python 3.13 con libreria PyQt6 / QScintilla
#  Data..........: 28/07/2025 (Revisionato con toolbar trasparente e compatta)
#  Descrizione...: Classe che visualizza le differenze tra due testi

import difflib
import os
import sys

from PyQt6.QtWidgets import *
from PyQt6.QtGui import *
from PyQt6.QtCore import *
from PyQt6.Qsci import *

# Amplifico la pathname per ricercare le icone
QDir.addSearchPath(
    'icons',
    os.path.join(os.path.dirname(os.path.abspath(__file__)), 'qtdesigner', 'icons'),
)


class DiffEditor(QsciScintilla):
    """
    Sottoclasse di QsciScintilla che disegna un tratteggio diagonale sottile
    sulle righe fantasma di allineamento (padding) per distinguerle subito
    dalle righe vuote reali del documento.
    """

    def __init__(self, dark_theme: bool = True, parent=None):
        super().__init__(parent)
        self.dark_theme = dark_theme
        self.padding_rows: set[int] = set()

    def set_padding_rows(self, rows: set[int]):
        """Imposta l'insieme degli indici di riga che sono segnaposto di allineamento."""
        self.padding_rows = rows
        self.viewport().update()

    def paintEvent(self, event):
        """Esegue il rendering standard di Scintilla e sovrappone il tratteggio diagonale sulle righe fantasma."""
        super().paintEvent(event)

        if not self.padding_rows:
            return

        painter = QPainter(self.viewport())
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)

        # Colore sottile adattato al tema attivo
        if self.dark_theme:
            hatch_color = QColor(180, 180, 180, 32)
            border_color = QColor(150, 150, 150, 45)
        else:
            hatch_color = QColor(110, 110, 110, 40)
            border_color = QColor(130, 130, 130, 55)

        brush = QBrush(hatch_color, Qt.BrushStyle.BDiagPattern)
        pen = QPen(border_color, 1, Qt.PenStyle.DotLine)

        first_visible = self.SendScintilla(QsciScintilla.SCI_GETFIRSTVISIBLELINE)
        lines_on_screen = self.SendScintilla(QsciScintilla.SCI_LINESONSCREEN)
        line_height = self.SendScintilla(QsciScintilla.SCI_TEXTHEIGHT, 0)
        vw = self.viewport().width()

        for vis_offset in range(lines_on_screen + 1):
            doc_line = self.SendScintilla(QsciScintilla.SCI_DOCLINEFROMVISIBLE, first_visible + vis_offset)
            if doc_line in self.padding_rows:
                # Verifica che la riga sia effettivamente visibile (non nascosta da SCI_HIDELINES)
                if not self.SendScintilla(QsciScintilla.SCI_GETLINEVISIBLE, doc_line):
                    continue

                y = vis_offset * line_height
                rect = QRect(0, y, vw, line_height)
                painter.fillRect(rect, brush)
                painter.setPen(pen)
                painter.drawLine(0, y, vw, y)
                painter.drawLine(0, y + line_height - 1, vw, y + line_height - 1)

        painter.end()


class DiffViewer(QWidget):
    """
    Crea una finestra con due editor QScintilla affiancati per confrontare due testi,
    allineando visivamente le righe corrispondenti tramite righe segnaposto tratteggiate,
    evidenziando le differenze a livello di riga e di singolo carattere, con supporto
    alla modalità "Only differences" e barra di ricerca integrata nella toolbar.
    """

    # Costanti per Marker e Indicatori QScintilla
    MARKER_SYM_DEL = 0
    MARKER_SYM_ADD = 1
    MARKER_BG_DEL = 2
    MARKER_BG_ADD = 3
    MARKER_BG_PAD = 4

    IND_INTRA_DEL = 0
    IND_INTRA_ADD = 1
    IND_SEARCH = 2

    # Stile per le annotazioni segnaposto delle righe nascoste
    STYLE_FOLD_PLACEHOLDER = 200

    def __init__(
        self,
        dark_theme: bool,          # Se True indica che siamo in modalità tema scuro
        tabulator: int | str,      # Indica la larghezza del tabulatore
        window_pos: bool,          # Se True indica di salvare la posizione della window
        text1: str,                # Testo 1
        text2: str,                # Testo 2
        title1: str = "",          # Titolo di Testo 1
        title2: str = "",          # Titolo di Testo 2
        font: QFont = QFont("Cascadia Code", 12, QFont.Weight.Bold),
    ):
        super().__init__()

        if not title1:
            title1 = QCoreApplication.translate('diff_viewer', 'Title 1')
        if not title2:
            title2 = QCoreApplication.translate('diff_viewer', 'Title 2')

        self.dark_theme = dark_theme
        self.window_pos = window_pos
        self.diff_hunks: list[tuple[int, int, int, int]] = []
        self.current_diff: int = -1  # Parte da -1 così il primo F3 va all'indice 0
        self._is_syncing_scroll: bool = False

        # Mappa dei numeri di riga reali (None = riga fantasma di allineamento)
        self.line_num_maps: list[list[int | None]] = [[], []]

        # Stato della ricerca sincronizzata: lista di tuple (editor_idx, line, start_col, end_col)
        self.search_matches: list[tuple[int, int, int, int]] = []
        self.current_search_idx: int = -1

        # Oggetto settings per salvare la posizione della window
        self.settings = QSettings("Marco Valaguzza", "MSql_differ")
        if self.window_pos:
            geometry = self.settings.value("geometry")
            if geometry:
                self.restoreGeometry(geometry)

        # Splitter orizzontale
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        splitter.setStyleSheet("QSplitter::handle {background-color: #444; width: 2px;}")

        self.editors: list[DiffEditor] = []

        # Creazione dei due editor QScintilla con lexer separati
        for title in (title1, title2):
            container = QWidget()
            vlay = QVBoxLayout(container)
            vlay.setContentsMargins(2, 2, 2, 2)

            lbl = QLabel(title)
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            vlay.addWidget(lbl)

            ed = self._create_editor(font, int(tabulator))
            vlay.addWidget(ed)
            splitter.addWidget(container)
            self.editors.append(ed)

        # Configurazione marker visivi, indicatori intra-riga/ricerca e stile annotazioni
        self._setup_markers_and_indicators()

        # Barra superiore trasparente e compatta (altezza fissa al minimo necessario)
        toolbar = QWidget()
        toolbar.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        toolbar_layout = QHBoxLayout(toolbar)
        toolbar_layout.setContentsMargins(4, 2, 4, 2)
        toolbar_layout.setSpacing(6)

        self.btn_prev = QPushButton(
            QIcon("icons:up.png"),
            QCoreApplication.translate('diff_viewer', 'Previous Difference') + ' (F1)',
        )
        self.btn_prev.setShortcut(QKeySequence("F1"))
        self.btn_prev.clicked.connect(lambda: self.goto_diff(-1))

        self.btn_next = QPushButton(
            QIcon("icons:down.png"),
            QCoreApplication.translate('diff_viewer', 'Next Difference') + ' (F3)',
        )
        self.btn_next.setShortcut(QKeySequence("F3"))
        self.btn_next.clicked.connect(lambda: self.goto_diff(1))

        toolbar_layout.addWidget(self.btn_prev)
        toolbar_layout.addWidget(self.btn_next)

        sep1 = QFrame()
        sep1.setFrameShape(QFrame.Shape.VLine)
        sep1.setFrameShadow(QFrame.Shadow.Sunken)
        toolbar_layout.addWidget(sep1)

        # Pulsante toggle per modalità "Only differences"
        self.btn_only_diffs = QPushButton(
            QIcon("icons:not_equal.png"),
            QCoreApplication.translate('diff_viewer', 'Only differences') + ' (F4)',
        )
        self.btn_only_diffs.setCheckable(True)
        self.btn_only_diffs.setShortcut(QKeySequence("F4"))
        self.btn_only_diffs.toggled.connect(self._toggle_only_diffs)
        toolbar_layout.addWidget(self.btn_only_diffs)

        # Selettore righe adiacenti intorno alle differenze (default 0)
        lbl_ctx = QLabel('  ' + QCoreApplication.translate('diff_viewer', 'Adjacent lines:') + ' ')
        toolbar_layout.addWidget(lbl_ctx)

        self.spin_context = QSpinBox()
        self.spin_context.setRange(0, 20)
        self.spin_context.setValue(0)
        self.spin_context.setSuffix(' ' + QCoreApplication.translate('diff_viewer', 'lines'))
        self.spin_context.setToolTip(
            QCoreApplication.translate(
                'diff_viewer',
                'Number of identical lines to keep visible before and after each difference',
            )
        )
        self.spin_context.setEnabled(False)
        self.spin_context.valueChanged.connect(self._on_context_changed)
        toolbar_layout.addWidget(self.spin_context)

        sep2 = QFrame()
        sep2.setFrameShape(QFrame.Shape.VLine)
        sep2.setFrameShadow(QFrame.Shadow.Sunken)
        toolbar_layout.addWidget(sep2)

        # --- Sezione Ricerca sempre visibile direttamente nella toolbar ---
        lbl_find = QLabel('  ' + QCoreApplication.translate('diff_viewer', 'Find:') + ' ')
        toolbar_layout.addWidget(lbl_find)

        self.txt_search = QLineEdit()
        self.txt_search.setClearButtonEnabled(True)
        self.txt_search.setMinimumWidth(160)
        self.txt_search.setMaximumWidth(260)
        self.txt_search.textChanged.connect(self._perform_search)
        self.txt_search.returnPressed.connect(self._on_search_return_pressed)
        toolbar_layout.addWidget(self.txt_search)

        # Scorciatoia Ctrl+F per dare subito focus alla casella di ricerca
        self.shortcut_focus_search = QShortcut(QKeySequence("Ctrl+F"), self)
        self.shortcut_focus_search.activated.connect(self._focus_search_box)

        self.btn_search_prev = QPushButton("▲")
        self.btn_search_prev.setFixedWidth(26)
        self.btn_search_prev.setToolTip(
            QCoreApplication.translate('diff_viewer', 'Previous match (Shift+Enter)')
        )
        self.btn_search_prev.setEnabled(False)
        self.btn_search_prev.clicked.connect(lambda: self.goto_search_match(-1))
        toolbar_layout.addWidget(self.btn_search_prev)

        self.btn_search_next = QPushButton("▼")
        self.btn_search_next.setFixedWidth(26)
        self.btn_search_next.setToolTip(
            QCoreApplication.translate('diff_viewer', 'Next match (Enter)')
        )
        self.btn_search_next.setEnabled(False)
        self.btn_search_next.clicked.connect(lambda: self.goto_search_match(1))
        toolbar_layout.addWidget(self.btn_search_next)

        self.lbl_search_status = QLabel("")
        self.lbl_search_status.setContentsMargins(4, 0, 8, 0)
        toolbar_layout.addWidget(self.lbl_search_status)

        # Spaziatore + Contatore differenze a destra nella toolbar
        toolbar_layout.addStretch(1)

        self.lbl_diff_status = QLabel()
        self.lbl_diff_status.setContentsMargins(0, 0, 10, 0)
        toolbar_layout.addWidget(self.lbl_diff_status)

        # Layout principale: barra superiore fissa (0) + editor espandibili (1)
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(4, 4, 4, 4)
        main_layout.setSpacing(4)
        main_layout.addWidget(toolbar, stretch=0)
        main_layout.addWidget(splitter, stretch=1)

        # Forzo lo splitter alla metà dei due editor
        splitter.setStretchFactor(0, 5)
        splitter.setStretchFactor(1, 5)

        # Scroll sincronizzato (verticale e orizzontale reale tramite Scintilla)
        for i, ed in enumerate(self.editors):
            ed.verticalScrollBar().valueChanged.connect(
                lambda v, src=i: self._sync_scroll(src, v, horizontal=False)
            )
            ed.horizontalScrollBar().valueChanged.connect(
                lambda v, src=i: self._sync_scroll(src, v, horizontal=True)
            )
            ed.SCN_UPDATEUI.connect(
                lambda updated, src=i: self._on_scintilla_update_ui(src, updated)
            )

        # Allineamento visivo, calcolo ed evidenziazione delle differenze
        self.highlight_diff(text1, text2)

    def _focus_search_box(self):
        """Porta il focus nella casella di ricerca e precompila eventuale testo selezionato."""
        for ed in self.editors:
            if ed.hasSelectedText():
                selected = ed.selectedText().splitlines()
                if selected:
                    self.txt_search.setText(selected[0])
                break
        self.txt_search.setFocus()
        self.txt_search.selectAll()

    def keyPressEvent(self, event):
        """Pulisce la ricerca se si preme Esc mentre il focus è nella casella di ricerca."""
        if event.key() == Qt.Key.Key_Escape and self.txt_search.hasFocus():
            self.txt_search.clear()
            self.editors[0].setFocus()
            event.accept()
            return
        super().keyPressEvent(event)

    def _on_search_return_pressed(self):
        """Naviga avanti con Invio e indietro con Shift+Invio nella casella di ricerca."""
        modifiers = QApplication.keyboardModifiers()
        direction = -1 if (modifiers & Qt.KeyboardModifier.ShiftModifier) else 1
        self.goto_search_match(direction)

    def _clear_search_highlights(self):
        """Rimuove tutte le evidenziazioni di ricerca da entrambi gli editor."""
        for ed in self.editors:
            last_line = max(0, ed.lines() - 1)
            last_col = ed.lineLength(last_line)
            ed.clearIndicatorRange(0, 0, last_line, last_col, self.IND_SEARCH)

    def _perform_search(self):
        """Cerca il testo in modo case-insensitive (escludendo le righe fantasma) e salta alla prima occorrenza."""
        self._clear_search_highlights()
        self.search_matches.clear()
        self.current_search_idx = -1

        query = self.txt_search.text()
        if not query:
            self.lbl_search_status.setText("")
            self.btn_search_prev.setEnabled(False)
            self.btn_search_next.setEnabled(False)
            return

        # casefold() gestisce correttamente tutte le maiuscole/minuscole anche con caratteri accentati o Unicode
        needle = query.casefold()
        q_len = len(needle)

        # Scansione riga per riga su entrambi gli editor (0 = Left, 1 = Right)
        for side_idx, ed in enumerate(self.editors):
            total_lines = ed.lines()
            num_map = self.line_num_maps[side_idx]
            for line_idx in range(total_lines):
                # Ignora le righe fantasma inserite per allineamento
                if line_idx < len(num_map) and num_map[line_idx] is None:
                    continue

                raw_line = ed.text(line_idx)
                haystack = raw_line.casefold()
                start_pos = 0

                while True:
                    idx = haystack.find(needle, start_pos)
                    if idx == -1:
                        break

                    # In Scintilla gli indici di colonna per indicatori e selezione sono espressi in byte UTF-8
                    byte_start = len(raw_line[:idx].encode('utf-8'))
                    byte_end = len(raw_line[:idx + q_len].encode('utf-8'))

                    ed.fillIndicatorRange(line_idx, byte_start, line_idx, byte_end, self.IND_SEARCH)
                    self.search_matches.append((side_idx, line_idx, byte_start, byte_end))

                    start_pos = idx + max(1, q_len)

        has_matches = len(self.search_matches) > 0
        self.btn_search_prev.setEnabled(has_matches)
        self.btn_search_next.setEnabled(has_matches)

        if has_matches:
            self.goto_search_match(1)
        else:
            self.lbl_search_status.setText(
                QCoreApplication.translate('diff_viewer', '0 matches')
            )

    def goto_search_match(self, direction: int):
        """Seleziona e centra l'occorrenza successiva/precedente sincronizzando entrambi gli editor."""
        if not self.search_matches:
            return

        self.current_search_idx = (self.current_search_idx + direction) % len(self.search_matches)
        side_idx, line_idx, col_start, col_end = self.search_matches[self.current_search_idx]

        # Se la riga è nascosta dalla modalità "Only differences", la rendo temporaneamente visibile su entrambi i lati
        if self.btn_only_diffs.isChecked():
            for ed in self.editors:
                ed.SendScintilla(QsciScintilla.SCI_SHOWLINES, line_idx, line_idx)

        target_ed = self.editors[side_idx]
        other_ed = self.editors[1 - side_idx]

        # Deseleziono l'altro editor per evidenziare chiaramente su quale pannello si trova il match attivo
        other_ed.setSelection(0, 0, 0, 0)

        target_ed.ensureLineVisible(line_idx)
        target_ed.setSelection(line_idx, col_start, line_idx, col_end)

        # Centro anche l'editor opposto sulla stessa riga allineata
        other_line = min(line_idx, max(0, other_ed.lines() - 1))
        other_ed.ensureLineVisible(other_line)

        side_label = (
            QCoreApplication.translate('diff_viewer', 'L')
            if side_idx == 0
            else QCoreApplication.translate('diff_viewer', 'R')
        )
        self.lbl_search_status.setText(
            f"{self.current_search_idx + 1}/{len(self.search_matches)} ({side_label})"
        )

    def _create_lexer(self, font: QFont) -> QsciLexerSQL:
        """Crea un'istanza dedicata di QsciLexerSQL configurata per il tema attivo."""
        lexer = QsciLexerSQL()
        lexer.setFont(font)

        if self.dark_theme:
            lexer.setDefaultPaper(QColor('#2D2D2D'))
            lexer.setColor(QColor('white'), QsciLexerSQL.Default)
            lexer.setColor(QColor('#608B4E'), QsciLexerSQL.Comment)
            lexer.setColor(QColor('#608B4E'), QsciLexerSQL.CommentLine)
            lexer.setColor(QColor('#608B4E'), QsciLexerSQL.CommentDoc)
            lexer.setColor(QColor('#b5cea8'), QsciLexerSQL.Number)
            lexer.setColor(QColor('#00cb62'), QsciLexerSQL.Keyword)
            lexer.setColor(QColor('#00aaff'), QsciLexerSQL.DoubleQuotedString)
            lexer.setColor(QColor('#ECBB76'), QsciLexerSQL.SingleQuotedString)
            lexer.setColor(QColor('green'), QsciLexerSQL.PlusKeyword)
            lexer.setColor(QColor('green'), QsciLexerSQL.PlusPrompt)
            lexer.setColor(QColor('cyan'), QsciLexerSQL.Operator)
            lexer.setColor(QColor('#D4D4D4'), QsciLexerSQL.Identifier)
            lexer.setColor(QColor('green'), QsciLexerSQL.PlusComment)
            lexer.setColor(QColor('green'), QsciLexerSQL.CommentLineHash)
            lexer.setColor(QColor('green'), QsciLexerSQL.CommentDocKeyword)
            lexer.setColor(QColor('green'), QsciLexerSQL.CommentDocKeywordError)
            lexer.setColor(QColor('#ac98ca'), QsciLexerSQL.KeywordSet5)
            lexer.setColor(QColor('#ac98ca'), QsciLexerSQL.KeywordSet6)
            lexer.setColor(QColor('#ac98ca'), QsciLexerSQL.KeywordSet7)
            lexer.setColor(QColor('#ac98ca'), QsciLexerSQL.KeywordSet8)
            lexer.setColor(QColor('green'), QsciLexerSQL.QuotedIdentifier)
            lexer.setColor(QColor('green'), QsciLexerSQL.QuotedOperator)

        return lexer

    def _create_editor(self, font: QFont, tab_width: int) -> DiffEditor:
        """Inizializza e configura un singolo widget DiffEditor (QsciScintilla)."""
        ed = DiffEditor(dark_theme=self.dark_theme)
        ed.setLexer(self._create_lexer(font))
        ed.setFont(font)
        ed.setReadOnly(True)
        ed.setTabWidth(tab_width)
        ed.setFolding(QsciScintilla.FoldStyle.BoxedTreeFoldStyle)

        # Configurazione margini
        ed.setMarginsFont(QFont("Courier New", 9))

        # Margine 0: TextMargin per mostrare i numeri di riga originali (vuoto sulle righe fantasma)
        ed.setMarginType(0, QsciScintilla.MarginType.TextMargin)
        ed.setMarginWidth(0, '999')

        # Margine 1: Simboli + / -
        ed.setMarginType(1, QsciScintilla.MarginType.SymbolMargin)
        ed.setMarginWidth(1, '00')

        # Abilita annotazioni boxate per i segnaposto delle righe nascoste
        ed.setAnnotationDisplay(QsciScintilla.AnnotationDisplay.AnnotationBoxed)

        if self.dark_theme:
            ed.setMarginsForegroundColor(QColor('white'))
            ed.setMarginsBackgroundColor(QColor('#242424'))
            ed.setFoldMarginColors(QColor('grey'), QColor('#242424'))
            ed.setPaper(QColor('#242424'))

        return ed

    def _setup_markers_and_indicators(self):
        """Configura i simboli a margine, gli sfondi riga, gli indicatori e le annotazioni."""
        # Simboli + e -
        self.editors[0].markerDefine(QImage("icons:minus_red.png"), self.MARKER_SYM_DEL)
        self.editors[1].markerDefine(QImage("icons:plus_green.png"), self.MARKER_SYM_ADD)

        # Colori adattati al tema
        if self.dark_theme:
            bg_del = QColor(220, 50, 50, 45)
            bg_add = QColor(40, 200, 80, 45)
            bg_pad = QColor(120, 120, 120, 25)
            intra_del = QColor(240, 70, 70, 110)
            intra_add = QColor(50, 220, 90, 110)
            search_col = QColor(255, 200, 0, 120)
            ann_fg = QColor('#AAAAAA')
            ann_bg = QColor('#333333')
        else:
            bg_del = QColor(255, 180, 180, 90)
            bg_add = QColor(180, 255, 190, 90)
            bg_pad = QColor(210, 210, 210, 65)
            intra_del = QColor(255, 120, 120, 160)
            intra_add = QColor(120, 230, 140, 160)
            search_col = QColor(255, 215, 0, 160)
            ann_fg = QColor('#555555')
            ann_bg = QColor('#EFEFEF')

        # Marker di sfondo per righe rimosse, aggiunte e righe fantasma di allineamento
        self.editors[0].markerDefine(QsciScintilla.MarkerSymbol.Background, self.MARKER_BG_DEL)
        self.editors[0].setMarkerBackgroundColor(bg_del, self.MARKER_BG_DEL)

        self.editors[1].markerDefine(QsciScintilla.MarkerSymbol.Background, self.MARKER_BG_ADD)
        self.editors[1].setMarkerBackgroundColor(bg_add, self.MARKER_BG_ADD)

        for ed in self.editors:
            ed.markerDefine(QsciScintilla.MarkerSymbol.Background, self.MARKER_BG_PAD)
            ed.setMarkerBackgroundColor(bg_pad, self.MARKER_BG_PAD)

        # Indicatori per evidenziare le singole parole/caratteri modificati nella riga
        self.editors[0].indicatorDefine(QsciScintilla.IndicatorStyle.StraightBoxIndicator, self.IND_INTRA_DEL)
        self.editors[0].setIndicatorForegroundColor(intra_del, self.IND_INTRA_DEL)
        self.editors[0].setIndicatorDrawUnder(True, self.IND_INTRA_DEL)

        self.editors[1].indicatorDefine(QsciScintilla.IndicatorStyle.StraightBoxIndicator, self.IND_INTRA_ADD)
        self.editors[1].setIndicatorForegroundColor(intra_add, self.IND_INTRA_ADD)
        self.editors[1].setIndicatorDrawUnder(True, self.IND_INTRA_ADD)

        # Indicatore giallo per i risultati di ricerca e stile annotazioni
        for ed in self.editors:
            ed.indicatorDefine(QsciScintilla.IndicatorStyle.StraightBoxIndicator, self.IND_SEARCH)
            ed.setIndicatorForegroundColor(search_col, self.IND_SEARCH)
            ed.setIndicatorDrawUnder(True, self.IND_SEARCH)

            ed.SendScintilla(QsciScintilla.SCI_STYLESETFORE, self.STYLE_FOLD_PLACEHOLDER, ann_fg)
            ed.SendScintilla(QsciScintilla.SCI_STYLESETBACK, self.STYLE_FOLD_PLACEHOLDER, ann_bg)
            ed.SendScintilla(QsciScintilla.SCI_STYLESETITALIC, self.STYLE_FOLD_PLACEHOLDER, True)

    def _on_scintilla_update_ui(self, src_idx: int, updated: int):
        """Sincronizza lo scorrimento del viewport quando Scintilla aggiorna la vista."""
        if self._is_syncing_scroll:
            return
        # SC_UPDATE_H_SCROLL = 0x08, SC_UPDATE_V_SCROLL = 0x04
        if updated & 0x08:
            x_offset = self.editors[src_idx].SendScintilla(QsciScintilla.SCI_GETXOFFSET)
            self._sync_scroll(src_idx, x_offset, horizontal=True)
        if updated & 0x04:
            first_line = self.editors[src_idx].SendScintilla(QsciScintilla.SCI_GETFIRSTVISIBLELINE)
            self._sync_scroll(src_idx, first_line, horizontal=False)

    def _sync_scroll(self, src_idx: int, value: int, horizontal: bool = False):
        """
        Sincronizza lo scorrimento verticale e orizzontale forzando sia la scrollbar
        sia il viewport interno di Scintilla (SCI_SETXOFFSET / SCI_SETFIRSTVISIBLELINE).
        """
        if self._is_syncing_scroll:
            return

        self._is_syncing_scroll = True
        try:
            src_ed = self.editors[src_idx]
            x_offset = src_ed.SendScintilla(QsciScintilla.SCI_GETXOFFSET)
            first_line = src_ed.SendScintilla(QsciScintilla.SCI_GETFIRSTVISIBLELINE)

            for i, ed in enumerate(self.editors):
                if i != src_idx:
                    if horizontal:
                        ed.SendScintilla(QsciScintilla.SCI_SETXOFFSET, x_offset)
                        sb = ed.horizontalScrollBar()
                        sb.blockSignals(True)
                        sb.setValue(value)
                        sb.blockSignals(False)
                    else:
                        ed.SendScintilla(QsciScintilla.SCI_SETFIRSTVISIBLELINE, first_line)
                        sb = ed.verticalScrollBar()
                        sb.blockSignals(True)
                        sb.setValue(value)
                        sb.blockSignals(False)
        finally:
            self._is_syncing_scroll = False

    def _populate_line_numbers(self):
        """Popola il margine sinistro con i numeri di riga reali (lasciando vuote le righe fantasma)."""
        max_orig = max(
            max((n for n in self.line_num_maps[0] if n is not None), default=1),
            max((n for n in self.line_num_maps[1] if n is not None), default=1),
        )
        digits = len(str(max_orig)) + 1

        for side_idx, ed in enumerate(self.editors):
            ed.setMarginWidth(0, '9' * digits)
            for row, orig_num in enumerate(self.line_num_maps[side_idx]):
                if orig_num is not None:
                    ed.setMarginText(row, str(orig_num).rjust(digits - 1), 0)
                else:
                    ed.setMarginText(row, "", 0)

    def highlight_diff(self, t1: str, t2: str):
        """
        Costruisce due versioni visivamente allineate dei testi inserendo righe fantasma
        tratteggiate nei blocchi asimmetrici, così le righe identiche risultano sullo stesso piano.
        """
        lines1 = t1.splitlines()
        lines2 = t2.splitlines()
        matcher = difflib.SequenceMatcher(None, lines1, lines2)

        aligned1: list[str] = []
        aligned2: list[str] = []
        map1: list[int | None] = []
        map2: list[int | None] = []
        pad_rows1: set[int] = set()
        pad_rows2: set[int] = set()

        # Eventi da applicare dopo aver popolato gli editor
        markers_to_add: list[tuple[int, int, int]] = []          # (side_idx, aligned_row, marker_id)
        intraline_to_add: list[tuple[int, str, int, str]] = []     # (row1, str1, row2, str2)

        self.diff_hunks.clear()

        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag == 'equal':
                for k in range(i2 - i1):
                    aligned1.append(lines1[i1 + k])
                    map1.append(i1 + k + 1)
                    aligned2.append(lines2[j1 + k])
                    map2.append(j1 + k + 1)
            else:
                len1 = i2 - i1
                len2 = j2 - j1
                block_len = max(len1, len2)
                start_row = len(aligned1)
                end_row = start_row + block_len

                # Entrambi gli editor condividono ora esattamente le stesse coordinate di riga
                self.diff_hunks.append((start_row, end_row, start_row, end_row))

                for k in range(block_len):
                    curr_row = start_row + k

                    # Lato 0 (Sinistra)
                    if k < len1:
                        aligned1.append(lines1[i1 + k])
                        map1.append(i1 + k + 1)
                        markers_to_add.append((0, curr_row, self.MARKER_SYM_DEL))
                        markers_to_add.append((0, curr_row, self.MARKER_BG_DEL))
                    else:
                        aligned1.append("")
                        map1.append(None)
                        pad_rows1.add(curr_row)
                        markers_to_add.append((0, curr_row, self.MARKER_BG_PAD))

                    # Lato 1 (Destra)
                    if k < len2:
                        aligned2.append(lines2[j1 + k])
                        map2.append(j1 + k + 1)
                        markers_to_add.append((1, curr_row, self.MARKER_SYM_ADD))
                        markers_to_add.append((1, curr_row, self.MARKER_BG_ADD))
                    else:
                        aligned2.append("")
                        map2.append(None)
                        pad_rows2.add(curr_row)
                        markers_to_add.append((1, curr_row, self.MARKER_BG_PAD))

                    # Evidenziazione intra-riga quando entrambe le righe esistono nel blocco replace
                    if tag == 'replace' and k < len1 and k < len2:
                        intraline_to_add.append((curr_row, lines1[i1 + k], curr_row, lines2[j1 + k]))

        self.line_num_maps = [map1, map2]

        # Carico i testi allineati negli editor e comunico le righe fantasma per il tratteggio
        self.editors[0].setText("\n".join(aligned1))
        self.editors[1].setText("\n".join(aligned2))
        self.editors[0].set_padding_rows(pad_rows1)
        self.editors[1].set_padding_rows(pad_rows2)

        # Popolo i numeri di riga originali nel margine
        self._populate_line_numbers()

        # Applico marker e indicatori intra-riga
        for side_idx, row, marker_id in markers_to_add:
            self.editors[side_idx].markerAdd(row, marker_id)

        for r1, s1, r2, s2 in intraline_to_add:
            self._highlight_intraline(r1, s1, r2, s2)

        self._update_diff_status()

    def _highlight_intraline(self, row1: int, str1: str, row2: int, str2: str):
        """Evidenzia solo i caratteri effettivamente cambiati tra due righe corrispondenti."""
        char_matcher = difflib.SequenceMatcher(None, str1, str2)
        for tag, c1_start, c1_end, c2_start, c2_end in char_matcher.get_opcodes():
            if tag in ('delete', 'replace') and c1_end > c1_start:
                self.editors[0].fillIndicatorRange(
                    row1, c1_start, row1, c1_end, self.IND_INTRA_DEL
                )
            if tag in ('insert', 'replace') and c2_end > c2_start:
                self.editors[1].fillIndicatorRange(
                    row2, c2_start, row2, c2_end, self.IND_INTRA_ADD
                )

    def _toggle_only_diffs(self, checked: bool):
        """Attiva o disattiva la modalità Only differences nascondendo le righe uguali."""
        self.spin_context.setEnabled(checked)
        if checked:
            self._apply_only_diffs_filter(self.spin_context.value())
        else:
            self._show_all_lines()

    def _on_context_changed(self, context_lines: int):
        """Aggiorna le righe visibili quando cambia il numero di righe adiacenti."""
        if self.btn_only_diffs.isChecked():
            self._apply_only_diffs_filter(context_lines)

    def _show_all_lines(self):
        """Ripristina la visibilità di tutte le righe e rimuove i segnaposto."""
        for ed in self.editors:
            ed.clearAnnotations()
            total_lines = ed.lines()
            if total_lines > 0:
                ed.SendScintilla(QsciScintilla.SCI_SHOWLINES, 0, total_lines - 1)

    def _apply_only_diffs_filter(self, context_lines: int):
        """
        Nasconde le righe identiche tramite SCI_HIDELINES lasciando visibili
        solo i blocchi di differenza più `context_lines` righe prima e dopo,
        inserendo un segnaposto visivo dove il codice viene compresso.
        """
        for side_idx, ed in enumerate(self.editors):
            ed.clearAnnotations()
            total_lines = ed.lines()
            if total_lines == 0:
                continue

            # Prima rendo visibili tutte le righe per resettare lo stato precedente
            ed.SendScintilla(QsciScintilla.SCI_SHOWLINES, 0, total_lines - 1)

            if not self.diff_hunks:
                continue

            visible = [False] * total_lines
            # Nota: in Scintilla la riga 0 non può essere nascosta tramite SCI_HIDELINES
            visible[0] = True

            for i1, i2, j1, j2 in self.diff_hunks:
                start = i1 if side_idx == 0 else j1
                end = i2 if side_idx == 0 else j2

                ctx_start = max(0, start - context_lines)
                ctx_end = min(total_lines, end + context_lines)
                for r in range(ctx_start, ctx_end):
                    visible[r] = True

            # Raggruppo gli intervalli contigui di righe da nascondere e aggiungo il segnaposto
            hide_start = None
            for r in range(1, total_lines):
                if not visible[r] and hide_start is None:
                    hide_start = r
                elif visible[r] and hide_start is not None:
                    self._hide_block_with_placeholder(ed, hide_start, r - 1)
                    hide_start = None

            if hide_start is not None:
                self._hide_block_with_placeholder(ed, hide_start, total_lines - 1)

    def _hide_block_with_placeholder(self, ed: QsciScintilla, start_line: int, end_line: int):
        """Nasconde l'intervallo [start_line, end_line] e mostra un'annotazione sulla riga precedente."""
        ed.SendScintilla(QsciScintilla.SCI_HIDELINES, start_line, end_line)
        hidden_count = end_line - start_line + 1
        anchor_line = max(0, start_line - 1)
        if hidden_count == 1:
            label = QCoreApplication.translate('diff_viewer', '⋯ 1 identical line hidden ⋯')
        else:
            label = QCoreApplication.translate('diff_viewer', '⋯ %d identical lines hidden ⋯') % hidden_count
        ed.annotate(anchor_line, label, self.STYLE_FOLD_PLACEHOLDER)

    def _update_diff_status(self):
        """Aggiorna l'etichetta del contatore differenze e abilita/disabilita i tasti."""
        total = len(self.diff_hunks)
        has_diffs = total > 0

        self.btn_prev.setEnabled(has_diffs)
        self.btn_next.setEnabled(has_diffs)
        self.btn_only_diffs.setEnabled(has_diffs)

        if not has_diffs:
            self.lbl_diff_status.setText(
                QCoreApplication.translate('diff_viewer', 'Texts are identical')
            )
        elif self.current_diff < 0:
            self.lbl_diff_status.setText(
                QCoreApplication.translate('diff_viewer', '%d differences found') % total
            )
        else:
            self.lbl_diff_status.setText(
                QCoreApplication.translate('diff_viewer', 'Difference %d of %d') % (self.current_diff + 1, total)
            )

    def goto_diff(self, direction: int):
        """Sposta entrambi gli editor sul blocco di differenza successivo o precedente."""
        if not self.diff_hunks:
            return

        self.current_diff = (self.current_diff + direction) % len(self.diff_hunks)
        i1, i2, j1, j2 = self.diff_hunks[self.current_diff]

        # Posiziona l'editor di sinistra
        target_line_0 = min(i1, max(0, self.editors[0].lines() - 1))
        self.editors[0].setCursorPosition(target_line_0, 0)
        self.editors[0].ensureLineVisible(target_line_0)
        if i2 > i1 and self.line_num_maps[0][i1] is not None:
            self.editors[0].setSelection(i1, 0, i1, self.editors[0].lineLength(i1))
        else:
            self.editors[0].setSelection(target_line_0, 0, target_line_0, 0)

        # Posiziona l'editor di destra
        target_line_1 = min(j1, max(0, self.editors[1].lines() - 1))
        self.editors[1].setCursorPosition(target_line_1, 0)
        self.editors[1].ensureLineVisible(target_line_1)
        if j2 > j1 and self.line_num_maps[1][j1] is not None:
            self.editors[1].setSelection(j1, 0, j1, self.editors[1].lineLength(j1))
        else:
            self.editors[1].setSelection(target_line_1, 0, target_line_1, 0)

        self._update_diff_status()

    def closeEvent(self, event):
        """Salva la geometria della finestra alla chiusura."""
        if self.window_pos:
            self.settings.setValue("geometry", self.saveGeometry())
        super().closeEvent(event)


# Alias per retrocompatibilità con eventuali importazioni esistenti
classDiffViewer = DiffViewer


# ----------------------------------------
# TEST APPLICAZIONE
# ----------------------------------------
if __name__ == "__main__":
    app = QApplication(sys.argv)

    sql1 = """SELECT 1 FROM dual;

SELECT 2 FROM dual;
SELECT * FROM clienti WHERE paese = 'IT';
UPDATE clienti SET attivo = 1 WHERE id = 5;
SELECT nome, cognome FROM utenti;"""

    sql2 = """-- Riga aggiunta in testa 1
-- Riga aggiunta in testa 2
-- Riga aggiunta in testa 3
SELECT 1 FROM dual;

SELECT 2 FROM dual;
SELECT * FROM clienti WHERE paese = 'FR';
UPDATE clienti SET attivo = 0 WHERE id = 5;
SELECT nome, cognome FROM utenti;
-- Riga aggiunta in coda"""

    viewer = DiffViewer(
        dark_theme=True,
        tabulator=2,
        window_pos=True,
        text1=sql1,
        text2=sql2,
        title1="Source Text",
        title2="Modified Text",
    )

    viewer.show()
    sys.exit(app.exec())
