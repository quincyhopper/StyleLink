from __future__ import annotations

from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt, Slot
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from stylelink.core.project import Project
from stylelink.gui.state import PROJECT_DIR, AppState
from stylelink.utils.file import preview_file, read_file


class NewProjectDialog(QDialog):
    """Dialog for importing a new project."""

    def __init__(self, state: AppState, add_to_active: bool = False) -> None:
        """Initialise new project dialog.

        Args:
            state: the app state.
            add_to_active: if True, add new file to existing project.
        """
        super().__init__()
        self.setWindowTitle("New Project")
        self.state = state
        self.add_to_active = add_to_active
        self.build_ui()

    def build_ui(self) -> None:
        """Build the apperance of this dialog."""
        # Set the main layout for the dialog
        layout = QVBoxLayout(self)
        self.setMinimumSize(600, 400)

        # Form layout will hold Project Name and Import fields
        form = QFormLayout()
        layout.addLayout(form)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)  # use full width

        # Project name
        if not self.add_to_active:
            self.project_name = QLineEdit()
            self.project_name.setPlaceholderText("Choose a name for the new project")
            self.project_name.textChanged.connect(self.validate_form)
            form.addRow("New project name:", self.project_name)

        # Importing
        file_row = QHBoxLayout()
        self.file_name = QLineEdit()
        self.file_name.setReadOnly(True)
        self.file_name.setPlaceholderText("Select a .csv, .tsv, or .xlsx dataset file to import...")
        file_row.addWidget(self.file_name)

        # Button for importing a file
        choose_file_btn = QPushButton("Choose file")
        choose_file_btn.clicked.connect(self.on_choose_file_btn)
        file_row.addWidget(choose_file_btn)
        form.addRow("Import:", file_row)  # Add everything to form

        # Column mapping (shown if "author" or "text" is missing from imported file)
        self.mapping_box = QWidget()

        mapping_vlayout = QVBoxLayout(self.mapping_box)  # Layout to hold the warning label and the selection combos
        mapping_vlayout.setContentsMargins(0, 0, 0, 0)
        column_warning = QLabel(
            "It looks like this file is missing an 'author' or 'text' column. Please select columns to convert:"
        )
        column_warning.setStyleSheet("color: #d32f2f;")
        mapping_vlayout.addWidget(column_warning)

        map_layout = QHBoxLayout()  # Holds the selection combos
        map_layout.setContentsMargins(0, 0, 0, 0)
        self.author_combo = QComboBox()
        self.text_combo = QComboBox()
        self.author_combo.currentTextChanged.connect(self.validate_form)
        self.text_combo.currentTextChanged.connect(self.validate_form)
        map_layout.addWidget(QLabel("Author column:"))
        map_layout.addWidget(self.author_combo, stretch=1)
        map_layout.addWidget(QLabel("Text column:"))
        map_layout.addWidget(self.text_combo, stretch=1)
        mapping_vlayout.addLayout(map_layout)

        self.mapping_box.hide()
        layout.addWidget(self.mapping_box)

        # Add a separation line in betwen the form and the file preview
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setFrameShadow(QFrame.Shadow.Sunken)
        layout.addWidget(line)

        # File preview
        self.preview_widget = ImportPreviewWidget()
        self.preview_widget.hide()
        layout.addWidget(self.preview_widget, stretch=1)

        # Last two "Cancel" and "Create Project" buttons
        final_btn_layout = QHBoxLayout()

        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.on_cancel_btn_clicked)

        self.create_btn = QPushButton()
        if self.add_to_active:
            self.create_btn.setText("Add file to project")
        else:
            self.create_btn.setText("Create project")
        self.create_btn.clicked.connect(self.on_create_btn_clicked)
        self.create_btn.setProperty("primary", True)
        self.create_btn.setEnabled(False)

        final_btn_layout.addWidget(cancel_btn)
        final_btn_layout.addWidget(self.create_btn)
        layout.addLayout(final_btn_layout)

    def validate_form(self) -> None:
        """Enable Create Project button only when project name and file are valid."""
        has_name = self.add_to_active or bool(self.project_name.text().strip())
        has_file = bool(self.file_name.text().strip())
        cols_different = self.text_combo.currentText() != self.author_combo.currentText()

        self.create_btn.setEnabled(has_name and has_file and cols_different)

    @Slot()
    def on_choose_file_btn(self) -> None:
        """Go the file selector and import the file."""
        file_str, _ = QFileDialog.getOpenFileName(
            parent=self, caption="Select file to import", filter="Tabular Files (*.xlsx *.csv *.tsv)"
        )

        if file_str:
            path = Path(file_str)

            # Assemble preview
            preview = preview_file(path)
            self.preview_widget.set_preview(preview)
            self.preview_widget.show()

            # Update forms with selected file
            self.file_name.setText(str(path))

            # Display column mapping if necessary
            _, cols = preview
            for combo, target in ((self.author_combo, "author"), (self.text_combo, "text")):
                combo.clear()
                combo.addItems(cols)
                if target in cols:
                    combo.setCurrentText(target)

            missing = any(c not in cols for c in ("author", "text"))
            self.mapping_box.setVisible(missing)

            self.validate_form()

    @Slot()
    def on_cancel_btn_clicked(self) -> None:
        """Close the dialog."""
        self.close()

    @Slot()
    def on_create_btn_clicked(self) -> None:
        """Create new project given the inputs."""
        source_file = Path(self.file_name.text())

        author_col = self.author_combo.currentText()
        text_col = self.text_combo.currentText()

        def mapped_rows():
            for row in read_file(source_file):
                if author_col != "author":
                    row["author"] = row.pop(author_col)
                if text_col != "text":
                    row["text"] = row.pop(text_col)

                yield row

        if self.add_to_active and self.state.active_project:
            project = self.state.active_project
            project.database.docs_table.add(mapped_rows())
            self.state.project_changed.emit(project)
        else:
            project_dir = PROJECT_DIR / self.project_name.text().strip()
            project = Project.create(project_dir=project_dir)
            project.database.docs_table.add(mapped_rows())
            self.state.open_project(project_dir=project_dir)

        # Close the dialog box successfully
        self.accept()


class ImportPreviewWidget(QWidget):
    """Class for parsing a file preview into a tabular display widget."""

    def __init__(self, preview: tuple[list[dict[str, Any]], list[str]] | None = None):
        super().__init__()

        self.preview = preview
        self.build_ui()

        if preview is not None:
            self.set_preview(preview)

    def build_ui(self):
        """Build preview table."""
        layout = QVBoxLayout(self)

        self.table = QTableWidget()
        self.table.setAlternatingRowColors(True)

        # Fix the column width
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(0, 150)
        self.table.setColumnWidth(1, 200)

        # Preview needs to be able to expand once it is revealed
        self.table.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )

        layout.addWidget(self.table)

    def set_preview(self, preview: tuple[list[dict[str, Any]], list[str]]) -> None:
        """Populate table."""
        rows, cols = preview

        self.table.setColumnCount(len(cols))
        self.table.setRowCount(len(rows))
        self.table.setHorizontalHeaderLabels(cols)

        # For truncating text
        metrics = QFontMetrics(self.table.font())
        mode = Qt.TextElideMode.ElideRight

        for row_idx, row in enumerate(rows):
            for col_idx, col in enumerate(cols):
                value = str(row.get(col, ""))

                # Truncate long text
                item = QTableWidgetItem(metrics.elidedText(value, mode, 180))
                item.setToolTip(value)  # This preserves the original text
                self.table.setItem(row_idx, col_idx, item)

        self.preview = preview
