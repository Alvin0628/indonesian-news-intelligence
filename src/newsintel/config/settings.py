from pathlib import Path
import yaml
from pydantic import BaseModel, Field
class Paths(BaseModel):
    data: Path = Path('data')
    runs: Path = Path('experiments/runs')
    artifacts: Path = Path('artifacts')
class Settings(BaseModel):
    seed: int = Field(42, ge=0)
    deterministic: bool = False
    log_level: str = 'INFO'
    paths: Paths = Field(default_factory=Paths)
def load_settings(root: Path, override: Path | None = None):
    data = yaml.safe_load((root/'configs/base.yaml').read_text())
    if override:
        extra = yaml.safe_load((root/override).read_text()) or {}
        for k,v in extra.items():
            if isinstance(v,dict) and isinstance(data.get(k),dict): data[k].update(v)
            else: data[k]=v
    settings=Settings.model_validate(data)
    for k in ('data','runs','artifacts'):
        setattr(settings.paths,k,root/getattr(settings.paths,k))
    return settings
