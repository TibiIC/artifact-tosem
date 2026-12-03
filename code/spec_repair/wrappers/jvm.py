"""
Single source of truth for starting/stopping the JVM shared by every module
that resolves Java classes via jpype (spectra_toolbox.py, controller_shield.py).

JPype only allows one JVM per process, and its classpath is fixed at the
first startJVM() call - so every jar any Java-backed module needs must be
known here before that call happens. Importing this module is enough:
starting the JVM is a side effect of the import, guarded so re-imports are
no-ops, matching jpype's own recommended idempotent-startup pattern.
"""
import atexit
import os
import tempfile
import threading

import jpype
import jpype.imports

import platform
import zipfile

from spec_repair.config import (CUDD_NATIVE_DIR, PATH_TO_JVM, PATH_TO_TOOLBOX,
                                PATH_TO_CLI, PATH_TO_SHIELD)


def ensure_cudd_native() -> str:
    """
    Unpack CUDD's native library from the Spectra jars, returning its directory.

    Spectra's default BDD backend is CUDD, which is native and grows
    dynamically; the pure-Java alternative (`--jtlv`) has a fixed node table, so
    a large specification can sit in garbage collection and never finish.

    `libcudd.so` is shipped *inside* the jars, not on `java.library.path`, so
    without this step loading it fails with `NullPointerException: Cannot load
    from int array because "attrSizes" is null`. Extracting it needs no root.

    Returns "" on macOS: the jars ship `libcudd.so` and `cudd.dll` and no
    `.dylib`, so there is nothing to extract and JTLV is the only option there.
    """
    if platform.system() == "Darwin":
        return ""
    member = "cudd.dll" if platform.system() == "Windows" else "libcudd.so"
    target = os.path.join(CUDD_NATIVE_DIR, member)
    if os.path.isfile(target):
        return CUDD_NATIVE_DIR
    try:
        os.makedirs(CUDD_NATIVE_DIR, exist_ok=True)
        with zipfile.ZipFile(PATH_TO_CLI) as jar, jar.open(member) as src:
            with open(target, "wb") as out:
                out.write(src.read())
        os.chmod(target, 0o755)
        return CUDD_NATIVE_DIR
    except (OSError, KeyError):
        # A read-only tools directory or a jar without the native: JTLV still
        # works, so this must not stop the JVM from starting.
        return ""


def _error_file_arg() -> str:
    """
    Put the JVM's fatal-error log somewhere findable, one file per process.

    The default is `hs_err_pid%p.log` in the working directory, which is not
    always written (a directory the run cannot write, or a crash too early to
    open it). Naming it explicitly, next to the Spectra call log, means a crash
    leaves a record even when the process dies with its stdout buffer unflushed.
    """
    directory = os.environ.get("SPEC_REPAIR_SPECTRA_CALL_LOG_DIR", "").strip() or tempfile.gettempdir()
    try:
        os.makedirs(directory, exist_ok=True)
    except OSError:
        return ""
    return f"-XX:ErrorFile={os.path.join(directory, 'hs_err_pid%p.log')}"


if not jpype.isJVMStarted():
    _native_dir = ensure_cudd_native()
    _jvm_args = ["-ea", "--enable-native-access=ALL-UNNAMED"]
    # `SPEC_REPAIR_JVM_HEAP=48g` raises the maximum heap. Unset, the JVM takes
    # its default of a quarter of RAM, which is too little for ColorSort:
    # synthesis exhausts the heap, and `_synthesise_or_reject` turns the
    # OutOfMemoryError into SpecificationNotVerifiableException, so the search
    # skips the candidate as "cannot verify".
    #
    # Only the Java heap: CUDD's BDD tables are native and not bounded by it.
    _heap = os.environ.get("SPEC_REPAIR_JVM_HEAP", "").strip()
    if _heap:
        _jvm_args.append(f"-Xmx{_heap}")
    _error_file = _error_file_arg()
    if _error_file:
        _jvm_args.append(_error_file)
    if _native_dir:
        _jvm_args.append(f"-Djava.library.path={_native_dir}")
    jpype.startJVM(
        *_jvm_args,
        jvmpath=PATH_TO_JVM,
        classpath=[PATH_TO_TOOLBOX, PATH_TO_CLI, PATH_TO_SHIELD],
        convertStrings=False,
    )
    print("JVM started successfully")


def jvm_heap_mb() -> dict:
    """The heap figures `PERFMEM` ends with (see spec_repair.util.perf), in MB."""
    if not jpype.isJVMStarted():
        return {}
    management = jpype.JPackage("java").lang.management
    pools = [p for p in management.ManagementFactory.getMemoryPoolMXBeans()
             if p.getType() == management.MemoryType.HEAP]
    old = [p for p in pools if "Old" in str(p.getName()) or "Tenured" in str(p.getName())]
    mb = lambda used: int(used) / 2 ** 20
    return {"jvm_heap_peak_mb": mb(sum(int(p.getPeakUsage().getUsed()) for p in pools)),
            "jvm_old_peak_mb": mb(sum(int(p.getPeakUsage().getUsed()) for p in old)) if old else None,
            "jvm_heap_max_mb": mb(jpype.java.lang.Runtime.getRuntime().maxMemory())}



def _shutdown_jvm() -> None:
    if not jpype.isJVMStarted():
        return
    perf.freeze_memory_probes()

    def force_exit():
        print("Shutdown taking too long, forcing exit.")
        os._exit(1)

    print("Shutting down JVM...")
    timer = threading.Timer(10, force_exit)
    timer.start()
    jpype.shutdownJVM()
    print("JVM shutdown initiated...")
    timer.cancel()
    print("JVM shutdown complete.")


atexit.register(_shutdown_jvm)

# Imported only now that the JVM is running: perf installs its SIGTERM handler at
# import, and a JVM started after that replaces it, so a search ended at its hour
# would print no PERFMEM.
from spec_repair.util import perf  # noqa: E402

perf.register_memory_probe(jvm_heap_mb)
