import multiprocessing
from threading import BoundedSemaphore

from app.analysis.parser import AnalysisFailure

SLOTS = BoundedSemaphore(2)
TIMEOUT_SECONDS = 5


def _worker(connection, sql):
    try:
        from app.analysis.service import analyze

        connection.send({"result": analyze(sql).model_dump()})
    except AnalysisFailure as error:
        connection.send({"error": {"code": error.code, "message": error.message}})
    except Exception:
        # Do not echo or log submitted text, parser tracebacks or internal paths.
        connection.send(
            {
                "error": {
                    "code": "analysis_failed",
                    "message": "This SQL could not be analyzed safely.",
                }
            }
        )
    finally:
        connection.close()


def run_analysis(sql: str) -> dict:
    if not SLOTS.acquire(blocking=False):
        raise AnalysisFailure("busy", "Two analyses are already running. Please retry shortly.")
    process = None
    receiver = sender = None
    try:
        context = multiprocessing.get_context("spawn")
        receiver, sender = context.Pipe(duplex=False)
        process = context.Process(target=_worker, args=(sender, sql), daemon=True)
        process.start()
        sender.close()
        if not receiver.poll(TIMEOUT_SECONDS):
            raise AnalysisFailure("timeout", "Analysis exceeded the five-second time limit.")
        payload = receiver.recv()
        if "error" in payload:
            raise AnalysisFailure(**payload["error"])
        return payload["result"]
    except (EOFError, OSError) as error:
        raise AnalysisFailure(
            "analysis_failed", "The analysis worker ended unexpectedly."
        ) from error
    finally:
        if process is not None and process.pid is not None:
            if process.is_alive():
                process.terminate()
            process.join(timeout=1)
            if process.is_alive():
                process.kill()
                process.join(timeout=1)
            process.close()
        if receiver is not None:
            receiver.close()
        if sender is not None:
            sender.close()
        SLOTS.release()
