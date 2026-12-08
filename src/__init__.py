import os

# DataLoader worker'ları ayrı süreçlerdir; her biri çok iş parçacıklı BLAS açarsa bellek tükenir (Windows).
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")
