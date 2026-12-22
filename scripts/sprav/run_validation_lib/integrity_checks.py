"""
The cross-cutting checks of the SPRAV orchestrator.

Data integrity across the data stores, and the rollback readiness of the
deployment.
"""

from __future__ import annotations


class IntegrityChecks:
    """Checks that cut across the roles."""

    @staticmethod
    def _module_present(package_dir, stem: str) -> bool:
        """
        Say whether a module is there, as a file or as a package.

        The models and the schemas are packages now; a check that looks for
        the old file names alone would report them missing.
        """
        return (package_dir / stem).is_dir() or (package_dir / f"{stem}.py").is_file()

    def check_data_integrity(self) -> tuple[bool, list[str], list[str]]:
        """
        Check data integrity across data stores.

        Returns:
            Tuple of (success, evidence_list, defect_list)
        """
        self._log("Running Data Integrity checks...")

        evidence: list[str] = []
        defects: list[str] = []
        all_ok = True

        # 1. ChromaDB collection check
        self._log("  Checking ChromaDB collections...")
        vector_dir = self.root_dir / "apps" / "api" / "vector_store"
        if vector_dir.exists():
            evidence.append("Vector store directory exists")
            # Check if data loader exists
            data_dir = self.root_dir / "apps" / "api" / "data"
            if data_dir.exists():
                evidence.append("Data loader directory exists")
            else:
                defects.append("Data loader directory missing")
                all_ok = False
        else:
            evidence.append("Vector store: SKIPPED (not initialized)")

        # 2. SQLAlchemy models consistency
        self._log("  Checking database models...")
        db_dir = self.root_dir / "apps" / "api" / "db"
        # The models and the schemas are packages now, so the module file and
        # the package directory are the same thing to this check.
        models_exist = self._module_present(db_dir, "models")
        schemas_exist = self._module_present(db_dir, "schemas")
        if models_exist and schemas_exist:
            evidence.append("Database models and schemas exist")
        else:
            defects.append("Database models or schemas file missing")
            all_ok = False

        # 3. Alembic migrations directory
        self._log("  Checking Alembic migrations...")
        alembic_dir = self.root_dir / "apps" / "api" / "migrations"
        if alembic_dir.exists():
            versions_dir = alembic_dir / "versions"
            if versions_dir.exists():
                migration_files = list(versions_dir.glob("*.py"))
                migration_count = len(
                    [f for f in migration_files if not f.name.startswith("__")]
                )
                evidence.append(f"Alembic migrations: {migration_count} found")
            else:
                defects.append("Alembic versions directory missing")
                all_ok = False
        else:
            defects.append("Alembic directory missing")
            all_ok = False

        return all_ok, evidence, defects

    def check_rollback_readiness(self) -> tuple[bool, list[str], list[str]]:
        """
        Check rollback readiness of the deployment.

        Returns:
            Tuple of (success, evidence_list, defect_list)
        """
        self._log("Running Rollback Readiness checks...")

        evidence: list[str] = []
        defects: list[str] = []
        all_ok = True

        # 1. Alembic downgrade paths
        self._log("  Checking Alembic downgrade paths...")
        alembic_dir = self.root_dir / "apps" / "api" / "migrations" / "versions"
        if alembic_dir.exists():
            migration_files = list(alembic_dir.glob("*.py"))
            downgrade_ok = True
            for mf in migration_files:
                if mf.name.startswith("__"):
                    continue
                content = mf.read_text(encoding="utf-8", errors="ignore")
                if "downgrade" not in content.lower():
                    downgrade_ok = False
                    defects.append(f"Migration {mf.name} missing downgrade path")
            if downgrade_ok:
                evidence.append(
                    f"All {len(migration_files)} migrations have downgrade paths"
                )
            else:
                all_ok = False
        else:
            evidence.append("Alembic migrations: SKIPPED")

        # 2. Docker compose file exists for deployment
        self._log("  Checking Docker deployment config...")
        compose_file = self.root_dir / "deploy" / "compose" / "docker-compose.yml"
        if compose_file.exists():
            evidence.append("Docker Compose deployment config exists")
        else:
            evidence.append("Docker Compose: SKIPPED (no deploy config)")

        # 3. Environment config versioned
        self._log("  Checking environment config...")
        env_example = self.root_dir / ".env.example"
        if env_example.exists():
            evidence.append(".env.example exists (versioned)")
        else:
            defects.append(".env.example missing — no config reference")
            all_ok = False

        # 4. Git tags for rollback
        self._log("  Checking git tags...")
        rc, stdout, _ = self._run_command(
            ["git", "tag", "--list"],
            timeout=30,
        )
        if rc == 0 and stdout.strip():
            tag_count = len(stdout.strip().split("\n"))
            evidence.append(f"Git tags available: {tag_count}")
        else:
            evidence.append("Git tags: none found (first release)")

        return all_ok, evidence, defects
