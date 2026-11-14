# Roadmap

## Future features

1. Typography & Density Configuration Layer. A full separation into independent
   TOML layers (`[typography]`, `[density]`) and dynamic RTL icon mirroring.

1. Semantic Variants for QProgressBar and QLineEdit

  You already have a great [variant="success" | "warning" | "danger" | "error"]
  pattern for QLabel, QLCDNumber, and QPushButton.
  Extending [variant="success" | "warning" | "danger"] to:
  QProgressBar::chunk (for resource meters, temperatures, or laser power thresholds)
  QLineEdit / QSpinBox / QComboBox (changing border color on validation error/
  warning/success) would make the variant system consistent across all inputs
  and indicators.
