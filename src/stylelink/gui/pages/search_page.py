from __future__ import annotations

import csv

from PySide6.QtCore import Qt, Slot
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMessageBox,
    QPushButton,
    QSplitter,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from stylelink.core.project import Project
from stylelink.core.search import MODES_MAP, BaseResult, CentroidSearchResult, run_search
from stylelink.embedding.calibrator import CALIBRATORS
from stylelink.gui.state import AppState
from stylelink.gui.widgets.filter_table import SqlFilterTable

# This flag will remove the Search Items and Comparison Items from the Search page, as well as removing the exclude_self
# option (this will just default to exclude_self if query_table == target_table). This allows us to simplify the app
# for the very first users without completely removing these features from the code.
ADVANCED_SEARCH = False

# Colours for colour-coding the results according to the strength of the evidence
VERBAL_COLOURS = [
    ("Extremely strong", QColor("#f4a6a6")),
    ("Very strong", QColor("#f7be9c")),
    ("Strong", QColor("#fad696")),
    ("Moderate", QColor("#fceaa0")),
    ("Weak", QColor("#e6f2a8")),
    ("Very weak", QColor("#d4f0c0")),
    ("Evidence is inconclusive", QColor("#c8ecd0")),
]

# Legend of colours displayed when you hover over the verbal cell
VERBAL_LEGEND = (
    "<b>Evidence Strength</b>"
    "<table cellspacing='3'>"
    + "".join(
        f"<tr>"
        f"<td style='background-color:{c.name()}; border:1px solid #888;' width='14'>&nbsp;</td>"
        f"<td style='padding-left:4px;'>{label}</td>"
        f"</tr>"
        for label, c in VERBAL_COLOURS
    )
    + "</table>"
)


def _verbal_colour(verbal: str) -> QColor | None:
    """Colour-code the verbal cell.

    Returns:
        The colour of the cell.
    """
    for prefix, colour in VERBAL_COLOURS:
        if verbal.startswith(prefix):
            return colour
    return None


class SearchPage(QWidget):
    """Page for performing vector searches.

    Workflow:
        - Step 1: Define queries.
        - Step 2: Optionally restrict the search space.
        - Step 3: Observe result and optionally export

    Search modes:
        - Document to Document
        - Document to Centroid
        - Centroid to Centroid
    """

    def __init__(self, state: AppState, parent: QWidget) -> None:
        super().__init__(parent)
        self.state = state
        self._build_ui()

        # Update the filter tables on initialisation or if project is changed
        self.state.project_changed.connect(self._on_project_changed)
        self._on_project_changed(self.state.active_project)

    def _build_ui(self) -> None:
        """Build the layout of the search page."""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(10)

        # This row will hold everything to set parameters for the search (mode, k, exclude self, etc)
        param_row = QHBoxLayout()
        param_row.setSpacing(10)

        # Title of the mode selector
        mode_label = QLabel("Search mode: ")
        mode_label.setStyleSheet("font-weight: bold;")
        param_row.addWidget(mode_label)

        # This is where the user actually selects the search mdoe
        self.mode_combo = QComboBox()
        self.mode_combo.setMinimumWidth(260)
        for mode in ("Author-to-Author", "Document-to-Document", "Document-to-Author"):
            self.mode_combo.addItem(mode)

        # Make any changes related to changing the search mode
        self.mode_combo.currentTextChanged.connect(self._on_mode_changed)
        param_row.addWidget(self.mode_combo)

        self.exclude_checkbox = QCheckBox("Exclude query author")
        self.exclude_checkbox.setChecked(True)  # Prototype version: doc2doc starts ticked
        self.exclude_checkbox.setToolTip("If this is checked, the query author won't appear in the results.")
        param_row.addWidget(self.exclude_checkbox)

        # Disable exclude_self for prototype version
        self.exclude_checkbox.setVisible(ADVANCED_SEARCH)

        # Selector for calibration model
        cal_label = QLabel("Text type: ")
        cal_label.setStyleSheet("font-weight: bold;")
        param_row.addWidget(cal_label)
        self.calibrator_combo = QComboBox()
        self.calibrator_combo.addItems(list(CALIBRATORS.keys()))
        param_row.addWidget(self.calibrator_combo)

        param_row.addStretch(1)

        search_btn = QPushButton("Search")
        search_btn.clicked.connect(self._on_search_btn_clicked)
        param_row.addWidget(search_btn)

        layout.addLayout(param_row)

        # Now we need the query definition and optional search restriction. This will be two tabs that the user follows in linear order:
        # they define a query and then move on to search restriction. This stage will be optional, so they can just click
        # "Search" from this point and they will be directed to the results page.

        # This will hold the two tabs
        self.steps_tab = QTabWidget()

        # Initialise the table based whatever is in the mode selector (auth2auth by default)
        init_query_table, init_target_table = MODES_MAP[self.mode_combo.currentText()]
        self.query_table = SqlFilterTable(table=init_query_table, parent=self)
        self.target_table = SqlFilterTable(table=init_target_table, parent=self)

        self.steps_tab.addTab(self.query_table, "Search Items")
        self.steps_tab.addTab(self.target_table, "Comparison Items")
        self.steps_tab.addTab(self._build_results_tab(), "Results")

        # Prototype version: steps tabs are removed
        self.steps_tab.setTabVisible(0, ADVANCED_SEARCH)
        self.steps_tab.setTabVisible(1, ADVANCED_SEARCH)
        if not ADVANCED_SEARCH:
            self.steps_tab.tabBar().hide()

        layout.addWidget(self.steps_tab)

    def _build_results_tab(self) -> QStackedWidget:
        """Build results tab with an empty placeholder and the results widget.

        Returns:
            QStackedWidget containing "Please run..." message or the actual results.
        """
        # If no search has been run, we just display some text advising the user to do a search. Otherwise, we display
        # the results.
        self.results_stack = QStackedWidget()

        self.empty_results_label = QLabel("Please run a search to view results.")
        self.empty_results_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.results_widget = SearchResultsWidget(self.state, self.results_stack)

        self.results_stack.addWidget(self.empty_results_label)
        self.results_stack.addWidget(self.results_widget)

        return self.results_stack

    @Slot(object)
    def _on_project_changed(self, project: Project | None) -> None:
        """Attach the active project's database to the filter tables."""
        db = project.database if project is not None else None
        self.query_table.set_database(db)
        self.target_table.set_database(db)
        self.results_stack.setCurrentWidget(self.empty_results_label)

    @Slot(str)
    def _on_mode_changed(self, mode: str) -> None:
        """Update tables to select centroids or documents."""
        query_table, target_table = MODES_MAP[mode]
        self.query_table.set_table(query_table)
        self.target_table.set_table(target_table)

        # Prototype version: Exclude self is automatically checked unless Document-to-Author
        self.exclude_checkbox.setChecked(query_table == target_table)

    @Slot()
    def _on_search_btn_clicked(self) -> None:
        query_ids = self.query_table.get_effective_ids()
        target_ids = self.target_table.get_effective_ids()

        if not self.state.active_project or not self.state.active_project.is_synced:
            QMessageBox.warning(
                self,
                "Cannot run search",
                "Not all documents/authors have Style Marks. Please run Create Style Marks on the Home Page first.",
            )
            return
        if not query_ids:
            QMessageBox.warning(
                self,
                "Cannot run search",
                "No search items selected. Please select at least one in the Search Items tab.",
            )
            return
        if not target_ids:
            QMessageBox.warning(
                self,
                "Cannot run search",
                "No comparison items selected. Please select at least one in the Comparison Items tab.",
            )
            return

        try:
            final_results, query_labels = run_search(
                project=self.state.active_project,
                mode=self.mode_combo.currentText(),
                query_ids=query_ids,
                target_ids=target_ids,
                k=None,  # k-selection has been removed, but we keep as an argument to maintain future functionality
                exclude_self=self.exclude_checkbox.isChecked(),
                calibrator_name=self.calibrator_combo.currentText(),
            )
            self.results_widget.populate_results(query_labels, final_results)
        except (ValueError, KeyError, RuntimeError) as err:
            QMessageBox.warning(self, "Cannot run search", str(err))
            return
        self.steps_tab.setCurrentWidget(self.results_stack)
        self.results_stack.setCurrentWidget(self.results_widget)


class SearchResultsWidget(QWidget):
    """Widget for displaying the search results.

    Each query text is displayed in a clickable list on the left.
    For each query text, the k results are shown in the central results box
    """

    PAGE_SIZE = 200

    def __init__(self, state: AppState, parent: QWidget | None = None):
        super().__init__(parent)
        self.state = state
        self._results: list[list[BaseResult]] = []  # List for every query, k sublists
        self._shown_count = 0
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        splitter = QSplitter(Qt.Orientation.Horizontal, self)

        def _pane(title: str, widget: QWidget) -> QGroupBox:
            """Helper function for grouping a pane with a title on top."""  # ruff:ignore[docstring-missing-returns]
            box = QGroupBox(title)
            QVBoxLayout(box).addWidget(widget)
            return box

        # Left query list
        self.query_list = QListWidget()
        self.query_list.currentRowChanged.connect(self._on_query_selected)
        splitter.addWidget(_pane("Searched items", self.query_list))

        # Middle matches table
        self.matches_table = QTableWidget()
        self.matches_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)  # Allow user to select rows
        self.matches_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)  # Immutable table
        self.matches_table.horizontalHeader().setStretchLastSection(True)
        self.matches_table.currentCellChanged.connect(self._on_match_selected)

        self.show_more_btn = QPushButton("Show More")
        self.show_more_btn.setVisible(False)
        self.show_more_btn.clicked.connect(self._append_next_page)

        matches_box = QGroupBox("Closest matches")
        matches_layout = QVBoxLayout(matches_box)
        matches_layout.addWidget(self.matches_table)
        matches_layout.addWidget(self.show_more_btn)
        splitter.addWidget(matches_box)

        # Right match inspector
        self.inspector = QTextEdit()
        self.inspector.setReadOnly(True)
        splitter.addWidget(_pane("Match details", self.inspector))

        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 4)
        splitter.setStretchFactor(2, 2)
        layout.addWidget(splitter)

        # Button for exporting to csv
        top_bar = QHBoxLayout()
        top_bar.addStretch()
        export_btn = QPushButton("Export to CSV...")
        export_btn.clicked.connect(self._on_export_btn_clicked)
        top_bar.addWidget(export_btn)
        layout.addLayout(top_bar)

    def populate_results(self, query_labels: list[str], results: list[list[BaseResult]]) -> None:
        """Fill the results widget with the results, sorted by top LLR descending."""
        paired = sorted(
            zip(query_labels, results),
            key=lambda pair: pair[1][0].llr if pair[1] and pair[1][0].llr is not None else float("-inf"),
            reverse=True,
        )
        sorted_labels = [label for label, _ in paired]
        self._results = [matches for _, matches in paired]

        self.query_list.clear()
        self.query_list.addItems(sorted_labels)
        if sorted_labels:
            self.query_list.setCurrentRow(0)

    @Slot(int)
    def _on_query_selected(self, query_idx: int) -> None:
        # Clear middle and right
        self.matches_table.clear()
        self.matches_table.setRowCount(0)
        self.inspector.clear()
        self._shown_count = 0
        self.show_more_btn.setVisible(False)
        if query_idx < 0 or query_idx >= len(self._results):
            return

        matches = self._results[query_idx]  # Access sublist full of k results
        if not matches:
            return

        headers = matches[0].HEADERS
        self.matches_table.setColumnCount(len(headers))
        self.matches_table.setHorizontalHeaderLabels(headers)

        self._append_next_page()
        self.matches_table.selectRow(0)

        self.matches_table.resizeColumnsToContents()
        for col in range(self.matches_table.columnCount()):
            if self.matches_table.columnWidth(col) > 300:
                self.matches_table.setColumnWidth(col, 300)

    @Slot()
    def _append_next_page(self) -> None:
        query_idx = self.query_list.currentRow()
        if not (0 <= query_idx < len(self._results)):
            return

        matches = self._results[query_idx]
        start = self._shown_count
        end = min(start + self.PAGE_SIZE, len(matches))

        self.matches_table.setRowCount(end)
        verbal_col = matches[0].HEADERS.index("Verbal")
        for row_idx in range(start, end):
            for col_idx, val in enumerate(matches[row_idx].to_table_row()):
                item = QTableWidgetItem(val)
                if col_idx == verbal_col:
                    item.setToolTip(VERBAL_LEGEND)
                    colour = _verbal_colour(val)
                    if colour is not None:
                        item.setBackground(colour)
                        item.setForeground(QColor("#111111"))
                self.matches_table.setItem(row_idx, col_idx, item)

        self._shown_count = end
        remaining = len(matches) - end
        self.show_more_btn.setVisible(remaining > 0)
        if remaining > 0:
            self.show_more_btn.setText(f"Show More ({end} / {len(matches)} shown)")

    @Slot(int)
    def _on_match_selected(self, row_idx: int, *_) -> None:
        query_idx = self.query_list.currentRow()
        if not (0 <= query_idx < len(self._results) and 0 <= row_idx < len(self._results[query_idx])):
            return

        match = self._results[query_idx][row_idx]
        if isinstance(match, CentroidSearchResult) and self.state.active_project:
            texts = [
                r["text"]
                for r in self.state.active_project.database.conn.execute(
                    "SELECT text FROM documents WHERE author = ? LIMIT 5", (match.author,)
                )
            ]
            self.inspector.setText(match.to_inspector_text(texts))
        else:
            self.inspector.setText(match.to_inspector_text())

    @Slot()
    def _on_export_btn_clicked(self) -> None:
        if not any(self._results):
            return

        file_str, _ = QFileDialog.getSaveFileName(self, "Export Search Results", "results.csv", "CSV Files (*csv)")

        if not file_str:
            return

        rows = []
        for q_idx, matches in enumerate(self._results):
            query_label = self.query_list.item(q_idx).text()
            for match in matches:
                d = match.to_dict()
                meta = d.pop("metadata", {})
                rows.append({"query": query_label, **d, **meta})

        fieldnames = list(dict.fromkeys(k for r in rows for k in r))

        with open(file_str, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)
