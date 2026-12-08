import json
from importlib.resources import files

TOKENS = json.loads(files("app.ui").joinpath("tokens.json").read_text())


def stylesheet():
    c = TOKENS
    return f"""
    QWidget {{ background: {c["bg"]}; color: {c["text"]};
      font-family: Inter, Cantarell, Ubuntu; font-size: 15px; }}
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
