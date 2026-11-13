# Roadmap

## Future features

1. Typography & Density Configuration Layer. A full separation into independent
   TOML layers (`[typography]`, `[density]`) and dynamic RTL icon mirroring.

3. ToolButton Menu Indicators (MenuButtonPopup / InstantPopup)

In preview.py, you showcase a QToolButton with MenuButtonPopup.
In template.qss, QToolButton (lines 1326–1375) has no rules for QToolButton[popupMode="1"] (MenuButtonPopup), QToolButton[popupMode="2"] (InstantPopup), QToolButton::menu-button, QToolButton::menu-arrow, or QToolButton::menu-indicator. Without these, the dropdown arrow uses the unstyled native arrow and can overlap the button text.

4. LineEdit Clear Button & Action Buttons

In preview.py, password_edit.setClearButtonEnabled(True) embeds an internal QToolButton (#qt_edit_clearbutton) inside the QLineEdit.
Because generic QToolButton has min-height: 18px; padding: 5px 14px; and hover borders (lines 1326–1338), QLineEdit QToolButton inherits the bulky toolbar button padding/border on hover unless reset with QLineEdit QToolButton { border: none; padding: 0px; min-height: 0px; background: transparent; }.

5. Semantic Variants for QProgressBar and QLineEdit

You already have a great [variant="success" | "warning" | "danger" | "error"] pattern for QLabel, QLCDNumber, and QPushButton.
Extending [variant="success" | "warning" | "danger"] to:
QProgressBar::chunk (for resource meters, temperatures, or laser power thresholds)
QLineEdit / QSpinBox / QComboBox (changing border color on validation error/warning/success) would make the variant system consistent across all inputs and indicators.
