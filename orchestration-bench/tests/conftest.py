"""One thread for numpy, set before it loads: more only take the CPUs from the boxes and from other tests."""
import os

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
