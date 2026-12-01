"""Light-theme QSS stylesheet and color palette for Smart Attendance System."""

PALETTE = {
    "navy": "#1B365D",
    "navy_dark": "#132744",
    "royal": "#2563EB",
    "royal_hover": "#1D4ED8",
    "bg": "#F4F6F9",
    "card": "#FFFFFF",
    "border": "#DCE2EA",
    "text": "#1E293B",
    "muted": "#64748B",
    "success": "#16A34A",
    "success_bg": "#DCFCE7",
    "warning": "#D97706",
    "warning_bg": "#FEF3C7",
    "error": "#DC2626",
    "error_bg": "#FEE2E2",
}

LIGHT_STYLESHEET = """
QMainWindow, QDialog, QWidget {
    background-color: #F4F6F9;
    color: #1E293B;
    font-family: "Segoe UI", "Calibri", sans-serif;
    font-size: 13px;
}

QFrame#TopHeader {
    background-color: #FFFFFF;
    border-bottom: 1px solid #DCE2EA;
}

QFrame#Sidebar {
    background-color: #1B365D;
    border-right: 1px solid #132744;
}

QPushButton#SidebarNavBtn {
    background-color: transparent;
    color: #E2E8F0;
    border: none;
    border-radius: 6px;
    padding: 10px 14px;
    text-align: left;
    font-size: 13px;
    font-weight: 500;
}

QPushButton#SidebarNavBtn:hover {
    background-color: rgba(255, 255, 255, 0.12);
    color: #FFFFFF;
}

QPushButton#SidebarNavBtn[active="true"] {
    background-color: #2563EB;
    color: #FFFFFF;
    font-weight: 600;
}

QFrame#Card, QGroupBox {
    background-color: #FFFFFF;
    border: 1px solid #DCE2EA;
    border-radius: 8px;
}

QGroupBox {
    margin-top: 10px;
    padding-top: 14px;
    font-weight: 600;
    color: #1B365D;
}

QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
    background-color: #FFFFFF;
}

QLabel#PageTitle {
    font-size: 20px;
    font-weight: 700;
    color: #1B365D;
    background: transparent;
}

QLabel#PageSubtitle {
    font-size: 12px;
    color: #64748B;
    background: transparent;
}

QLabel#SectionTitle {
    font-size: 14px;
    font-weight: 600;
    color: #1B365D;
    background: transparent;
}

QLineEdit, QComboBox, QDateEdit, QSpinBox, QDoubleSpinBox {
    background-color: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 6px 10px;
    min-height: 22px;
    color: #1E293B;
}

QLineEdit:focus, QComboBox:focus, QDateEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus {
    border: 1.5px solid #2563EB;
}

QComboBox::drop-down {
    border: none;
    width: 24px;
}

QPushButton {
    background-color: #2563EB;
    color: #FFFFFF;
    border: none;
    border-radius: 6px;
    padding: 8px 16px;
    font-weight: 600;
}

QPushButton:hover {
    background-color: #1D4ED8;
}

QPushButton:disabled {
    background-color: #94A3B8;
    color: #F8FAFC;
}

QPushButton#SecondaryBtn {
    background-color: #FFFFFF;
    color: #1B365D;
    border: 1px solid #CBD5E1;
}

QPushButton#SecondaryBtn:hover {
    background-color: #F1F5F9;
}

QPushButton#SuccessBtn {
    background-color: #16A34A;
    color: #FFFFFF;
}

QPushButton#SuccessBtn:hover {
    background-color: #15803D;
}

QPushButton#DangerBtn {
    background-color: #DC2626;
    color: #FFFFFF;
}

QPushButton#DangerBtn:hover {
    background-color: #B91C1C;
}

QPushButton#WarningBtn {
    background-color: #D97706;
    color: #FFFFFF;
}

QPushButton#WarningBtn:hover {
    background-color: #B45309;
}

QTableWidget {
    background-color: #FFFFFF;
    alternate-background-color: #F8FAFC;
    border: 1px solid #DCE2EA;
    border-radius: 6px;
    gridline-color: #E2E8F0;
    selection-background-color: #DBEAFE;
    selection-color: #1E293B;
}

QHeaderView::section {
    background-color: #1B365D;
    color: #FFFFFF;
    padding: 8px 10px;
    border: none;
    font-weight: 600;
    font-size: 12px;
}

QTabWidget::pane {
    border: 1px solid #DCE2EA;
    border-radius: 6px;
    background-color: #FFFFFF;
}

QTabBar::tab {
    background-color: #E2E8F0;
    color: #334155;
    padding: 8px 18px;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    margin-right: 4px;
    font-weight: 600;
}

QTabBar::tab:selected {
    background-color: #1B365D;
    color: #FFFFFF;
}

QProgressBar {
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    background-color: #E2E8F0;
    text-align: center;
    height: 20px;
    font-weight: 600;
}

QProgressBar::chunk {
    background-color: #16A34A;
    border-radius: 5px;
}
"""
