import asyncio

from PySide6.QtCore import QThread, Signal


class AsyncJob(QThread):
    result = Signal(str, object)
    failed = Signal(str, str)

    def __init__(self, turn, operation, error_message="The operation failed. Try again."):
        super().__init__()
        self.turn = turn
        self.operation = operation
        self.error_message = error_message

    def run(self):
        try:
            value = asyncio.run(self.operation())
            self.turn.check()
            self.result.emit(self.turn.turn_id, value)
        except InterruptedError:
            pass
        except TimeoutError:
            self.failed.emit(self.turn.turn_id, "This step timed out. Try again.")
        except Exception as exc:
            from app.adapters.vision.openai_provider import ProviderError

            self.failed.emit(
                self.turn.turn_id,
                str(exc) if isinstance(exc, ProviderError) else self.error_message,
            )
        finally:
            self.operation = None
