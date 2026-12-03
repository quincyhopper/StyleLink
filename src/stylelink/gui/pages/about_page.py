from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGroupBox, QLabel, QVBoxLayout, QWidget

from stylelink.gui.state import AppState


class AboutPage(QWidget):
    """About page containing credit and contact info."""

    def __init__(self, state: AppState, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.state = state
        self.setStyleSheet("QLabel, QGroupBox, QPushButton { font-size: 14pt; }")
        self._build_ui()

    def _build_ui(self) -> None:
        """Build the page."""
        layout = QVBoxLayout(self)

        about_box = QGroupBox("About")
        about_layout = QVBoxLayout(about_box)
        about_text = QLabel(
            "StyleLink was created by Nicholas Quincy Hopper as part of a project entitled __Profiling Anonymous Offenders Using Linguistics and AI__, directed by Dr Andrea Nini.\n\n"
            "This project was funded by [M-PACE](https://mpace.co.uk).\n\n"
        )
        about_text.setTextFormat(Qt.TextFormat.MarkdownText)
        about_text.setOpenExternalLinks(True)
        about_text.setWordWrap(True)
        about_layout.addWidget(about_text)

        contact_box = QGroupBox("Contact information")
        contact_layout = QVBoxLayout(contact_box)
        contact_text = QLabel(
            "Nicholas Quincy Hopper  \n"
            "quincy.hopper@manchester.ac.uk  \n"
            "Department of Linguistics and English Language  \n"
            "University of Manchester  \n"
            "&nbsp;  \n"
            "Andrea Nini  \n"
            "andrea.nini@manchester.ac.uk  \n"
            "Department of Linguistics and English Language  \n"
            "University of Manchester  \n"
            "&nbsp;  \n"
            "For more information about our research, visit the [Forensic Language Analysis Lab](https://www.humanities.manchester.ac.uk/connect/business-engagement/consultancy/forensic-language-analysis-lab/)."
        )
        contact_text.setTextFormat(Qt.TextFormat.MarkdownText)
        contact_text.setWordWrap(True)
        contact_text.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
        contact_text.setOpenExternalLinks(True)
        contact_layout.addWidget(contact_text)

        layout.addWidget(about_box)
        layout.addWidget(contact_box)
        layout.addStretch()
        layout.setSpacing(16)
        layout.setContentsMargins(20, 20, 20, 20)
