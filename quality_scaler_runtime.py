"""Small, Tk-free runtime primitives for responsive UI and in-memory video pipelines."""

from collections import OrderedDict
from contextlib import contextmanager
from concurrent.futures import Future
from multiprocessing import Pipe as multiprocessing_Pipe, Process as multiprocessing_Process
import os
import tempfile
from queue import Empty, Queue
from threading import Event as thread_Event, Semaphore, Thread
from typing import Any, Callable, Iterable, Iterator


@contextmanager
def atomic_destination(path):
    """Publish a complete file, preserving the old destination on failure."""
    descriptor, temporary = tempfile.mkstemp(prefix=".qualityscaler-", suffix=".tmp",
                                            dir=os.path.dirname(os.path.abspath(path)))
    os.close(descriptor)
    try:
        yield temporary
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


class BackgroundJobs:
    """Bounded daemon workers; results are consumed by the owning UI thread.

    A stuck third-party decoder cannot prevent application shutdown. Pending
    work is cancelled on close; running work must never access Tk objects.
    """

    def __init__(self, workers=2, capacity=8):
        self._queue = Queue(maxsize=capacity)
        self._closed = False
        for index in range(workers):
            Thread(target=self._run, name=f"media-reader-{index}", daemon=True).start()

    def submit(self, function, *args):
        if self._closed:
            raise RuntimeError("Background jobs are closed")
        future = Future()
        self._queue.put_nowait((future, function, args))
        return future

    def _run(self):
        while not self._closed:
            try:
                future, function, args = self._queue.get(timeout=0.2)
            except Empty:
                continue
            if not future.set_running_or_notify_cancel():
                continue
            try:
                future.set_result(function(*args))
            except BaseException as error:
                future.set_exception(error)

    def close(self):
        self._closed = True
        while True:
            try:
                future, _, _ = self._queue.get_nowait()
                future.cancel()
            except Empty:
                break


class FileLRU(OrderedDict):
    """One version per path, with bounded entries and O(1) invalidation."""

    def __init__(self, limit=256):
        super().__init__()
        self.limit = limit
        self._paths = {}

    def __getitem__(self, key):
        value = super().__getitem__(key)
        self.move_to_end(key)
        return value

    def __setitem__(self, key, value):
        previous = self._paths.get(key[0])
        if previous is not None and previous != key:
            self.pop(previous, None)
        super().__setitem__(key, value)
        self.move_to_end(key)
        self._paths[key[0]] = key
        while len(self) > self.limit:
            old_key, _ = self.popitem(last=False)
            if self._paths.get(old_key[0]) == old_key:
                self._paths.pop(old_key[0], None)

    def clear(self):
        super().clear()
        self._paths.clear()

    def drop_stale(self, path, key):
        previous = self._paths.get(path)
        if previous is not None and previous != key:
            self.pop(previous, None)
            self._paths.pop(path, None)


class WorkerFailure:
    """Carries a worker's exception across a queue or a pipe."""

    def __init__(self, exception: Exception) -> None:
        self.exception = exception


def process_in_order(
        stages:        list[list[Callable[[Any], Any]]],
        items:         Iterable[Any],
        max_in_flight: int,
        should_stop:   Callable[[], bool],
        ) -> Iterator[Any]:
    """Passes items through stages of worker threads and yields results in input order."""

    free_slots  = Semaphore(max(1, max_in_flight))
    abort_event = thread_Event()

    # queues[s] feeds stage s; the last one collects (index, result | WorkerFailure) and (None, total).
    queues = [Queue() for _ in range(len(stages) + 1)]
    finished_q = queues[-1]

    def acquire_slot() -> bool:
        while not abort_event.is_set():
            if free_slots.acquire(timeout=0.1):
                return True
        return False

    def read_items() -> None:
        index = 0
        try:
            iterator = iter(items)
            while True:
                if not acquire_slot():
                    return
                try:
                    item = next(iterator)
                except StopIteration:
                    free_slots.release()
                    break
                queues[0].put((index, item))
                index += 1
            finished_q.put((None, index))
        except Exception as exception:
            finished_q.put((index, WorkerFailure(exception)))

    def work(process: Callable[[Any], Any], source_q: Queue, target_q: Queue) -> None:
        while not abort_event.is_set():
            try:
                index, value = source_q.get(timeout=0.1)
            except Empty:
                continue

            try:
                result = process(value)
            except Exception as exception:
                finished_q.put((index, WorkerFailure(exception)))
                return
            target_q.put((index, result))

    threads = [Thread(target=read_items, daemon=True)]
    for stage_index, stage_workers in enumerate(stages):
        for process in stage_workers:
            threads.append(Thread(target=work, args=(process, queues[stage_index], queues[stage_index + 1]), daemon=True))
    for thread in threads:
        thread.start()

    try:
        ready_results = {}
        next_index    = 0
        total_items   = None

        while total_items is None or next_index < total_items:
            if should_stop():
                return

            try:
                index, value = finished_q.get(timeout=0.1)
            except Empty:
                continue

            if isinstance(value, WorkerFailure):
                raise value.exception
            if index is None:
                total_items = value
                continue

            ready_results[index] = value
            while next_index in ready_results:
                yield ready_results.pop(next_index)
                free_slots.release()
                next_index += 1

    finally:
        abort_event.set()
        for thread in threads:
            thread.join(timeout=30)


def worker_process_main(connection: Any, factory: Callable[..., Any], factory_arguments: dict, method_name: str) -> None:
    """DirectML is not thread-safe in one process, so each extra AI worker runs in a child process."""
    try:
        from cv2 import setNumThreads as opencv_setNumThreads
        opencv_setNumThreads(1)
    except Exception:
        pass
    method = getattr(factory(**factory_arguments), method_name)

    while True:
        try:
            call_arguments = connection.recv()
        except (EOFError, OSError):
            return

        if call_arguments is None:
            return
        try:
            result = method(*call_arguments)
        except Exception as exception:
            result = WorkerFailure(RuntimeError(str(exception)))

        try:
            connection.send(result)
        except OSError:
            return


class WorkerProcess:
    """Runs `factory(**factory_arguments).<method_name>(...)` in a child process.

    Uses daemon=False because orchestrator/batch workers may themselves run in
    child processes, and Python forbids daemonic processes from spawning children.
    """

    def __init__(self, factory: Callable[..., Any], factory_arguments: dict, method_name: str = "AI_orchestration") -> None:
        self.connection, child_connection = multiprocessing_Pipe()
        self.process = multiprocessing_Process(
            target=worker_process_main,
            args=(child_connection, factory, factory_arguments, method_name),
            daemon=False,
        )
        self.process.start()
        child_connection.close()

    def __call__(self, *call_arguments: Any) -> Any:
        try:
            self.connection.send(call_arguments)
            result = self.connection.recv()
        except (EOFError, OSError) as exception:
            raise RuntimeError("A worker process stopped unexpectedly") from exception

        if isinstance(result, WorkerFailure):
            raise result.exception
        return result

    def close(self) -> None:
        try:
            self.connection.send(None)
        except (OSError, ValueError):
            pass
        self.process.join(timeout=10)
        if self.process.is_alive():
            self.process.kill()
            self.process.join(timeout=5)
        try:
            self.connection.close()
        except OSError:
            pass
