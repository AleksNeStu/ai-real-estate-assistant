"""Application identity and the paths of the working tree."""

import os
from pathlib import Path

from pydantic import BaseModel, Field


class CoreFields(BaseModel):
    # Application
    app_title: str = "AI Real Estate Assistant - Modern"
    app_icon: str = "🏠"
    version: str = "1.0.0"
    environment: str = Field(default_factory=lambda: os.getenv("ENVIRONMENT", "development"))

    # Paths
    data_dir: Path = Field(default_factory=lambda: Path("./data"))
    # The catalogue store. The path is relative to the working directory of
    # the process, and a launcher that runs the backend from the repository
    # root needs an absolute path of its own - CHROMA_DIR names it.
    chroma_dir: Path = Field(
        default_factory=lambda: Path(os.getenv("CHROMA_DIR", "./chroma_db")).expanduser()
    )
    assets_dir: Path = Field(default_factory=lambda: Path("./assets"))
    # The directory the files an operator hands the deployment are kept in.
    # A source may only read a file of this directory: the config of a source
    # is written by a person, and the path in it names a file of the machine.
    uploads_dir: Path = Field(default_factory=lambda: Path("./uploads"))
