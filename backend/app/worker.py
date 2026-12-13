"""Worker deteksi anomali: `python -m app.worker` (polling `analysis_jobs`, satu worker; D-13).

`--once` memproses job yang ada lalu keluar (berguna untuk demo dan cron).
"""
import argparse
import logging
import time

from app import config
from app.db import SessionLocal
from app.ml.model import DetectionModel
from app.services import detection

log = logging.getLogger("coldchain.worker")


class _ModelCache:
    """Muat sekali saat berhasil; bila gagal, coba lagi pada job berikutnya."""

    def __init__(self, path: str):
        self.path = path
        self._model: DetectionModel | None = None

    def __call__(self) -> DetectionModel:
        if self._model is None:
            self._model = DetectionModel.load(self.path)
            log.info("model %s dimuat dari %s", self._model.version, self.path)
        return self._model


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true", help="proses job yang ada lalu keluar")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    get_model = _ModelCache(config.MODEL_PATH)
    while True:
        try:
            with SessionLocal() as session:
                detection.drain(session, get_model)
        except Exception:  # database sementara tidak tersedia, dsb.: worker tetap hidup
            log.exception("putaran worker gagal")
        if args.once:
            return
        time.sleep(config.WORKER_POLL_SECONDS)


if __name__ == "__main__":
    main()
