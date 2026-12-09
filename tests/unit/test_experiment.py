import json

from newsintel.config import Settings
from newsintel.utils.experiment import create_run, save_metrics
from newsintel.utils.logging import make_logger


def test_run(tmp_path):
    settings = Settings(paths={"data": tmp_path / "data", "runs": tmp_path / "runs",
                               "artifacts": tmp_path / "artifacts"})
    run, artifact = create_run("smoke", settings, tmp_path)
    assert artifact.is_dir()
    assert (run / "config.yaml").is_file()
    assert json.loads((run / "metadata.json").read_text())["dataset_version"] is None
    save_metrics(run, {"smoke": 1})
    assert json.loads((run / "metrics.json").read_text()) == {"smoke": 1}
    logger = make_logger(run.name, run / "run.log")
    logger.info("smoke")
    assert "smoke" in (run / "run.log").read_text()
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()
