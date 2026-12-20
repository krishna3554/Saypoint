import json
from importlib.resources import files

TOKENS = json.loads(files("app.ui").joinpath("tokens.json").read_text())


def stylesheet():
    c = dict(TOKENS)
    c.update(
        {
            "bg": "#F6F5F2",
            "bg-deep": "#EFEEE9",
            "surface": "#FFFFFF",
            "text": "#242421",
            "text-muted": "#686862",
            "line": "#D8D7D0",
            "primary": "#DDD9FA",
            "cyan": "#6254B8",
            "yellow": "#80600C",
        }
    )
    return f"""
    QWidget {{ background: {c["bg"]}; color: {c["text"]};
      font-family: Inter, Cantarell, Ubuntu; font-size: 15px; }}
    QWidget#assistantCard {{ background: #FCFCFA; border: 1px solid #DEDDD7;
      border-radius: 22px; }}
    QTextBrowser {{ background: #FFFFFF; border: 1px solid #DEDDD7;
      border-radius: 14px; padding: 16px; selection-background-color: #DDD9FA; }}
    QComboBox {{ min-height: 40px; border: 1px solid #D8D7D0; padding: 0 10px; }}
    QPushButton:hover {{ background: #E9E6F5; }}
    QLabel {{ background: transparent; }}
    QLabel#muted {{ color: {c["text-muted"]}; }}
    QLabel#heading {{ font-size: 30px; font-weight: 700; }}
    QLabel#state {{ color: {c["yellow"]}; font-weight: 600; }}
    QFrame#pill, QFrame#card {{ background: {c["surface"]};
      border: 1px solid {c["line"]}; border-radius: 20px; }}
    QPushButton {{ min-height: 44px; padding: 0 20px; border-radius: 12px;
      border: 1px solid {c["line"]}; background: {c["surface"]}; }}
    QPushButton#primary {{ background: {c["primary"]}; border: none; font-weight: 600; }}
    QPushButton:focus, QLineEdit:focus {{ border: 3px solid {c["cyan"]}; }}
    QPushButton:disabled {{ color: {c["text-muted"]}; background: {c["bg-deep"]}; }}
    QLineEdit {{ min-height: 48px; padding: 0 16px; border: 1px solid {c["line"]};
      border-radius: 12px; background: {c["bg-deep"]}; }}
    QListWidget {{ background: {c["bg-deep"]}; border: none; padding: 12px; }}
    QListWidget::item {{ min-height: 44px; padding: 0 12px; border-radius: 12px; }}
    QListWidget::item:selected {{ background: {c["primary"]}; }}
    QCheckBox {{ spacing: 12px; min-height: 44px; }}
    """
