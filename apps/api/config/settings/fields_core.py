"""Application identity and the paths of the working tree."""

import os
from pathlib import Path

from pydantic import BaseModel, Field

from config.state import state_dir, state_path


class CoreFields(BaseModel):
    # Application
    app_title: str = "PropVector AI Demo - Modern"
    app_icon: str = "🏠"
    version: str = "1.0.0"
    environment: str = Field(default_factory=lambda: os.getenv("ENVIRONMENT", "development"))

    # Paths. APP_STATE_DIR is the directory of everything the application
    # writes; a path below has a place of its own only where a variable names it.
    app_state_dir: Path = Field(default_factory=state_dir)
    data_dir: Path = Field(default_factory=lambda: state_path("data"))
    # The catalogue store. A launcher that runs the backend from the repository
    # root needs a path of its own - CHROMA_DIR names it.
    chroma_dir: Path = Field(default_factory=lambda: state_path("chroma_db", env="CHROMA_DIR"))
    assets_dir: Path = Field(default_factory=lambda: state_path("assets"))
    # The directory the files an operator hands the deployment are kept in.
    # A source may only read a file of this directory: the config of a source
    # is written by a person, and the path in it names a file of the machine.
    uploads_dir: Path = Field(default_factory=lambda: state_path("uploads"))
